# Text-to-SQL MCP Agentic System

An end-to-end Text-to-SQL assistant built on FastAPI, OpenAI function calling, and the Model Context Protocol (MCP). It runs a read-only SQLite explorer server via MCP tools, lets an LLM plan SQL queries safely, and serves a polished web UI that renders tables and charts.

## What This Repo Contains

- A FastAPI service with `/query` and `/health` endpoints.
- An MCP SQLite tool server that exposes schema discovery, safe SQL execution, and chart generation.
- A client-side web UI that sends questions and renders Markdown, tables, and generated charts.
- A sample SQLite database (`chinook.db`) and helper/test scripts.

## Architecture At A Glance

1. **Browser UI** posts a natural-language question to `/query`.
2. **FastAPI** calls `SQLAgentMCP` which:
   - Spawns the MCP SQLite tool server over stdio.
   - Asks the LLM to call MCP tools (list tables, get schema, execute SQL).
   - Enforces a tool-driven reasoning loop and strict output format.
3. **MCP SQLite server** executes safe, read-only SQL and optionally generates charts.
4. **FastAPI** returns the final formatted response; the UI renders it (including charts).

## Repository Layout

```text
.
├── .env                      # Local environment variables (OPENAI_API_KEY)
├── agent.log                 # Server/agent log output
├── chinook.db                # Sample SQLite database (Chinook)
├── OPTIMIZATION_PLAN.md      # Latency/cost optimization notes
├── README.md                 # This file
├── scripts/                  # Helper and test scripts
│   ├── inspect_db.py          # Simple DB inspection
│   ├── test_connection_simple.py  # MCP stdio connectivity test
│   ├── test_evil_walks.py     # Example API query (track lookup)
│   ├── test_mcp_locally.py    # Direct tool calls without the LLM
│   ├── test_openai_simple.py  # Simple OpenAI API test
│   └── verify_api_final.py    # End-to-end API test
└── src/
    ├── __init__.py
    ├── api.py                 # FastAPI app (routes + static UI)
    ├── agent_client.py        # LLM + MCP orchestration
    ├── mcp_sqlite_server.py   # MCP tool server for SQLite + charts
    └── static/
        ├── index.html         # Web UI
        ├── script.js          # Frontend behavior + Markdown rendering
        ├── style.css          # UI styling
        └── charts/            # Generated chart images
```

## Core Components

### `src/api.py` (FastAPI Service)

- Initializes a lazily-created `SQLAgentMCP`.
- Exposes:
  - `GET /` to serve the UI.
  - `POST /query` to handle questions.
  - `GET /health` for readiness checks.
- Mounts static assets from `src/static`.
- Logs to console and `agent.log`.

### `src/agent_client.py` (Agent Orchestrator)

- Creates an MCP stdio client to the local tool server.
- Retrieves MCP tool schemas and maps them to OpenAI function tools.
- Runs an iterative reasoning loop (up to 10 tool-call steps).
- Uses model `gpt-4o-mini` and enforces structured responses:
  - Bullet-point answers.
  - Mandatory chart generation for ranked/trend/comparison queries.
  - Automatically appends chart images if generated.

### `src/mcp_sqlite_server.py` (MCP SQLite + Charts)

Exposes MCP tools:
- `list_tables`: list database tables.
- `get_table_schema`: show columns, types, and PKs.
- `get_related_tables`: show foreign key relations.
- `execute_sql`: run **SELECT-only** queries with a 50-row cap.
- `visualize_result`: generate charts from query output:
  - Uses matplotlib (headless) and writes to `src/static/charts`.
  - Returns a chart URL like `/static/charts/chart_xxxxxxxx.png`.

## API Surface

### `POST /query`

Request body:
```json
{ "question": "Who are the top 5 customers by invoice total?" }
```

Response:
```json
{
  "question": "Who are the top 5 customers by invoice total?",
  "answer": "Short summary...\n- bullet 1\n- bullet 2\n\n![Chart Title](/static/charts/chart_abc12345.png)"
}
```

### `GET /health`

```json
{ "status": "ok" }
```

## Frontend Behavior

- `src/static/index.html` is a single-page UI.
- `src/static/script.js`:
  - Sends questions to `/query`.
  - Renders Markdown-like output (bold, lists, tables, images).
  - Displays a reasoning progress tracker.
  - Stores recent searches in `localStorage`.
- `src/static/style.css` controls layout and the chart/table styling.

## Safety Guarantees

- SQLite connections are read-only (`mode=ro`).
- `execute_sql` enforces `SELECT`-only queries.
- Common dangerous keywords are blocked even inside SELECT statements.
- Results are capped to 50 rows per query.

## Setup

### Prerequisites
- Python 3.12+
- An OpenAI API key

### Install

```powershell
cd c:\Users\chand\Agenti_Projects\Agetic_text_Sql
python -m venv venv
.\venv\Scripts\activate
pip install fastapi uvicorn openai mcp python-dotenv pandas matplotlib
```

### Configure Environment

Create a `.env` file in the repo root:
```env
OPENAI_API_KEY=your_api_key_here
```

## Run The App

```powershell
.\venv\Scripts\python.exe -m uvicorn src.api:app --reload
```

Open `http://localhost:8000` to use the UI.

## Testing / Utilities

- MCP tools directly:
  ```powershell
  .\venv\Scripts\python.exe scripts\test_mcp_locally.py
  ```
- OpenAI connectivity:
  ```powershell
  .\venv\Scripts\python.exe scripts\test_openai_simple.py
  ```
- MCP stdio connection check:
  ```powershell
  .\venv\Scripts\python.exe scripts\test_connection_simple.py
  ```
- API end-to-end:
  ```powershell
  .\venv\Scripts\python.exe scripts\verify_api_final.py
  ```

## Logs

- `agent.log` captures tool calls, steps, and errors.
- Tail it in PowerShell:
  ```powershell
  Get-Content -Path agent.log -Wait
  ```

## Troubleshooting

- **`OPENAI_API_KEY` missing**: Ensure `.env` exists or the variable is set in your shell.
- **No charts showing**: Confirm `src/static/charts` is writable and the returned URL is `/static/charts/...`.
- **MCP tool errors**: Run `scripts/test_connection_simple.py` to validate stdio transport.
- **Empty results**: The agent uses schema discovery; check that `chinook.db` is present and readable.

## Notes On Extensibility

- Swap `chinook.db` by updating `DB_PATH` in `src/mcp_sqlite_server.py`.
- Update the system prompt in `src/agent_client.py` to adjust agent behavior.
- Add MCP tools (e.g., caching, custom analytics) within `src/mcp_sqlite_server.py`.
