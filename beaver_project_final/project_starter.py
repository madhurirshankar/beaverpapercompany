import pandas as pd
import numpy as np
import os
import time
import dotenv
import ast
from sqlalchemy.sql import text
from datetime import datetime, timedelta
from typing import Dict, List, Union
from sqlalchemy import create_engine, Engine

# Create an SQLite database
db_engine = create_engine("sqlite:///munder_difflin.db")

# List containing the different kinds of papers 
paper_supplies = [
    # Paper Types (priced per sheet unless specified)
    {"item_name": "A4 paper",                         "category": "paper",        "unit_price": 0.05},
    {"item_name": "Letter-sized paper",              "category": "paper",        "unit_price": 0.06},
    {"item_name": "Cardstock",                        "category": "paper",        "unit_price": 0.15},
    {"item_name": "Colored paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Glossy paper",                     "category": "paper",        "unit_price": 0.20},
    {"item_name": "Matte paper",                      "category": "paper",        "unit_price": 0.18},
    {"item_name": "Recycled paper",                   "category": "paper",        "unit_price": 0.08},
    {"item_name": "Eco-friendly paper",               "category": "paper",        "unit_price": 0.12},
    {"item_name": "Poster paper",                     "category": "paper",        "unit_price": 0.25},
    {"item_name": "Banner paper",                     "category": "paper",        "unit_price": 0.30},
    {"item_name": "Kraft paper",                      "category": "paper",        "unit_price": 0.10},
    {"item_name": "Construction paper",               "category": "paper",        "unit_price": 0.07},
    {"item_name": "Wrapping paper",                   "category": "paper",        "unit_price": 0.15},
    {"item_name": "Glitter paper",                    "category": "paper",        "unit_price": 0.22},
    {"item_name": "Decorative paper",                 "category": "paper",        "unit_price": 0.18},
    {"item_name": "Letterhead paper",                 "category": "paper",        "unit_price": 0.12},
    {"item_name": "Legal-size paper",                 "category": "paper",        "unit_price": 0.08},
    {"item_name": "Crepe paper",                      "category": "paper",        "unit_price": 0.05},
    {"item_name": "Photo paper",                      "category": "paper",        "unit_price": 0.25},
    {"item_name": "Uncoated paper",                   "category": "paper",        "unit_price": 0.06},
    {"item_name": "Butcher paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Heavyweight paper",                "category": "paper",        "unit_price": 0.20},
    {"item_name": "Standard copy paper",              "category": "paper",        "unit_price": 0.04},
    {"item_name": "Bright-colored paper",             "category": "paper",        "unit_price": 0.12},
    {"item_name": "Patterned paper",                  "category": "paper",        "unit_price": 0.15},

    # Product Types (priced per unit)
    {"item_name": "Paper plates",                     "category": "product",      "unit_price": 0.10},  # per plate
    {"item_name": "Paper cups",                       "category": "product",      "unit_price": 0.08},  # per cup
    {"item_name": "Paper napkins",                    "category": "product",      "unit_price": 0.02},  # per napkin
    {"item_name": "Disposable cups",                  "category": "product",      "unit_price": 0.10},  # per cup
    {"item_name": "Table covers",                     "category": "product",      "unit_price": 1.50},  # per cover
    {"item_name": "Envelopes",                        "category": "product",      "unit_price": 0.05},  # per envelope
    {"item_name": "Sticky notes",                     "category": "product",      "unit_price": 0.03},  # per sheet
    {"item_name": "Notepads",                         "category": "product",      "unit_price": 2.00},  # per pad
    {"item_name": "Invitation cards",                 "category": "product",      "unit_price": 0.50},  # per card
    {"item_name": "Flyers",                           "category": "product",      "unit_price": 0.15},  # per flyer
    {"item_name": "Party streamers",                  "category": "product",      "unit_price": 0.05},  # per roll
    {"item_name": "Decorative adhesive tape (washi tape)", "category": "product", "unit_price": 0.20},  # per roll
    {"item_name": "Paper party bags",                 "category": "product",      "unit_price": 0.25},  # per bag
    {"item_name": "Name tags with lanyards",          "category": "product",      "unit_price": 0.75},  # per tag
    {"item_name": "Presentation folders",             "category": "product",      "unit_price": 0.50},  # per folder

    # Large-format items (priced per unit)
    {"item_name": "Large poster paper (24x36 inches)", "category": "large_format", "unit_price": 1.00},
    {"item_name": "Rolls of banner paper (36-inch width)", "category": "large_format", "unit_price": 2.50},

    # Specialty papers
    {"item_name": "100 lb cover stock",               "category": "specialty",    "unit_price": 0.50},
    {"item_name": "80 lb text paper",                 "category": "specialty",    "unit_price": 0.40},
    {"item_name": "250 gsm cardstock",                "category": "specialty",    "unit_price": 0.30},
    {"item_name": "220 gsm poster paper",             "category": "specialty",    "unit_price": 0.35},
]

# Given below are some utility functions you can use to implement your multi-agent system

def generate_sample_inventory(paper_supplies: list, coverage: float = 0.4, seed: int = 137) -> pd.DataFrame:
    """
    Generate inventory for exactly a specified percentage of items from the full paper supply list.

    This function randomly selects exactly `coverage` × N items from the `paper_supplies` list,
    and assigns each selected item:
    - a random stock quantity between 200 and 800,
    - a minimum stock level between 50 and 150.

    The random seed ensures reproducibility of selection and stock levels.

    Args:
        paper_supplies (list): A list of dictionaries, each representing a paper item with
                               keys 'item_name', 'category', and 'unit_price'.
        coverage (float, optional): Fraction of items to include in the inventory (default is 0.4, or 40%).
        seed (int, optional): Random seed for reproducibility (default is 137).

    Returns:
        pd.DataFrame: A DataFrame with the selected items and assigned inventory values, including:
                      - item_name
                      - category
                      - unit_price
                      - current_stock
                      - min_stock_level
    """
    # Ensure reproducible random output
    np.random.seed(seed)

    # Calculate number of items to include based on coverage
    num_items = int(len(paper_supplies) * coverage)

    # Randomly select item indices without replacement
    selected_indices = np.random.choice(
        range(len(paper_supplies)),
        size=num_items,
        replace=False
    )

    # Extract selected items from paper_supplies list
    selected_items = [paper_supplies[i] for i in selected_indices]

    # Construct inventory records
    inventory = []
    for item in selected_items:
        inventory.append({
            "item_name": item["item_name"],
            "category": item["category"],
            "unit_price": item["unit_price"],
            "current_stock": np.random.randint(200, 800),  # Realistic stock range
            "min_stock_level": np.random.randint(50, 150)  # Reasonable threshold for reordering
        })

    # Return inventory as a pandas DataFrame
    return pd.DataFrame(inventory)

def init_database(db_engine: Engine, seed: int = 137) -> Engine:    
    """
    Set up the Munder Difflin database with all required tables and initial records.

    This function performs the following tasks:
    - Creates the 'transactions' table for logging stock orders and sales
    - Loads customer inquiries from 'quote_requests.csv' into a 'quote_requests' table
    - Loads previous quotes from 'quotes.csv' into a 'quotes' table, extracting useful metadata
    - Generates a random subset of paper inventory using `generate_sample_inventory`
    - Inserts initial financial records including available cash and starting stock levels

    Args:
        db_engine (Engine): A SQLAlchemy engine connected to the SQLite database.
        seed (int, optional): A random seed used to control reproducibility of inventory stock levels.
                              Default is 137.

    Returns:
        Engine: The same SQLAlchemy engine, after initializing all necessary tables and records.

    Raises:
        Exception: If an error occurs during setup, the exception is printed and raised.
    """
    try:
        # ----------------------------
        # 1. Create an empty 'transactions' table schema
        # ----------------------------
        transactions_schema = pd.DataFrame({
            "id": [],
            "item_name": [],
            "transaction_type": [],  # 'stock_orders' or 'sales'
            "units": [],             # Quantity involved
            "price": [],             # Total price for the transaction
            "transaction_date": [],  # ISO-formatted date
        })
        transactions_schema.to_sql("transactions", db_engine, if_exists="replace", index=False)

        # Set a consistent starting date
        initial_date = datetime(2025, 1, 1).isoformat()

        # ----------------------------
        # 2. Load and initialize 'quote_requests' table
        # ----------------------------
        quote_requests_df = pd.read_csv("quote_requests.csv")
        quote_requests_df["id"] = range(1, len(quote_requests_df) + 1)
        quote_requests_df.to_sql("quote_requests", db_engine, if_exists="replace", index=False)

        # ----------------------------
        # 3. Load and transform 'quotes' table
        # ----------------------------
        quotes_df = pd.read_csv("quotes.csv")
        quotes_df["request_id"] = range(1, len(quotes_df) + 1)
        quotes_df["order_date"] = initial_date

        # Unpack metadata fields (job_type, order_size, event_type) if present
        if "request_metadata" in quotes_df.columns:
            quotes_df["request_metadata"] = quotes_df["request_metadata"].apply(
                lambda x: ast.literal_eval(x) if isinstance(x, str) else x
            )
            quotes_df["job_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("job_type", ""))
            quotes_df["order_size"] = quotes_df["request_metadata"].apply(lambda x: x.get("order_size", ""))
            quotes_df["event_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("event_type", ""))

        # Retain only relevant columns
        quotes_df = quotes_df[[
            "request_id",
            "total_amount",
            "quote_explanation",
            "order_date",
            "job_type",
            "order_size",
            "event_type"
        ]]
        quotes_df.to_sql("quotes", db_engine, if_exists="replace", index=False)

        # ----------------------------
        # 4. Generate inventory and seed stock
        # ----------------------------
        inventory_df = generate_sample_inventory(paper_supplies, seed=seed)

        # Seed initial transactions
        initial_transactions = []

        # Add a starting cash balance via a dummy sales transaction
        initial_transactions.append({
            "item_name": None,
            "transaction_type": "sales",
            "units": None,
            "price": 50000.0,
            "transaction_date": initial_date,
        })

        # Add one stock order transaction per inventory item
        for _, item in inventory_df.iterrows():
            initial_transactions.append({
                "item_name": item["item_name"],
                "transaction_type": "stock_orders",
                "units": item["current_stock"],
                "price": item["current_stock"] * item["unit_price"],
                "transaction_date": initial_date,
            })

        # Commit transactions to database
        pd.DataFrame(initial_transactions).to_sql("transactions", db_engine, if_exists="append", index=False)

        # Save the inventory reference table
        inventory_df.to_sql("inventory", db_engine, if_exists="replace", index=False)

        return db_engine

    except Exception as e:
        print(f"Error initializing database: {e}")
        raise

def create_transaction(
    item_name: str,
    transaction_type: str,
    quantity: int,
    price: float,
    date: Union[str, datetime],
) -> int:
    """
    This function records a transaction of type 'stock_orders' or 'sales' with a specified
    item name, quantity, total price, and transaction date into the 'transactions' table of the database.

    Args:
        item_name (str): The name of the item involved in the transaction.
        transaction_type (str): Either 'stock_orders' or 'sales'.
        quantity (int): Number of units involved in the transaction.
        price (float): Total price of the transaction.
        date (str or datetime): Date of the transaction in ISO 8601 format.

    Returns:
        int: The ID of the newly inserted transaction.

    Raises:
        ValueError: If `transaction_type` is not 'stock_orders' or 'sales'.
        Exception: For other database or execution errors.
    """
    try:
        # Convert datetime to ISO string if necessary
        date_str = date.isoformat() if isinstance(date, datetime) else date

        # Validate transaction type
        if transaction_type not in {"stock_orders", "sales"}:
            raise ValueError("Transaction type must be 'stock_orders' or 'sales'")

        # Prepare transaction record as a single-row DataFrame
        transaction = pd.DataFrame([{
            "item_name": item_name,
            "transaction_type": transaction_type,
            "units": quantity,
            "price": price,
            "transaction_date": date_str,
        }])

        # Insert the record into the database
        transaction.to_sql("transactions", db_engine, if_exists="append", index=False)

        # Fetch and return the ID of the inserted row
        result = pd.read_sql("SELECT last_insert_rowid() as id", db_engine)
        return int(result.iloc[0]["id"])

    except Exception as e:
        print(f"Error creating transaction: {e}")
        raise

def get_all_inventory(as_of_date: str) -> Dict[str, int]:
    """
    Retrieve a snapshot of available inventory as of a specific date.

    This function calculates the net quantity of each item by summing 
    all stock orders and subtracting all sales up to and including the given date.

    Only items with positive stock are included in the result.

    Args:
        as_of_date (str): ISO-formatted date string (YYYY-MM-DD) representing the inventory cutoff.

    Returns:
        Dict[str, int]: A dictionary mapping item names to their current stock levels.
    """
    # SQL query to compute stock levels per item as of the given date
    query = """
        SELECT
            item_name,
            SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END) as stock
        FROM transactions
        WHERE item_name IS NOT NULL
        AND transaction_date <= :as_of_date
        GROUP BY item_name
        HAVING stock > 0
    """

    # Execute the query with the date parameter
    result = pd.read_sql(query, db_engine, params={"as_of_date": as_of_date})

    # Convert the result into a dictionary {item_name: stock}
    return dict(zip(result["item_name"], result["stock"]))

def get_stock_level(item_name: str, as_of_date: Union[str, datetime]) -> pd.DataFrame:
    """
    Retrieve the stock level of a specific item as of a given date.

    This function calculates the net stock by summing all 'stock_orders' and 
    subtracting all 'sales' transactions for the specified item up to the given date.

    Args:
        item_name (str): The name of the item to look up.
        as_of_date (str or datetime): The cutoff date (inclusive) for calculating stock.

    Returns:
        pd.DataFrame: A single-row DataFrame with columns 'item_name' and 'current_stock'.
    """
    # Convert date to ISO string format if it's a datetime object
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()

    # SQL query to compute net stock level for the item
    stock_query = """
        SELECT
            item_name,
            COALESCE(SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END), 0) AS current_stock
        FROM transactions
        WHERE item_name = :item_name
        AND transaction_date <= :as_of_date
    """

    # Execute query and return result as a DataFrame
    return pd.read_sql(
        stock_query,
        db_engine,
        params={"item_name": item_name, "as_of_date": as_of_date},
    )

def get_supplier_delivery_date(input_date_str: str, quantity: int) -> str:
    """
    Estimate the supplier delivery date based on the requested order quantity and a starting date.

    Delivery lead time increases with order size:
        - ≤10 units: same day
        - 11–100 units: 1 day
        - 101–1000 units: 4 days
        - >1000 units: 7 days

    Args:
        input_date_str (str): The starting date in ISO format (YYYY-MM-DD).
        quantity (int): The number of units in the order.

    Returns:
        str: Estimated delivery date in ISO format (YYYY-MM-DD).
    """
    # Debug log (comment out in production if needed)
    print(f"FUNC (get_supplier_delivery_date): Calculating for qty {quantity} from date string '{input_date_str}'")

    # Attempt to parse the input date
    try:
        input_date_dt = datetime.fromisoformat(input_date_str.split("T")[0])
    except (ValueError, TypeError):
        # Fallback to current date on format error
        print(f"WARN (get_supplier_delivery_date): Invalid date format '{input_date_str}', using today as base.")
        input_date_dt = datetime.now()

    # Determine delivery delay based on quantity
    if quantity <= 10:
        days = 0
    elif quantity <= 100:
        days = 1
    elif quantity <= 1000:
        days = 4
    else:
        days = 7

    # Add delivery days to the starting date
    delivery_date_dt = input_date_dt + timedelta(days=days)

    # Return formatted delivery date
    return delivery_date_dt.strftime("%Y-%m-%d")

def get_cash_balance(as_of_date: Union[str, datetime]) -> float:
    """
    Calculate the current cash balance as of a specified date.

    The balance is computed by subtracting total stock purchase costs ('stock_orders')
    from total revenue ('sales') recorded in the transactions table up to the given date.

    Args:
        as_of_date (str or datetime): The cutoff date (inclusive) in ISO format or as a datetime object.

    Returns:
        float: Net cash balance as of the given date. Returns 0.0 if no transactions exist or an error occurs.
    """
    try:
        # Convert date to ISO format if it's a datetime object
        if isinstance(as_of_date, datetime):
            as_of_date = as_of_date.isoformat()

        # Query all transactions on or before the specified date
        transactions = pd.read_sql(
            "SELECT * FROM transactions WHERE transaction_date <= :as_of_date",
            db_engine,
            params={"as_of_date": as_of_date},
        )

        # Compute the difference between sales and stock purchases
        if not transactions.empty:
            total_sales = transactions.loc[transactions["transaction_type"] == "sales", "price"].sum()
            total_purchases = transactions.loc[transactions["transaction_type"] == "stock_orders", "price"].sum()
            return float(total_sales - total_purchases)

        return 0.0

    except Exception as e:
        print(f"Error getting cash balance: {e}")
        return 0.0


def generate_financial_report(as_of_date: Union[str, datetime]) -> Dict:
    """
    Generate a complete financial report for the company as of a specific date.

    This includes:
    - Cash balance
    - Inventory valuation
    - Combined asset total
    - Itemized inventory breakdown
    - Top 5 best-selling products

    Args:
        as_of_date (str or datetime): The date (inclusive) for which to generate the report.

    Returns:
        Dict: A dictionary containing the financial report fields:
            - 'as_of_date': The date of the report
            - 'cash_balance': Total cash available
            - 'inventory_value': Total value of inventory
            - 'total_assets': Combined cash and inventory value
            - 'inventory_summary': List of items with stock and valuation details
            - 'top_selling_products': List of top 5 products by revenue
    """
    # Normalize date input
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()

    # Get current cash balance
    cash = get_cash_balance(as_of_date)

    # Get current inventory snapshot
    inventory_df = pd.read_sql("SELECT * FROM inventory", db_engine)
    inventory_value = 0.0
    inventory_summary = []

    # Compute total inventory value and summary by item
    for _, item in inventory_df.iterrows():
        stock_info = get_stock_level(item["item_name"], as_of_date)
        stock = stock_info["current_stock"].iloc[0]
        item_value = stock * item["unit_price"]
        inventory_value += item_value

        inventory_summary.append({
            "item_name": item["item_name"],
            "stock": stock,
            "unit_price": item["unit_price"],
            "value": item_value,
        })

    # Identify top-selling products by revenue
    top_sales_query = """
        SELECT item_name, SUM(units) as total_units, SUM(price) as total_revenue
        FROM transactions
        WHERE transaction_type = 'sales' AND transaction_date <= :date
        GROUP BY item_name
        ORDER BY total_revenue DESC
        LIMIT 5
    """
    top_sales = pd.read_sql(top_sales_query, db_engine, params={"date": as_of_date})
    top_selling_products = top_sales.to_dict(orient="records")

    return {
        "as_of_date": as_of_date,
        "cash_balance": cash,
        "inventory_value": inventory_value,
        "total_assets": cash + inventory_value,
        "inventory_summary": inventory_summary,
        "top_selling_products": top_selling_products,
    }


def search_quote_history(search_terms: List[str], limit: int = 5) -> List[Dict]:
    """
    Retrieve a list of historical quotes that match any of the provided search terms.

    The function searches both the original customer request (from `quote_requests`) and
    the explanation for the quote (from `quotes`) for each keyword. Results are sorted by
    most recent order date and limited by the `limit` parameter.

    Args:
        search_terms (List[str]): List of terms to match against customer requests and explanations.
        limit (int, optional): Maximum number of quote records to return. Default is 5.

    Returns:
        List[Dict]: A list of matching quotes, each represented as a dictionary with fields:
            - original_request
            - total_amount
            - quote_explanation
            - job_type
            - order_size
            - event_type
            - order_date
    """
    conditions = []
    params = {}

    # Build SQL WHERE clause using LIKE filters for each search term
    for i, term in enumerate(search_terms):
        param_name = f"term_{i}"
        conditions.append(
            f"(LOWER(qr.response) LIKE :{param_name} OR "
            f"LOWER(q.quote_explanation) LIKE :{param_name})"
        )
        params[param_name] = f"%{term.lower()}%"

    # Combine conditions; fallback to always-true if no terms provided
    where_clause = " AND ".join(conditions) if conditions else "1=1"

    # Final SQL query to join quotes with quote_requests
    query = f"""
        SELECT
            qr.response AS original_request,
            q.total_amount,
            q.quote_explanation,
            q.job_type,
            q.order_size,
            q.event_type,
            q.order_date
        FROM quotes q
        JOIN quote_requests qr ON q.request_id = qr.id
        WHERE {where_clause}
        ORDER BY q.order_date DESC
        LIMIT {limit}
    """

    # Execute parameterized query
    with db_engine.connect() as conn:
        result = conn.execute(text(query), params)
        return [dict(row._mapping) for row in result]

########################
########################
########################
# YOUR MULTI AGENT STARTS HERE
########################
########################
########################

# Five agents (smolagents). The orchestrator delegates; four specialists each
# own one job. The language model only reads requests and chooses tools. Prices,
# stock, dates, cash checks and ledger writes are all decided by the code below.
#
#   orchestrator_agent
#     |-- quoting_agent            read request, search history, price lines
#     |-- inventory_agent          check stock, plan and place supplier orders
#     |-- sales_agent              record sales and write the customer reply
#     |-- business_advisor_agent   cash and financial review

import json
import re
import sys

from typing import Optional

from smolagents import OpenAIModel, ToolCallingAgent, tool

# ---------------------------------------------------------------------------
# Business rules
# ---------------------------------------------------------------------------

# The catalogue unit_price is what the company pays its supplier (the starter
# database books opening stock at that price). Customers pay a markup on it.
SELLING_MARKUP = 1.25
# (minimum quantity on a line, discount). The largest discount still sells above cost.
BULK_DISCOUNT_TIERS = [(5000, 0.15), (1000, 0.10), (500, 0.05)]
SHEETS_PER_REAM = 500

CATALOG = {item["item_name"]: item for item in paper_supplies}

# State of the request being handled. The harness resets it for every request.
current_request: Dict = {}


def start_request(request_text: str, request_date: str) -> None:
    """Reset the shared state before the agents handle a new request."""
    current_request.clear()
    current_request.update(
        text=request_text,
        date=request_date,
        deadline=parse_deadline(request_text),
        lines=None,        # filled by the quoting tool
        planned=False,     # set once inventory has checked every line
        reply=None,        # filled by the sales tool
    )


def parse_deadline(request_text: str) -> Optional[str]:
    """Return the delivery deadline written as 'April 15, 2025', or None."""
    match = re.search(r"\bby\s+([A-Z][a-z]+ \d{1,2}, \d{4})", request_text)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def discount_for(quantity: int) -> float:
    """Bulk discount rate for one line."""
    return next((rate for minimum, rate in BULK_DISCOUNT_TIERS if quantity >= minimum), 0.0)


def stock_on_hand(item_name: str, as_of_date: str) -> int:
    """Units of an item in stock on a date (wraps the starter helper)."""
    return int(get_stock_level(item_name, as_of_date)["current_stock"].iloc[0])


def decline(line: Dict, reason: str) -> None:
    """Mark a line as not supplied, with a customer-safe reason."""
    line.update(status="declined", reason=reason)


# ---------------------------------------------------------------------------
# Quoting tools
# ---------------------------------------------------------------------------

@tool
def read_customer_request() -> str:
    """Return the customer's request exactly as written, plus the catalogue item names."""
    return (
        f"REQUEST (dated {current_request['date']}):\n{current_request['text']}\n\n"
        f"CATALOGUE ITEM NAMES:\n{', '.join(CATALOG)}"
    )


@tool
def find_similar_quotes(keyword: str) -> str:
    """Look up past quotes that mention a keyword, for context only.

    Args:
        keyword: one word from the request, such as an item or event type.
    """
    matches = search_quote_history([keyword], limit=3)
    if not matches:
        return "No similar past quotes."
    return "\n".join(
        f"- total ${float(m['total_amount']):.2f}, {m['order_size']} {m['event_type']} order"
        for m in matches
    )


@tool
def price_order(items: list) -> str:
    """Price every item the customer asked for. Call exactly once with ALL items.

    Args:
        items: list of objects, one per requested item, each with keys
            "requested" (the customer's own words), "catalog_name" (an exact
            catalogue item name, or null if nothing matches), "quantity" (the
            number the customer wrote) and "unit" ("sheets", "reams",
            "packets" or "units").
    """
    if current_request["lines"] is not None:
        return "This request is already priced. Do not price it again."
    if isinstance(items, str):
        items = json.loads(items)

    lines: Dict[str, Dict] = {}
    for position, item in enumerate(items):
        requested = str(item.get("requested") or f"item {position + 1}")
        name = item.get("catalog_name")
        unit = str(item.get("unit", "units")).lower()
        try:
            quantity = int(float(str(item.get("quantity", 0)).replace(",", "")))
        except ValueError:
            quantity = 0
        if unit.startswith("ream"):
            quantity *= SHEETS_PER_REAM

        line = {"requested": requested, "item_name": name, "quantity": quantity,
                "status": "priced", "reason": ""}
        key = f"unmatched-{position}"
        if name not in CATALOG:
            decline(line, "we do not carry this item")
        elif quantity <= 0:
            decline(line, "please confirm the quantity you need")
        elif unit.startswith("pack"):
            decline(line, "please tell us how many individual units you need, "
                          "as we do not sell by the packet")
        else:
            key = name
            if key in lines:  # same catalogue item asked for twice: combine it
                lines[key]["quantity"] += quantity
                lines[key]["requested"] += f" + {requested}"
                continue
        lines[key] = line

    for line in lines.values():
        if line["status"] == "priced":
            rate = discount_for(line["quantity"])
            list_price = CATALOG[line["item_name"]]["unit_price"] * SELLING_MARKUP
            line.update(list_price=list_price, discount=rate,
                        total=round(list_price * (1 - rate) * line["quantity"], 2))

    current_request["lines"] = list(lines.values())
    return "\n".join(
        f"- {l['requested']}: "
        + (f"{l['quantity']} x {l['item_name']}, ${l['total']:.2f}"
           if l["status"] == "priced" else f"declined, {l['reason']}")
        for l in current_request["lines"]
    )


# ---------------------------------------------------------------------------
# Inventory tools
# ---------------------------------------------------------------------------

@tool
def view_inventory() -> str:
    """List every item currently in stock."""
    stock = get_all_inventory(current_request["date"])
    return "\n".join(f"- {name}: {int(units)}" for name, units in sorted(stock.items()))


@tool
def plan_fulfilment() -> str:
    """Check stock for each priced line and decide what must be ordered from the supplier."""
    if current_request["lines"] is None:
        return "Nothing is priced yet. The quoting agent must call price_order first."

    date, deadline = current_request["date"], current_request["deadline"]
    cash_available = get_cash_balance(date)
    report = []
    for line in current_request["lines"]:
        if line["status"] != "priced":
            continue
        name, quantity = line["item_name"], line["quantity"]
        shortfall = max(quantity - stock_on_hand(name, date), 0)
        arrival = get_supplier_delivery_date(date, shortfall) if shortfall else date
        cost = round(shortfall * CATALOG[name]["unit_price"], 2)

        if deadline and arrival > deadline:
            decline(line, f"we do not hold enough stock and new stock would arrive on "
                          f"{arrival}, after your {deadline} deadline")
        elif cost > cash_available:
            decline(line, "we cannot source this quantity at present")
        else:
            cash_available -= cost
            line.update(status="planned", shortfall=shortfall, cost=cost, delivery=arrival)
        report.append(f"- {name}: {line['status']}, supplier units needed {shortfall}")

    current_request["planned"] = True
    return "\n".join(report) or "No lines can be supplied."


@tool
def place_supplier_orders() -> str:
    """Order the missing units for every planned line from the supplier."""
    if not current_request["planned"]:
        return "Call plan_fulfilment first."
    placed = []
    for line in current_request["lines"]:
        if line["status"] == "planned" and line["shortfall"] and not line.get("ordered"):
            create_transaction(line["item_name"], "stock_orders", line["shortfall"],
                               line["cost"], current_request["date"])
            line["ordered"] = True
            placed.append(f"- {line['shortfall']} x {line['item_name']}, "
                          f"arriving {line['delivery']}")
    return "\n".join(placed) or "No supplier orders were needed."


# ---------------------------------------------------------------------------
# Sales tool
# ---------------------------------------------------------------------------

def build_customer_reply(lines: List[Dict]) -> str:
    """Write the customer-facing reply. It contains no cost, margin, cash or stock data."""
    sold = [l for l in lines if l["status"] == "sold"]
    declined = [l for l in lines if l["status"] != "sold"]
    parts = []
    if sold:
        parts.append("Thank you. We have confirmed the following:")
        for l in sold:
            discount = (f", less a {l['discount']:.0%} bulk discount for "
                        f"{l['quantity']:,} units" if l["discount"] else "")
            source = ("includes stock we are bringing in for you"
                      if l["shortfall"] else "from current stock")
            parts.append(
                f"- {l['requested']}: {l['quantity']:,} x {l['item_name']} at "
                f"${l['list_price']:.4f} each{discount} = ${l['total']:.2f}. "
                f"Expected delivery {l['delivery']} ({source}).")
        parts.append(f"Order total: ${sum(l['total'] for l in sold):.2f}")
        parts.append("Items are supplied by paper type as named above. Please contact "
                     "us if you need a specific size, colour or finish.")
    else:
        parts.append("Thank you for your request. We are unable to confirm an order.")
    if declined:
        parts.append("Not included:")
        parts += [f"- {l['requested']}: {l['reason']}." for l in declined]
    return "\n".join(parts)


@tool
def finalise_sale() -> str:
    """Record the sale of every planned line and return the reply for the customer."""
    if current_request["reply"]:
        return current_request["reply"]
    if not current_request["planned"]:
        return "Call plan_fulfilment first."

    date = current_request["date"]
    for line in current_request["lines"]:
        if line["status"] != "planned":
            continue
        # Final guard: never sell more than the ledger holds.
        if stock_on_hand(line["item_name"], date) < line["quantity"]:
            return "Stock is still short. The inventory agent must call place_supplier_orders."
        create_transaction(line["item_name"], "sales", line["quantity"], line["total"], date)
        line["status"] = "sold"

    current_request["reply"] = build_customer_reply(current_request["lines"])
    return current_request["reply"]


# ---------------------------------------------------------------------------
# Business advisor tools
# ---------------------------------------------------------------------------

@tool
def check_cash_balance(as_of_date: str) -> str:
    """Return the company's cash balance. Internal use only.

    Args:
        as_of_date: date as YYYY-MM-DD.
    """
    return f"${get_cash_balance(as_of_date):.2f}"


@tool
def review_financials(as_of_date: str) -> str:
    """Return cash, inventory value and top sellers. Internal use only.

    Args:
        as_of_date: date as YYYY-MM-DD.
    """
    report = generate_financial_report(as_of_date)
    low_stock = pd.read_sql("SELECT item_name, min_stock_level FROM inventory", db_engine)
    low = [row.item_name for row in low_stock.itertuples()
           if stock_on_hand(row.item_name, as_of_date) < row.min_stock_level]
    top = [p["item_name"] for p in report["top_selling_products"] if p["item_name"]]
    return (f"Cash ${report['cash_balance']:.2f}; inventory value "
            f"${report['inventory_value']:.2f}; total assets ${report['total_assets']:.2f}; "
            f"top sellers: {', '.join(top) or 'none'}; "
            f"below minimum stock: {', '.join(low) or 'none'}.")


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------

QUOTING_INSTRUCTIONS = """
1. Call read_customer_request.
2. Optionally call find_similar_quotes once.
3. Call price_order exactly once with EVERY item the customer listed.
Matching rules for catalog_name:
- Match on the paper type; ignore size and colour ("A4 glossy paper" or
  "A3 glossy paper" is "Glossy paper").
- "A4 paper" is "A4 paper". "Printer paper" or "printing paper" is "Standard copy paper".
- Poster boards of 24x36 inches are "Large poster paper (24x36 inches)".
- Use null when nothing is genuinely the same product (for example balloons or
  tickets, or plain A3 paper with no paper type). Never substitute a different product.
Report the quantity exactly as written; use unit "reams" or "packets" when the customer does.
"""


def build_agents(model) -> ToolCallingAgent:
    """Create the five agents and return the orchestrator."""
    quoting_agent = ToolCallingAgent(
        name="quoting_agent",
        description="Reads the current customer request and prices every item.",
        instructions=QUOTING_INSTRUCTIONS,
        tools=[read_customer_request, find_similar_quotes, price_order],
        model=model, max_steps=6,
    )
    inventory_agent = ToolCallingAgent(
        name="inventory_agent",
        description="Checks stock for the priced lines and orders shortfalls from the supplier.",
        instructions="Call plan_fulfilment, then place_supplier_orders. Use view_inventory "
                     "only if you are asked about stock.",
        tools=[view_inventory, plan_fulfilment, place_supplier_orders],
        model=model, max_steps=5,
    )
    sales_agent = ToolCallingAgent(
        name="sales_agent",
        description="Records the sale after inventory has planned it and returns the reply.",
        instructions="Call finalise_sale once and return its text unchanged.",
        tools=[finalise_sale],
        model=model, max_steps=3,
    )
    business_advisor_agent = ToolCallingAgent(
        name="business_advisor_agent",
        description="Internal finance review. Never used for customer replies.",
        instructions="Use the tools for every figure. Give two short, factual recommendations.",
        tools=[check_cash_balance, review_financials],
        model=model, max_steps=4,
    )
    return ToolCallingAgent(
        name="orchestrator_agent",
        description="Coordinates the specialist agents.",
        instructions=(
            "For a customer request, delegate in this order and wait for each to finish: "
            "1) quoting_agent, 2) inventory_agent, 3) sales_agent. Then give the sales "
            "agent's reply as your final answer, unchanged. For an internal management "
            "question, delegate to business_advisor_agent only. Never do a specialist's "
            "work yourself and never reveal cash, cost or margin to a customer."
        ),
        tools=[],
        managed_agents=[quoting_agent, inventory_agent, sales_agent, business_advisor_agent],
        model=model, max_steps=8,
    )


def create_model() -> OpenAIModel:
    """Model served by the Udacity (Vocareum) OpenAI-compatible endpoint."""
    dotenv.load_dotenv()
    api_key = os.getenv("UDACITY_OPENAI_API_KEY")
    if not api_key or api_key == "paste_your_key_here":
        sys.exit("Add UDACITY_OPENAI_API_KEY to a .env file next to this script.")
    return OpenAIModel(model_id="gpt-4o-mini", api_base="https://openai.vocareum.com/v1",
                       api_key=api_key, temperature=0.0)


def handle_request(orchestrator, request_text: str, request_date: str) -> Dict:
    """Run one customer request through the agents and report what happened."""
    start_request(request_text, request_date)
    orchestrator.run(f"Handle this customer request dated {request_date}:\n{request_text}")

    # If the model skipped a step after pricing, finish the remaining steps in
    # the same order so a request is never left half processed. This is logged.
    completed_by_code = False
    if current_request["lines"] is not None and current_request["reply"] is None:
        completed_by_code = True
        if not current_request["planned"]:
            plan_fulfilment()
        place_supplier_orders()
        finalise_sale()

    lines = current_request["lines"] or []
    sold = sum(l["status"] == "sold" for l in lines)
    if not lines:
        status = "not_processed"
    elif sold == len(lines):
        status = "fulfilled"
    elif sold:
        status = "partially_fulfilled"
    else:
        status = "declined"

    return {
        "status": status,
        "response": current_request["reply"]
        or "We could not process your request. A member of our team will contact you.",
        "lines_sold": sold,
        "lines_declined": len(lines) - sold,
        "decline_reasons": "; ".join(
            f"{l['requested']}: {l['reason']}" for l in lines if l["status"] != "sold"),
        "completed_by_code": completed_by_code,
    }


########################
# Evaluation harness (from the starter)
########################

def run_test_scenarios(model=None):

    print("Initializing Database...")
    init_database(db_engine)
    try:
        quote_requests_sample = pd.read_csv("quote_requests_sample.csv")
        quote_requests_sample["request_date"] = pd.to_datetime(
            quote_requests_sample["request_date"], format="%m/%d/%y", errors="coerce"
        )
        quote_requests_sample.dropna(subset=["request_date"], inplace=True)
        quote_requests_sample = quote_requests_sample.sort_values("request_date")
    except Exception as e:
        print(f"FATAL: Error loading test data: {e}")
        return

    # Get initial state
    initial_date = quote_requests_sample["request_date"].min().strftime("%Y-%m-%d")
    report = generate_financial_report(initial_date)
    current_cash = report["cash_balance"]
    current_inventory = report["inventory_value"]

    # INITIALIZE YOUR MULTI AGENT SYSTEM HERE
    orchestrator = build_agents(model or create_model())

    results = []
    for idx, row in quote_requests_sample.iterrows():
        request_id = idx + 1
        request_date = row["request_date"].strftime("%Y-%m-%d")

        print(f"\n=== Request {request_id} ===")
        print(f"Context: {row['job']} organizing {row['event']}")
        print(f"Request Date: {request_date}")
        print(f"Cash Balance: ${current_cash:.2f}")
        print(f"Inventory Value: ${current_inventory:.2f}")

        # USE YOUR MULTI AGENT SYSTEM TO HANDLE THE REQUEST
        cash_before = get_cash_balance(request_date)
        try:
            outcome = handle_request(orchestrator, row["request"], request_date)
        except Exception as e:
            sys.exit(f"Stopped at request {request_id}: {type(e).__name__}: {e}")

        # Update state
        report = generate_financial_report(request_date)
        current_cash = report["cash_balance"]
        current_inventory = report["inventory_value"]

        print(f"Response: {outcome['response']}")
        print(f"Updated Cash: ${current_cash:.2f}")
        print(f"Updated Inventory: ${current_inventory:.2f}")

        results.append({
            "request_id": request_id,
            "request_date": request_date,
            "cash_balance": round(current_cash, 2),
            "cash_change": round(current_cash - cash_before, 2),
            "inventory_value": round(float(current_inventory), 2),
            **outcome,
        })

    # Final report
    final_date = quote_requests_sample["request_date"].max().strftime("%Y-%m-%d")
    final_report = generate_financial_report(final_date)
    print("\n===== FINAL FINANCIAL REPORT =====")
    print(f"Final Cash: ${final_report['cash_balance']:.2f}")
    print(f"Final Inventory: ${final_report['inventory_value']:.2f}")

    # Save results
    pd.DataFrame(results).to_csv("test_results.csv", index=False)

    # Internal management review by the business advisor (not sent to customers)
    start_request("", final_date)
    review = orchestrator.run(
        f"Internal management question: review the company's finances as of {final_date}.")
    with open("business_review.txt", "w", encoding="utf-8") as file:
        file.write(str(review))

    return results


if __name__ == "__main__":
    results = run_test_scenarios()
    if results and len(results) == 20:
        from build_report import build_report
        build_report()
        print("Wrote test_results.csv and Reflection-Report.docx")
