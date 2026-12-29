# Beaver's Choice Paper Company: multi-agent system

## Run (from this folder, Python 3.10-3.12)
1. `python -m venv .venv`, then activate it (Windows: `.venv\Scripts\activate`)
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and put your Udacity key in it. Do not commit `.env`.
4. `python project_starter.py`

This runs all 20 official requests and writes `test_results.csv`,
`Reflection-Report.docx` (with the real figures) and `business_review.txt`.

## Files
- `project_starter.py`: starter helpers and data loading, followed by the five agents
- `workflow_diagram.png` / `.dot`: agents, tools, helpers and data flow
- `build_report.py`: builds the reflection report from `test_results.csv`
- `quotes.csv`, `quote_requests.csv`, `quote_requests_sample.csv`: starter data
