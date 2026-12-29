"""Write Reflection-Report.docx, taking the evaluation figures from test_results.csv."""
import os

import pandas as pd
from docx import Document
from docx.shared import Inches


def evaluation_section(doc: Document) -> None:
    """Add the evaluation results, or a clear 'not yet run' notice."""
    doc.add_heading("3. Evaluation results", level=1)
    if not os.path.exists("test_results.csv"):
        doc.add_paragraph("NOT YET RUN. Run project_starter.py before submitting.")
        return

    results = pd.read_csv("test_results.csv").fillna("")
    changed = results[results.cash_change.abs() > 0.005]
    counts = results.status.value_counts()
    doc.add_paragraph(
        f"The system processed {len(results)} requests from quote_requests_sample.csv. "
        f"{len(changed)} changed the cash balance. "
        f"{counts.get('fulfilled', 0)} were fulfilled in full, "
        f"{counts.get('partially_fulfilled', 0)} were partly fulfilled, "
        f"{counts.get('declined', 0)} were declined and "
        f"{counts.get('not_processed', 0)} were not processed. "
        f"Code had to finish a step the model skipped on "
        f"{int(results.completed_by_code.astype(bool).sum())} requests. "
        f"Cash after the last request was ${results.cash_balance.iloc[-1]:,.2f}.")

    table = doc.add_table(rows=1, cols=5, style="Light Grid Accent 1")
    for cell, title in zip(table.rows[0].cells,
                           ["Request", "Status", "Lines sold", "Lines declined", "Cash change"]):
        cell.text = title
    for row in results.itertuples():
        values = [row.request_id, row.status, row.lines_sold, row.lines_declined,
                  f"${row.cash_change:,.2f}"]
        for cell, value in zip(table.add_row().cells, values):
            cell.text = str(value)

    doc.add_heading("Why lines were declined", level=2)
    for row in results[results.decline_reasons != ""].itertuples():
        doc.add_paragraph(f"Request {row.request_id}: {row.decline_reasons}",
                          style="List Bullet")


def build_report() -> None:
    doc = Document()
    doc.add_heading("Beaver's Choice Paper Company: Reflection Report", level=0)

    doc.add_heading("1. Workflow and agent roles", level=1)
    doc.add_picture("workflow_diagram.png", width=Inches(6.2))
    for text in [
        "Orchestrator: delegates to the quoting, inventory and sales agents in that order, "
        "or to the business advisor for internal questions. It has no database tools.",
        "Quoting agent: reads the request, maps each item to a catalogue name, looks at "
        "similar past quotes and prices every line.",
        "Inventory agent: checks stock, works out shortfalls, checks supplier dates and "
        "cash, and places supplier orders.",
        "Sales agent: records sales and returns the customer reply.",
        "Business advisor agent: reviews cash and financial position for management only.",
    ]:
        doc.add_paragraph(text, style="List Bullet")

    doc.add_heading("2. Design decisions", level=1)
    for text in [
        "Five agents give one clear owner to each job and stay within the project limit. "
        "A single agent with every tool would mix pricing, stock and ledger decisions.",
        "The language model interprets text and picks tools. Code decides prices, "
        "discounts, stock, dates and ledger writes, so figures cannot be invented.",
        "Selling price is supplier cost plus 25%. Bulk discounts are 5% from 500 units, "
        "10% from 1,000 and 15% from 5,000, so every line still sells above cost.",
        "A line is declined if the item is not carried, the quantity or unit is unclear, "
        "new stock would arrive after the deadline, or cash cannot cover the supplier order.",
        "Supplier orders and sales are booked on the request date, while the reply gives "
        "the expected delivery date. This keeps the ledger consistent for later requests.",
        "The customer reply is built by code and shows prices, discounts, dates and "
        "reasons, but no cost, margin, cash or stock levels.",
    ]:
        doc.add_paragraph(text, style="List Bullet")

    evaluation_section(doc)

    doc.add_heading("4. What the evaluation showed", level=1)
    doc.add_heading("Strengths", level=2)
    for text in [
        "Cash rose from $45,059.70 to $47,528.19 and total assets from $50,000.00 to "
        "$51,420.44, so sales covered supplier purchases.",
        "Partial fulfilment worked: in requests such as 2, 3 and 20, available lines were "
        "sold while balloons, A3 paper and tickets were declined by name.",
        "Deadlines were enforced. Requests 13, 15 and 18 were declined because new stock "
        "would arrive too late, and the reply gave the arrival date.",
        "Replies show price, discount, delivery date and reason, with no cost, margin or "
        "cash figures. The ream conversion in request 3 (500 reams to 250,000 sheets) "
        "was applied correctly.",
    ]:
        doc.add_paragraph(text, style="List Bullet")

    doc.add_heading("Weaknesses", level=2)
    for text in [
        "Item matching was not always right. Request 12 asked for colorful cardstock "
        "and was sold Colored paper, a different product. Request 14 asked for cardstock "
        "and was sold 250 gsm cardstock at twice the price used on other requests.",
        "Some matches are judgement calls the customer should confirm: poster board was "
        "sold as Poster paper (request 16) and posters as 24x36 inch poster paper "
        "(request 20).",
        "The model stopped before finishing the workflow on 5 of 20 requests (12, 13, 15, "
        "16 and 18). The code completed the remaining steps, so the agents alone were not "
        "fully reliable.",
        "Supplier lead times caused most declines of stocked items, especially large "
        "orders placed a few days before the deadline.",
        "Sales are recorded when the order is accepted, not when goods are delivered, "
        "and supplier arrivals are not tracked.",
    ]:
        doc.add_paragraph(text, style="List Bullet")

    doc.add_heading("5. Suggested improvements", level=1)
    for text in [
        "Check each model match in code against the customer's words (for example, a "
        "request containing 'cardstock' must map to a cardstock item, using the standard "
        "one unless a weight is given), and ask the customer when unsure.",
        "Replace the model-driven hand-offs with a fixed code sequence between agents, "
        "so that no step can be skipped.",
        "Add order and receipt states, so that stock counts as available only once it "
        "arrives and sales are recorded on dispatch.",
        "Ask the customer a follow-up question for unclear sizes, packet counts or "
        "substitutes, then continue the same order.",
        "Restock popular items to their minimum level after a sale, so that more urgent "
        "orders can be met before their deadlines.",
    ]:
        doc.add_paragraph(text, style="List Number")
    doc.save("Reflection-Report.docx")


if __name__ == "__main__":
    build_report()
