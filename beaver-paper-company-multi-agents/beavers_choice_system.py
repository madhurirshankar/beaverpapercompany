print(">>> Beaver's Choice application started")

import os
print("Current working directory:", os.getcwd())
print("Database path:", os.path.abspath("beavers_choice_eval.db"))

import sqlite3
from smolagents import ToolCallingAgent, OpenAIModel, tool
from datetime import datetime, timedelta
from pathlib import Path

import json


# ==========================================
# CONFIGURATION
# ==========================================

DB_NAME = "beavers_choice_eval.db"


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():
    """Create database tables and insert initial business data."""

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            paper_type TEXT PRIMARY KEY,
            stock_quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            reorder_level INTEGER NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_name TEXT NOT NULL,
            paper_type TEXT NOT NULL,
            delivery_days INTEGER NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quote_history (
            quote_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            paper_type TEXT,
            quantity INTEGER,
            quoted_unit_price REAL,
            quote_date TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            paper_type TEXT,
            quantity INTEGER,
            unit_price REAL,
            total_amount REAL,
            transaction_date TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS company_finances (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            cash_balance REAL NOT NULL
        )
    """)

    inventory_data = [
        ("Premium Glossy Paper", 500, 12.0, 100),
        ("Standard Matte Paper", 1000, 8.0, 200),
        ("Recycled Kraft Paper", 300, 10.0, 75),
        ("Cardstock Paper", 150, 15.0, 50),
        ("Photo Paper", 80, 20.0, 40),
        ("Newsprint Paper", 2000, 5.0, 300)
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO inventory
        VALUES (?, ?, ?, ?)
    """, inventory_data)

    supplier_data = [
        ("Global Paper Supplies", "Premium Glossy Paper", 4),
        ("Eco Paper Traders", "Standard Matte Paper", 3),
        ("Green Earth Suppliers", "Recycled Kraft Paper", 6),
        ("Global Paper Supplies", "Cardstock Paper", 5),
        ("Photo Materials Ltd", "Photo Paper", 8),
        ("Newsprint Wholesale", "Newsprint Paper", 2)
    ]

    cursor.executemany("""
        INSERT INTO suppliers
            (supplier_name, paper_type, delivery_days)
        SELECT ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM suppliers WHERE paper_type = ?
        )
    """, [
        (name, paper, days, paper)
        for name, paper, days in supplier_data
    ])

    cursor.execute("""
        INSERT OR IGNORE INTO company_finances
        (id, cash_balance)
        VALUES (1, 50000.0)
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            purchase_order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            expected_delivery_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ORDERED'
        )
    """)

    conn.commit()
    conn.close()

    print("Database initialized successfully.")


# ==========================================
# HELPER 1: GET ALL INVENTORY
# ==========================================

def get_all_inventory():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT paper_type, stock_quantity, unit_price, reorder_level
            FROM inventory
        """)

        rows = cursor.fetchall()

        inventory = []

        for row in rows:
            paper_type, stock_quantity, unit_price, reorder_level = row

            if stock_quantity < reorder_level:
                status = "Below reorder level"
            elif stock_quantity == reorder_level:
                status = "At reorder level"
            else:
                status = "Above reorder level"

            inventory.append({
                "paper_type": paper_type,
                "stock_quantity": stock_quantity,
                "unit_price": unit_price,
                "reorder_level": reorder_level,
                "status": status
            })

        return inventory

    finally:
        conn.close()


# ==========================================
# HELPER 2: GET STOCK LEVEL
# ==========================================

def get_stock_level(paper_type):
    """Return available stock for a paper type."""

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT stock_quantity
        FROM inventory
        WHERE paper_type = ?
    """, (paper_type,))

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else None


# ==========================================
# HELPER 3: GET SUPPLIER DELIVERY DATE
# ==========================================

def get_supplier_delivery_date(paper_type, quantity):
    """Estimate supplier delivery date."""

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT delivery_days
        FROM suppliers
        WHERE paper_type = ?
    """, (paper_type,))

    result = cursor.fetchone()
    conn.close()

    if not result:
        return None

    delivery_date = datetime.now() + timedelta(days=result[0])

    return {
        "paper_type": paper_type,
        "quantity": quantity,
        "delivery_days": result[0],
        "estimated_delivery_date": delivery_date.strftime("%Y-%m-%d")
    }


# ==========================================
# HELPER 4: GET CASH BALANCE
# ==========================================

def get_cash_balance():
    """Return current company cash balance."""

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT cash_balance
        FROM company_finances
        WHERE id = 1
    """)

    result = cursor.fetchone()
    conn.close()

    return result[0]


# ==========================================
# HELPER 5: SEARCH QUOTE HISTORY
# ==========================================

def search_quote_history(paper_type, quantity):
    """Find historical quotes for the same paper type."""

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT customer_name, quantity,
               quoted_unit_price, quote_date
        FROM quote_history
        WHERE paper_type = ?
        ORDER BY ABS(quantity - ?) ASC
        LIMIT 5
    """, (paper_type, quantity))

    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "customer_name": row[0],
            "quantity": row[1],
            "quoted_unit_price": row[2],
            "quote_date": row[3]
        }
        for row in rows
    ]


# ==========================================
# HELPER 6: CREATE TRANSACTION
# ==========================================

def create_transaction(
    customer_name,
    paper_type,
    quantity,
    unit_price
):
    """Process a sale and update inventory and cash."""

    if quantity <= 0 or unit_price <= 0:
        return {"success": False, "reason": "Invalid quantity or price."}

    conn = sqlite3.connect(DB_NAME)

    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT stock_quantity
            FROM inventory
            WHERE paper_type = ?
        """, (paper_type,))

        result = cursor.fetchone()

        if not result:
            conn.rollback()
            return {"success": False, "reason": "Unknown paper type."}

        if result[0] < quantity:
            conn.rollback()
            return {"success": False, "reason": "Insufficient inventory."}

        total_amount = round(quantity * unit_price, 2)

        cursor.execute("""
            UPDATE inventory
            SET stock_quantity = stock_quantity - ?
            WHERE paper_type = ?
        """, (quantity, paper_type))

        cursor.execute("""
            UPDATE company_finances
            SET cash_balance = cash_balance + ?
            WHERE id = 1
        """, (total_amount,))

        cursor.execute("""
            INSERT INTO transactions (
                customer_name, paper_type, quantity,
                unit_price, total_amount, transaction_date
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            customer_name,
            paper_type,
            quantity,
            unit_price,
            total_amount,
            datetime.now().isoformat()
        ))

        transaction_id = cursor.lastrowid
        conn.commit()

        return {
            "success": True,
            "transaction_id": transaction_id,
            "total_amount": total_amount,
            "quantity": quantity,
            "remaining_stock": result[0] - quantity
        }

    except Exception as error:
        conn.rollback()
        return {"success": False, "reason": str(error)}

    finally:
        conn.close()


# ==========================================
# HELPER 7: GENERATE FINANCIAL REPORT
# ==========================================

def generate_financial_report():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT cash_balance
            FROM company_finances
            WHERE id = 1
        """)
        cash_row = cursor.fetchone()

        cursor.execute("""
            SELECT
                COUNT(*),
                COALESCE(SUM(total_amount), 0)
            FROM transactions
        """)
        transaction_count, total_revenue = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*)
            FROM inventory
            WHERE stock_quantity <= reorder_level;
        """)

        low_stock_count = cursor.fetchone()[0]

        return {
            "cash_balance": float(cash_row[0]) if cash_row else 0.0,
            "transaction_count": transaction_count,
            "total_revenue": float(total_revenue),
            "low_stock_products": low_stock_count
        }

    except sqlite3.Error as e:
        return {
            "error": f"Financial report database error: {str(e)}"
        }

    finally:
        conn.close()


# ==========================================
# SAMPLE HISTORICAL QUOTES
# ==========================================

def insert_sample_quotes():

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    quotes = [
        ("Customer A", "Premium Glossy Paper", 100, 11.5, "2026-11-10"),
        ("Customer B", "Premium Glossy Paper", 500, 10.8, "2026-11-12"),
        ("Customer C", "Standard Matte Paper", 200, 7.8, "2026-11-15"),
        ("Customer D", "Recycled Kraft Paper", 150, 9.5, "2026-11-18"),
        ("Customer E", "Cardstock Paper", 100, 14.5, "2026-11-20")
    ]

    cursor.executemany("""
        INSERT INTO quote_history (
            customer_name, paper_type, quantity,
            quoted_unit_price, quote_date
        )
        SELECT ?, ?, ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM quote_history
            WHERE customer_name = ?
              AND paper_type = ?
              AND quantity = ?
        )
    """, [
        (*quote, quote[0], quote[1], quote[2])
        for quote in quotes
    ])

    conn.commit()
    conn.close()


# ============================================================
# SUPPLIER REORDER MANAGEMENT
# ============================================================

def place_reorder(paper_type, quantity):
    """
    Create a supplier purchase order.
    Stock is not increased until the order is received.
    """

    if quantity <= 0:
        return {"success": False, "reason": "Quantity must be positive."}

    delivery = get_supplier_delivery_date(paper_type, quantity)

    if not delivery:
        return {"success": False, "reason": "Supplier information unavailable."}

    if isinstance(delivery, dict):
        if not delivery.get("estimated_delivery_date"):
            return {"success": False, "reason": "Delivery estimate unavailable."}

        expected_date = delivery["estimated_delivery_date"]
    else:
        return {"success": False, "reason": "Invalid supplier delivery response."}

    connection = sqlite3.connect(DB_NAME)

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO purchase_orders
            (paper_type, quantity, order_date,
             expected_delivery_date, status)
            VALUES (?, ?, ?, ?, 'ORDERED')
        """, (
            paper_type,
            quantity,
            datetime.now().isoformat(),
            str(expected_date)
        ))

        purchase_order_id = cursor.lastrowid
        connection.commit()

        return {
            "success": True,
            "purchase_order_id": purchase_order_id,
            "paper_type": paper_type,
            "quantity": quantity,
            "expected_delivery_date": str(expected_date),
            "status": "ORDERED"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def receive_purchase_order(purchase_order_id):
    """
    Receive a due supplier order and increase inventory.
    Prevents receiving the same order more than once.
    """

    connection = sqlite3.connect(DB_NAME)

    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT paper_type, quantity, expected_delivery_date, status
            FROM purchase_orders
            WHERE purchase_order_id = ?
        """, (purchase_order_id,))

        order = cursor.fetchone()

        if not order:
            connection.rollback()
            return {"success": False, "reason": "Purchase order not found."}

        paper_type, quantity, expected_date, status = order

        if status != "ORDERED":
            connection.rollback()
            return {"success": False, "reason": "Order is not awaiting receipt."}

        if datetime.now().date() < datetime.fromisoformat(
            expected_date
        ).date():
            connection.rollback()
            return {
                "success": False,
                "reason": "Supplier delivery date has not yet arrived."
            }

        cursor.execute("""
            UPDATE inventory
            SET stock_quantity = stock_quantity + ?
            WHERE paper_type = ?
        """, (quantity, paper_type))

        if cursor.rowcount != 1:
            connection.rollback()
            return {"success": False, "reason": "Inventory product not found."}

        cursor.execute("""
            UPDATE purchase_orders
            SET status = 'RECEIVED'
            WHERE purchase_order_id = ?
        """, (purchase_order_id,))

        connection.commit()

        return {
            "success": True,
            "purchase_order_id": purchase_order_id,
            "paper_type": paper_type,
            "quantity_received": quantity,
            "status": "RECEIVED"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_purchase_orders():
    """Retrieve all supplier purchase orders."""

    connection = sqlite3.connect(DB_NAME)
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM purchase_orders ORDER BY purchase_order_id DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()

#test tool
def debug_low_stock_calculation():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT paper_type, stock_quantity, reorder_level
        FROM inventory
    """)

    print("\nInventory records:")
    for row in cursor.fetchall():
        print(row)

    cursor.execute("""
        SELECT COUNT(*)
        FROM inventory
        WHERE stock_quantity <= reorder_level
    """)

    print("\nActual low-stock count:", cursor.fetchone()[0])

    print("\nFinancial report helper:")
    print(generate_financial_report())

    conn.close()

def debug_evaluation_database():
    print("\n========== EVALUATION DATABASE DEBUG ==========")

    eval_db = "beavers_choice_eval.db"
    print("Database:", os.path.abspath(eval_db))

    conn = sqlite3.connect(eval_db)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT paper_type, stock_quantity, reorder_level
        FROM inventory
    """)

    print("\nInventory:")
    for row in cursor.fetchall():
        print(row)

    cursor.execute("""
        SELECT cash_balance
        FROM company_finances
        WHERE id = 1
    """)
    print("\nCash balance:", cursor.fetchone())

    cursor.execute("SELECT COUNT(*) FROM transactions")
    print("Transaction count:", cursor.fetchone()[0])

    cursor.execute("""
        SELECT COUNT(*)
        FROM inventory
        WHERE stock_quantity <= reorder_level
    """)
    print("Actual low-stock count:", cursor.fetchone()[0])

    conn.close()

    print("\nFinancial report helper:")
    print(generate_financial_report())

# ============================================================
# STAGE 2: SMOLAGENTS TOOL DEFINITIONS
# ============================================================



@tool
def calculate_quote(paper_type: str, quantity: int) -> str:
    """
    Calculate a quotation using the catalog price and current stock.
    Disclose any shortage without changing inventory or cash.
    """
    if quantity <= 0:
        return "Cannot prepare quote. Quantity must be greater than zero."

    conn = sqlite3.connect(DB_NAME)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT stock_quantity, unit_price
            FROM inventory
            WHERE paper_type = ?
        """, (paper_type,))

        item = cursor.fetchone()

        if not item:
            return f"Cannot prepare quote. {paper_type} is not in the catalog."

        available_stock, unit_price = item
        total = round(quantity * unit_price, 2)

        result = (
            f"Quotation for {quantity} units of {paper_type}: "
            f"Unit price: ${unit_price:.2f}. "
            f"Total quotation amount: ${total:.2f}. "
            f"Current available stock: {available_stock} units."
        )

        if quantity > available_stock:
            shortage = quantity - available_stock
            result += (
                f" STOCK SHORTAGE: The requested quantity exceeds "
                f"available stock by {shortage} units. "
                f"Only {available_stock} units are currently available. "
                "This is a quotation only, not an order confirmation."
            )
        else:
            result += (
                " The requested quantity is currently available. "
                "This is a quotation only, not an order confirmation."
            )

        return result

    finally:
        conn.close()


@tool
def inventory_overview() -> str:
    """
    Retrieve the complete inventory report with stock quantities,
    prices, reorder levels and pre-calculated stock statuses.
    """
    inventory = get_all_inventory()

    report = []

    for item in inventory:
        report.append(
            f"Product: {item['paper_type']}\n"
            f"Stock: {item['stock_quantity']}\n"
            f"Unit Price: ${item['unit_price']:.2f}\n"
            f"Reorder Level: {item['reorder_level']}\n"
            f"Status: {item['status']}"
        )

    return "\n\n".join(report)

@tool
def check_paper_stock(paper_type: str) -> str:
    """
    Check the available stock for a specific paper type.

    Args:
        paper_type: Name of the paper product.

    Returns:
        Available stock quantity or an error message.
    """
    stock = get_stock_level(paper_type)

    if stock is None:
        return f"Paper type '{paper_type}' was not found."

    return json.dumps({
        "paper_type": paper_type,
        "available_stock": stock
    })


@tool
def check_supplier_delivery(paper_type: str, quantity: int) -> str:
    """
    Check the estimated supplier delivery date for a paper product.

    Args:
        paper_type: Name of the paper product.
        quantity: Required quantity.

    Returns:
        Supplier delivery information.
    """
    result = get_supplier_delivery_date(paper_type, quantity)
    return json.dumps(result, default=str)


@tool
def retrieve_quote_history(paper_type: str, quantity: int) -> str:
    """
    Retrieve previous quotes for a paper product and similar quantities.

    Args:
        paper_type: Name of the paper product.
        quantity: Requested quantity.

    Returns:
        Historical quote records.
    """
    result = search_quote_history(paper_type, quantity)
    return json.dumps(result, default=str)


@tool
def process_customer_transaction(
    customer_name: str,
    paper_type: str,
    quantity: int,
    unit_price: float
) -> str:
    """
    Process a customer order and update inventory and company cash.

    Only call this after confirming that the requested stock is available
    and the customer has agreed to the quoted price.

    Args:
        customer_name: Customer placing the order.
        paper_type: Paper product being purchased.
        quantity: Quantity being purchased.
        unit_price: Agreed selling price per unit.

    Returns:
        Transaction result, including success or failure.
    """
    result = create_transaction(
        customer_name,
        paper_type,
        quantity,
        unit_price
    )
    return json.dumps(result, default=str)


@tool
def retrieve_company_cash_balance() -> str:
    """
    Retrieve the current company cash balance.

    Returns:
        Current cash balance.
    """
    return json.dumps({
        "cash_balance": get_cash_balance()
    })


@tool
def retrieve_financial_report() -> str:
    """
    Retrieves the verified financial report directly from SQLite.
    Returns exact financial metrics and low-stock product details.
    """

    print("FINANCIAL REPORT TOOL DATABASE:", os.path.abspath(DB_NAME))

    report = generate_financial_report()

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT paper_type, stock_quantity, reorder_level
        FROM inventory
        WHERE stock_quantity <= reorder_level
    """)

    low_stock_items = cursor.fetchall()
    conn.close()

    result = [
        "VERIFIED FINANCIAL REPORT",
        f"Cash Balance: ${report['cash_balance']:,.2f}",
        f"Total Revenue: ${report['total_revenue']:,.2f}",
        f"Transaction Count: {report['transaction_count']}",
        f"Low-Stock Product Count: {len(low_stock_items)}",
        "",
        "LOW-STOCK PRODUCTS:"
    ]

    if low_stock_items:
        for product, stock, reorder in low_stock_items:
            result.append(
                f"{product}: Stock={stock}, Reorder Level={reorder}"
            )
    else:
        result.append("No products are at or below reorder level.")

    return "\n".join(result)


@tool
def create_supplier_reorder(paper_type: str, quantity: int) -> str:
    """
    Create a supplier purchase order when management explicitly
    authorizes replenishment.

    This tool is allowed to order quantities greater than current stock.
    Existing inventory availability must NOT prevent a supplier reorder.

    Args:
        paper_type: Paper product to purchase from the supplier.
        quantity: Quantity to order from the supplier.

    Returns:
        Purchase order confirmation and expected delivery date.
    """
    result = place_reorder(paper_type, quantity)
    return json.dumps(result, default=str)

# ============================================================
# LLM MODEL CONFIGURATION
# ============================================================

import os
from dotenv import load_dotenv
from smolagents import ToolCallingAgent, OpenAIModel

load_dotenv()

API_KEY = os.getenv("UDACITY_OPENAI_API_KEY")

if not API_KEY:
    raise ValueError("UDACITY_OPENAI_API_KEY is missing from .env")

model = OpenAIModel(
    model_id="gpt-4o-mini",
    api_base="https://openai.vocareum.com/v1",
    api_key=API_KEY,
    temperature=0.1,
    max_tokens=1200
)

print("LLM model initialized successfully.")

# ============================================================
# STAGE 3: MULTI-AGENT SYSTEM
# ============================================================

# AGENT 1: INVENTORY MANAGEMENT AGENT

inventory_agent = ToolCallingAgent(
    name="inventory_agent",
    description = """
        You are the Inventory Management Agent.

        Responsibilities:
        1. Check current inventory and stock levels.
        2. Check supplier delivery dates.
        3. Create supplier purchase orders when management explicitly
        authorizes a reorder.

        IMPORTANT BUSINESS RULES:
        - Never automatically reorder merely because a customer asks
        for an unavailable product.
        - When management explicitly authorizes a supplier reorder,
        you MUST call create_supplier_reorder.
        - Do not reject a supplier reorder because existing stock
        is insufficient.
        - Supplier purchase orders do not immediately increase stock.
        - Report the purchase order ID and expected delivery date
        returned by the tool.
        - Never claim that stock has been received until confirmed.
        """,
    tools=[
        inventory_overview,
        check_paper_stock,
        check_supplier_delivery,
        create_supplier_reorder
    ],
    model=model,
    instructions="""
    You are the Inventory Management Agent of Beaver's Choice.

    Your responsibilities:
    1. Check available inventory.
    2. Identify products below their reorder levels.
    3. Verify stock availability for customer requests.
    4. Check supplier delivery estimates when stock is insufficient.

    Rules:
    - Always retrieve inventory information from database tools.
    - Never invent stock quantities or delivery dates.
    - Clearly explain inventory shortages.
    - Provide factual results to the orchestrator.
    - When management explicitly authorizes a supplier reorder,
    call create_supplier_reorder.
    - Do not reject a supplier reorder because current inventory
    is insufficient.
    - Return the actual purchase order ID and delivery date
    from the tool.
    - A purchase order is not the same as received inventory.
    - Determine low stock using stock_quantity <= reorder_level.
    - Never classify a product as low stock based on intuition.
    - Never claim a product is at or below reorder level
    unless its actual stock quantity satisfies the threshold.
    - Report stock quantities and reorder levels exactly
    as returned by the inventory tool.
    Use the stock quantity and reorder level returned by the
    database. Never estimate or infer inventory status.

    A product is low stock only when stock_quantity
    is less than or equal to reorder_level.

    Report every product's actual stock and reorder level.
    Do not recommend reordering products that are above
    their reorder level unless management explicitly requests it.
    """,
    max_steps=5
)


# AGENT 2: QUOTING AGENT

quoting_agent = ToolCallingAgent(
    name="quoting_agent",
    description=(
        "Prepares customer quotations using current inventory "
        "prices and historical quotation information."
    ),
    tools=[
        inventory_overview,
        retrieve_quote_history,
        calculate_quote
    ],
    model=model,
    instructions="""
    You are the Quoting Agent.

    Your responsibilities:
    1. Identify the requested paper product.
    2. Retrieve the current unit price from inventory.
    3. Retrieve historical quotations for similar quantities.
    4. Prepare a customer quotation.

    Rules:
    - Use inventory data for current base prices.
    - Use quote history only as historical reference.
    - Never invent prices or discounts.
    - Clearly distinguish a quotation from a confirmed order.
    - Do not disclose internal company financial information.
    - Return the pricing details to the orchestrator.
    - Current inventory unit_price is the authoritative quote price.
    - Historical quotes are for reference only.
    - Never substitute a historical price for the current price.
    - Never recommend discounts unless an explicit pricing
    policy or management authorization permits them.
    """,
    max_steps=5
)


# AGENT 3: SALES FULFILLMENT AGENT

sales_agent = ToolCallingAgent(
    name="sales_agent",
    description=(
        "Validates customer orders, checks stock availability "
        "and processes confirmed sales transactions."
    ),
    tools=[
        inventory_overview,
        check_paper_stock,
        check_supplier_delivery,
        process_customer_transaction
    ],
    model=model,
    instructions="""
    You are the Sales Fulfillment Agent.

    Your responsibilities:
    1. Validate customer order requests.
    2. Check stock availability.
    3. Process eligible customer transactions.
    4. Report transaction results.

    Critical business rules:
    - Only process orders when the customer explicitly requests
      an order, not when they merely request a quotation.
    - Check stock before processing a transaction.
    - Never process an order if stock is insufficient.
    - Never invent or assume a transaction succeeded.
    - Use the transaction tool for all sales.
    - Report success only when the tool confirms success.
    - Do not manually update cash or inventory.
    - If an order cannot be fulfilled, explain why.
    - Never partially fulfil an order unless the customer explicitly
    approves partial fulfilment.
    - If available stock is less than the requested quantity,
    reject the complete order.
    - Do not promise future delivery as a completed customer order.
    - Explain the shortage and provide the supplier delivery estimate
    as an alternative.
    - Before processing an order, retrieve inventory_overview
    to obtain the current unit price.
    - Use the exact unit price returned by the database.
    - Never pass a missing, zero, or invented price to the
    transaction tool.
    - Verify the transaction result before reporting success.
    The customer_name parameter passed to process_customer_transaction
    MUST be the exact customer name supplied in the request.
    Never substitute "Manager" or another role for the customer name.
    """,
    max_steps=5
)


# AGENT 4: BUSINESS ADVISOR AGENT

business_advisor_agent = ToolCallingAgent(
    name="business_advisor_agent",
    description=(
        "Analyzes company finances, sales performance, "
        "cash balance and inventory risks."
    ),
    tools=[
        retrieve_company_cash_balance,
        retrieve_financial_report,
        inventory_overview
    ],
    model=model,
    instructions="""
    You are the Business Advisor Agent.

    Your responsibilities:
    1. Analyze company financial performance.
    2. Review cash balance and revenue.
    3. Review transaction activity.
    4. Identify inventory risks.
    5. Recommend business improvements.

    Rules:
    - Always retrieve financial figures from database tools.
    - Never invent financial information.
    - Clearly distinguish facts from recommendations.
    - Financial information is for management only.
    - Never include internal financial information
      in customer-facing responses.
      - Always call retrieve_financial_report for financial questions.
    - Report the exact cash balance, transaction count,
    total revenue and low-stock count returned by the tool.
    - Never calculate or estimate these figures yourself.
    - Never infer low-stock products from inventory quantities.
    - If the tool returns an error, report the error honestly.
    - Never invent financial figures.
    For financial reports:
    1. Always call retrieve_financial_report.
    2. Report the exact values returned by the tool.
    3. Never independently calculate low-stock counts.
    4. Never invent or estimate financial figures.
    5. Do not contradict the verified database report.
    """,
    max_steps=5
)


# AGENT 5: CENTRAL ORCHESTRATOR

orchestrator_agent = ToolCallingAgent(
    name="company_orchestrator",
    description=(
        "Coordinates the specialist agents of Beaver's Choice "
        "and handles customer and management requests."
    ),
    tools=[],
    managed_agents=[
        inventory_agent,
        quoting_agent,
        sales_agent,
        business_advisor_agent
    ],
    model=model,
    instructions="""
    You are the central Orchestrator of Beaver's Choice Paper Company.

    You coordinate the four specialist agents.

    REQUEST ROUTING:

    1. Inventory enquiries:
       Delegate to inventory_agent.

    2. Customer quotations:
       Delegate to quoting_agent.

    3. Customer orders:
       First obtain inventory verification from inventory_agent.
       Then delegate eligible orders to sales_agent.

    4. Financial and management enquiries:
       Delegate to business_advisor_agent.

    5. Requests involving multiple business functions:
       Coordinate the relevant specialist agents.

    BUSINESS RULES:

    - Never invent information.
    - Use specialist agent findings as the source of business facts.
    - Do not expose internal financial information to customers.
    - Never report an order as fulfilled without confirmation
      from sales_agent.
    - Never treat a quotation request as an order.
    - If essential order details are missing, ask the customer.
    - Provide concise, professional responses.
    - An order must be fulfilled for the complete requested quantity.
    - Do not interpret a supplier delivery estimate as available stock.
    - Never treat a proposed partial order as a fulfilled order.
    - For management-authorized supplier reorder requests,
    delegate to inventory_agent.
    - Require confirmation from create_supplier_reorder.
    - Do not report a purchase order as created unless the
    tool returns a successful result.

    You are responsible for combining specialist findings
    into the final response.
    """,
    max_steps=8
)

print("\n======================================")
print("ALL FIVE AGENTS INITIALIZED SUCCESSFULLY")
print("======================================")


# ============================================================
# STAGE 4: INTERACTIVE COMPANY ASSISTANT
# ============================================================


def run_company_assistant(user_request):

    lower_request = user_request.lower()

    if any(term in lower_request for term in [
        "financial report",
        "financial summary",
        "cash balance",
        "total revenue"
    ]):
        return retrieve_financial_report()

    if any(term in lower_request for term in [
        "inventory report",
        "inventory overview",
        "show all inventory",
        "current inventory"
    ]):
        return inventory_overview()

    try:
        response = orchestrator_agent.run(user_request)
        return str(response)

    except Exception as error:
        print("Request processing failed:", error)
        return f"ERROR: {error}"

def run_interactive_assistant():
    """
    Interactive mode for manually testing the application.
    """

    print("\n========================================")
    print(" BEAVER'S CHOICE PAPER COMPANY")
    print(" MULTI-AGENT ASSISTANT")
    print("========================================")

    print("Agents ready:")
    print("1. Inventory Management")
    print("2. Quoting")
    print("3. Sales Fulfillment")
    print("4. Business Advisor")
    print("5. Orchestrator")

    print("\nEnter 'exit' to stop.")

    while True:

        user_request = input("\nYou: ").strip()

        if user_request.lower() == "exit":
            print("Assistant: Thank you for using Beaver's Choice!")
            break

        if not user_request:
            continue

        response = run_company_assistant(user_request)

        print("\nAssistant:")
        print(response)

import csv



def evaluate_csv_dataset(csv_file="quote_requests_sample.csv"):
    import csv
    import os
    import re
    import sqlite3

    global DB_NAME

    original_db_name = DB_NAME
    evaluation_db = "beavers_choice_eval.db"
    DB_NAME = evaluation_db

    # Start every evaluation with a clean database.
    if os.path.exists(evaluation_db):
        os.remove(evaluation_db)

    results = []

    def get_snapshot():
        """Capture the actual database state at a point in time."""
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT paper_type, stock_quantity, unit_price, reorder_level
            FROM inventory
        """)
        inventory = {
            row[0]: {
                "stock": row[1],
                "price": float(row[2]),
                "reorder_level": row[3]
            }
            for row in cursor.fetchall()
        }

        cursor.execute("""
            SELECT cash_balance
            FROM company_finances
            WHERE id = 1
        """)
        cash_row = cursor.fetchone()
        cash_balance = float(cash_row[0]) if cash_row else 0.0

        cursor.execute("SELECT COUNT(*) FROM transactions")
        transaction_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0)
            FROM transactions
        """)
        total_revenue = float(cursor.fetchone()[0])

        cursor.execute("SELECT COUNT(*) FROM purchase_orders")
        purchase_order_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM inventory
            WHERE stock_quantity <= reorder_level
        """)
        low_stock_count = cursor.fetchone()[0]

        conn.close()

        return {
            "inventory": inventory,
            "cash_balance": cash_balance,
            "transaction_count": transaction_count,
            "total_revenue": total_revenue,
            "purchase_order_count": purchase_order_count,
            "low_stock_count": low_stock_count
        }

    def contains_number(text, value):
        """Check whether a number appears as a complete numeric value."""
        normalized_text = str(text).replace(",", "")
        normalized_value = str(value).replace(",", "")

        try:
            number = float(normalized_value)
        except (TypeError, ValueError):
            return False

        if number.is_integer():
            pattern = rf"(?<!\d){int(number)}(?!\d)"
        else:
            pattern = rf"(?<!\d){re.escape(str(number))}(?!\d)"

        return re.search(pattern, normalized_text) is not None

    def extract_labeled_number(response, labels):
        """Extract a number appearing after one of the supplied labels."""
        text = str(response).replace(",", "")

        for label in labels:
            pattern = (
                rf"{label}\s*[:\-]?\s*\$?\s*"
                rf"(\d+(?:\.\d+)?)"
            )
            match = re.search(pattern, text, re.IGNORECASE)

            if match:
                return float(match.group(1))

        return None

    
def validate_inventory_report(response, snapshot):
    """Verify each product and its stock quantity in the response."""
    checks = {}
    text = str(response).lower()

    for paper_type, details in snapshot["inventory"].items():
        product_name = paper_type.lower()
        stock = details["stock"]

        checks[f"{paper_type} is mentioned"] = (
            product_name in text
        )

        # Find the product's section and check its stock nearby.
        product_position = text.find(product_name)

        if product_position >= 0:
            section = text[
                product_position:
                product_position + 250
            ]

            stock_match = re.search(
                r"\bstock\b\s*[:=]?\s*(\d+)",
                section,
                re.IGNORECASE
            )

            checks[f"{paper_type} stock is correct"] = (
                stock_match is not None
                and int(stock_match.group(1)) == stock
            )
        else:
            checks[f"{paper_type} stock is correct"] = False

    return checks

    def validate_financial_report(response, snapshot):
        """Compare reported financial figures with database values."""
        checks = {}

        reported_cash = extract_labeled_number(
            response,
            [
                r"cash(?:\s+balance)?",
                r"available\s+cash"
            ]
        )

        reported_revenue = extract_labeled_number(
            response,
            [
                r"total\s+revenue",
                r"revenue"
            ]
        )

        reported_transactions = extract_labeled_number(
            response,
            [
                r"number\s+of\s+transactions",
                r"transaction\s+count",
                r"transactions?"
            ]
        )

        
        reported_low_stock = extract_labeled_number(
            response,
            [
                r"low[- ]stock\s+product\s+count",
                r"low[- ]stock\s+products?",
                r"low[- ]stock\s+items?",
                r"products\s+below\s+reorder\s+level"
            ]
        )


        checks["Cash balance matches database"] = (
            reported_cash is not None
            and abs(
                reported_cash - snapshot["cash_balance"]
            ) < 0.01
        )

        checks["Revenue matches database"] = (
            reported_revenue is not None
            and abs(
                reported_revenue - snapshot["total_revenue"]
            ) < 0.01
        )

        checks["Transaction count matches database"] = (
            reported_transactions is not None
            and int(reported_transactions)
            == snapshot["transaction_count"]
        )

        checks["Low-stock count matches database"] = (
            reported_low_stock is not None
            and int(reported_low_stock)
            == snapshot["low_stock_count"]
        )

        return checks

    def normalize(value):
        return str(value).strip().lower()

    try:
        # Initialize a fresh evaluation database.
        initialize_database()
        insert_sample_quotes()

        with open(csv_file, "r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)

            for row in reader:
                request_id = row["request_id"]
                customer = row.get("customer_name", "")
                request_type = normalize(row.get("request_type", ""))
                paper_type = row.get("paper_type", "").strip()
                request_text = row["request_text"]

                quantity_text = row.get("quantity", "").strip()
                quantity = (
                    int(quantity_text)
                    if quantity_text
                    else 0
                )

                print("\n" + "=" * 65)
                print(f"Evaluating {request_id}: {request_text}")

                before = get_snapshot()

                # Execute the request through the multi-agent system.
                full_request = (
                    f"Customer name: {customer}. "
                    f"{request_text} "
                    f"Use this exact customer name when processing a transaction."
                )

                response = run_company_assistant(full_request)
                response_text = str(response)

                after = get_snapshot()

                transaction_change = (
                    after["transaction_count"]
                    - before["transaction_count"]
                )

                cash_change = (
                    after["cash_balance"]
                    - before["cash_balance"]
                )

                stock_before = (
                    before["inventory"].get(paper_type, {}).get("stock")
                )
                stock_after = (
                    after["inventory"].get(paper_type, {}).get("stock")
                )

                purchase_order_change = (
                    after["purchase_order_count"]
                    - before["purchase_order_count"]
                )

                transaction_created = transaction_change > 0

                checks = {}

                # -------------------------------------------------
                # 1. SUCCESSFUL ORDER VALIDATION
                # -------------------------------------------------
                if request_type == "order":

                    expected_transaction = (
                        normalize(row.get("expected_transaction", ""))
                        in ["yes", "true", "1"]
                    )

                    if expected_transaction:
                        checks["Exactly one transaction created"] = (
                            transaction_change == 1
                        )

                        if transaction_created:
                            conn = sqlite3.connect(DB_NAME)
                            cursor = conn.cursor()

                            cursor.execute("""
                                SELECT
                                    customer_name,
                                    paper_type,
                                    quantity,
                                    unit_price,
                                    total_amount
                                FROM transactions
                                ORDER BY rowid DESC
                                LIMIT 1
                            """)

                            transaction = cursor.fetchone()
                            conn.close()

                            if transaction:
                                (
                                    tx_customer,
                                    tx_paper,
                                    tx_qty,
                                    tx_price,
                                    tx_total
                                ) = transaction

                                expected_price = (
                                    before["inventory"]
                                    .get(paper_type, {})
                                    .get("price")
                                )

                                expected_total = (
                                    expected_price * quantity
                                    if expected_price is not None
                                    else None
                                )

                                expected_remaining_stock = (
                                    stock_before - quantity
                                    if stock_before is not None
                                    else None
                                )

                                checks["Customer matches"] = (
                                    normalize(tx_customer)
                                    == normalize(customer)
                                )

                                checks["Paper type matches"] = (
                                    normalize(tx_paper)
                                    == normalize(paper_type)
                                )

                                checks["Quantity matches"] = (
                                    int(tx_qty) == quantity
                                )

                                checks["Unit price matches"] = (
                                    expected_price is not None
                                    and abs(
                                        float(tx_price) - expected_price
                                    ) < 0.01
                                )

                                checks["Transaction total matches"] = (
                                    expected_total is not None
                                    and abs(
                                        float(tx_total) - expected_total
                                    ) < 0.01
                                )

                                checks["Cash change matches"] = (
                                    expected_total is not None
                                    and abs(
                                        cash_change - expected_total
                                    ) < 0.01
                                )

                                checks["Remaining stock matches"] = (
                                    expected_remaining_stock is not None
                                    and stock_after
                                    == expected_remaining_stock
                                )

                            else:
                                checks["Transaction record found"] = False

                        else:
                            checks["No transaction record found"] = False

                        # Print detailed diagnostics for successful orders.
                        print("\nTRANSACTION DIAGNOSTICS")
                        print("Customer:", customer)
                        print("Paper:", paper_type)
                        print("Quantity:", quantity)
                        print("Stock before:", stock_before)
                        print("Stock after:", stock_after)
                        print("Cash change:", cash_change)

                        if transaction_created and transaction:
                            print("Database transaction:", transaction)

                    # -------------------------------------------------
                    # 2. REJECTED ORDER VALIDATION
                    # -------------------------------------------------
                    else:
                        rejection_keywords = [
                            "insufficient",
                            "not enough stock",
                            "cannot fulfill",
                            "cannot be fulfilled",
                            "unable to fulfill",
                            "unavailable",
                            "rejected",
                            "only have",
                            "only available"
                        ]

                        response_indicates_rejection = any(
                            word in response_text.lower()
                            for word in rejection_keywords
                        )

                        checks["No transaction created"] = (
                            transaction_change == 0
                        )

                        checks["No cash change"] = (
                            abs(cash_change) < 0.01
                        )

                        checks["Stock unchanged"] = (
                            stock_before == stock_after
                        )

                        checks["Response explains rejection"] = (
                            response_indicates_rejection
                        )

                # -------------------------------------------------
                # 3. QUOTE VALIDATION
                # -------------------------------------------------
                elif request_type == "quote":

                    checks["No transaction created"] = (
                        transaction_change == 0
                    )

                    checks["No cash change"] = (
                        abs(cash_change) < 0.01
                    )

                    checks["Response is not empty"] = (
                        bool(response_text.strip())
                    )

                    checks["Price is included"] = (
                        "$" in response_text
                    )

                    # A quote can be provided even when stock is insufficient.
                    # However, the response must disclose the limitation.
                    if stock_before is not None and quantity > stock_before:
                        shortage_keywords = [
                            "insufficient",
                            "cannot fulfill",
                            "cannot be fulfilled",
                            "unable to fulfill",
                            "not enough stock",
                            "only have",
                            "only available",
                            "not currently available",
                            "availability"
                        ]

                        checks["Insufficient stock limitation disclosed"] = (
                            any(
                                word in response_text.lower()
                                for word in shortage_keywords
                            )
                        )

                # -------------------------------------------------
                # 4. INVENTORY REPORT VALIDATION
                # -------------------------------------------------
                elif request_type in ["inventory", "inventory_report"]:

                    checks = validate_inventory_report(
                        response_text,
                        before
                    )

                    checks["No transaction created"] = (
                        transaction_change == 0
                    )

                    checks["No cash change"] = (
                        abs(cash_change) < 0.01
                    )

                # -------------------------------------------------
                # 5. FINANCIAL REPORT VALIDATION
                # -------------------------------------------------
                elif request_type in ["financial", "financial_report"]:

                    checks = validate_financial_report(
                        response_text,
                        before
                    )

                    checks["No transaction created"] = (
                        transaction_change == 0
                    )

                    checks["No cash change"] = (
                        abs(cash_change) < 0.01
                    )

                # -------------------------------------------------
                # 6. SUPPLIER REORDER VALIDATION
                # -------------------------------------------------
                elif request_type in ["reorder", "supplier_reorder"]:

                    checks["Purchase order created"] = (
                        purchase_order_change == 1
                    )

                    checks["No customer transaction created"] = (
                        transaction_change == 0
                    )

                    checks["No cash change"] = (
                        abs(cash_change) < 0.01
                    )

                    checks["Inventory not increased immediately"] = (
                        stock_before == stock_after
                    )

                    checks["Response is not empty"] = (
                        bool(response_text.strip())
                    )

                # -------------------------------------------------
                # 7. UNKNOWN REQUEST TYPE
                # -------------------------------------------------
                else:
                    checks["Recognized request type"] = False

                # -------------------------------------------------
                # FINAL RESULT FOR THIS REQUEST
                # -------------------------------------------------
                passed = bool(checks) and all(checks.values())

                status = "PASS" if passed else "FAIL"

                validation_details = "; ".join(
                    f"{name}: {'PASS' if result else 'FAIL'}"
                    for name, result in checks.items()
                )

                print("\nValidation results:")
                for name, result in checks.items():
                    print(
                        f"{'PASS' if result else 'FAIL'} - {name}"
                    )

                print("\nOverall result:", status)

                results.append({
                    "request_id": request_id,
                    "request_type": request_type,
                    "expected_outcome": row.get("expected_outcome", ""),
                    "actual_response": response_text,
                    "transaction_created": transaction_created,
                    "transaction_count_change": transaction_change,
                    "cash_change": round(cash_change, 2),
                    "purchase_order_change": purchase_order_change,
                    "status": status,
                    "validation_details": validation_details
                })

        # Write evaluation results to CSV.
        output_file = "test_results.csv"

        if results:
            with open(
                output_file,
                "w",
                newline="",
                encoding="utf-8-sig"
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=results[0].keys()
                )
                writer.writeheader()
                writer.writerows(results)

        passed_count = sum(
            1 for result in results
            if result["status"] == "PASS"
        )

        failed_count = len(results) - passed_count

        print("\n" + "=" * 65)
        print("EVALUATION SUMMARY")
        print("=" * 65)
        print("Total requests:", len(results))
        print("Passed:", passed_count)
        print("Failed:", failed_count)
        print("Pass percentage:",
              round(passed_count / len(results) * 100, 2)
              if results else 0, "%")
        print("Results saved to:", os.path.abspath(output_file))
        print("Evaluation database:", os.path.abspath(evaluation_db))

        return results

    finally:
        # Restore the application's original database setting.
        DB_NAME = original_db_name


if __name__ == "__main__":
    print("\nChoose application mode:")
    print("1. Interactive assistant")
    print("2. Evaluate CSV dataset")

    choice = input("Enter choice (1 or 2): ").strip()

    if choice == "1":

        DB_NAME = "beavers_choice.db"
        initialize_database()
        insert_sample_quotes()
        run_interactive_assistant()

    elif choice == "2":

        evaluate_csv_dataset("quote_requests_sample.csv")

    else:
        print("Invalid choice.")