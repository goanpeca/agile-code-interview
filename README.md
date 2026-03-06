# Fraud Detection API

[![CI](https://github.com/goanpeca/agile-code-interview/actions/workflows/ci.yml/badge.svg)](https://github.com/goanpeca/agile-code-interview/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)

A small Python API that processes financial transactions and flags potentially suspicious activity using Claude (Anthropic LLM).

## Stack

| Layer | Choice | Why |
|-------|--------|-----|
| **Web framework** | [FastAPI](https://fastapi.tiangolo.com/) | Async-ready, automatic OpenAPI docs, Pydantic-native validation |
| **ORM / models** | [SQLModel](https://sqlmodel.tiangolo.com/) | Combines SQLAlchemy + Pydantic — one class is both the DB table and the API schema |
| **Migrations** | [Alembic](https://alembic.sqlalchemy.org/) | Industry-standard SQLAlchemy migration tool; autogenerate from model changes |
| **Database** | SQLite | Zero-config, single-file DB — perfect for a portable prototype |
| **LLM** | [Anthropic SDK](https://docs.anthropic.com/en/api) (Claude) via [Pydantic AI](https://ai.pydantic.dev/) | Agent-based structured output — the LLM returns a validated Pydantic model, eliminating manual JSON parsing |
| **CLI** | [Typer](https://typer.tiangolo.com/) | Type-annotated CLI framework — analyze transactions from the terminal |
| **Env config** | python-dotenv | Loads `.env` into `os.environ` at startup |
| **Linting/formatting** | Ruff | Single tool replaces flake8 + isort + black — fast, minimal config |
| **Frontend** | [HTMX](https://htmx.org/) | Server-rendered HTML fragments — no JS build step, minimal client-side code |
| **Pre-commit** | pre-commit framework | Enforces code quality on every commit |
| **CI** | GitHub Actions | Runs lint + tests on Python 3.11 & 3.12 for every push/PR |

## Architecture decisions

1. **Modular package layout** — The `app/` package separates concerns: `models.py` (DB tables), `schemas.py` (request/response validation), `services.py` (LLM agent), `database.py` (engine/session), `templates.py` (HTML rendering), `cli.py` (Typer CLI), and `routers/` (API + UI routes). `main.py` is a thin entrypoint.

2. **SQLModel instead of raw sqlite3** — The `Transaction` class serves as both the SQLAlchemy table model and the Pydantic response schema. This eliminates duplication between DB and API layers. FastAPI's `Depends()` injects a session per request for clean transaction management.

3. **Alembic for migrations** — Even for a prototype, having versioned schema changes is good practice. The autogenerate feature detects model changes and creates migration scripts automatically. `render_as_batch=True` is enabled for SQLite compatibility (SQLite doesn't support `ALTER TABLE` for all operations).

4. **Claude via Pydantic AI** — A Pydantic AI `Agent` with `output_type=RiskResult` handles the Claude integration. The agent automatically extracts structured output into a validated Pydantic model, replacing manual `json.loads()` parsing. System prompt and user prompt are cleanly separated. A `TransactionInput` model provides typed input data to the agent.

5. **Structured output via Pydantic AI** — Instead of prompt-engineering Claude to return raw JSON and parsing it manually, the `Agent` uses Pydantic AI's built-in structured output extraction. This gives automatic validation, retries on malformed responses, and type-safe results.

6. **HTMX dashboard** — The root `/` serves an interactive terminal-style dashboard. Transactions can be created, listed, and analyzed entirely in the browser without page reloads. HTMX swaps HTML fragments returned by `/ui/*` endpoints, keeping all rendering server-side with zero JS build tooling.

7. **Pre-commit with Ruff** — Ruff handles both linting and formatting in a single fast pass. Additional hooks catch trailing whitespace, missing newlines, and YAML issues.

8. **Typer CLI** — The `fraud-cli` command provides terminal access to transaction listing and risk analysis. Installed automatically via `[project.scripts]` in pyproject.toml.

9. **GitHub Actions CI** — Every push and PR runs ruff lint/format checks and the full test suite on Python 3.11 and 3.12.

## Setup

### Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)

### Install

```bash
# Create and activate a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate

# Install the project with dev dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

### Configure

Create a `.env` file in the project root (see `.env.example`):

```
ANTHROPIC_API_KEY=your-api-key-here
```

### Run database migrations

```bash
# Apply all migrations (creates transactions.db if needed)
alembic upgrade head
```

## Running the server

```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`. The HTMX dashboard is at the root (`/`) and interactive API docs are at `/docs`.

## CLI

After installing the project (`pip install -e .`), the `fraud-cli` command is available:

```bash
# List all stored transactions
fraud-cli list

# Analyze a transaction for fraud risk
fraud-cli analyze txn_a1b2c3d4
```

Example output:

```
Analyzing transaction txn_a1b2c3d4...

Transaction: txn_a1b2c3d4
Risk Score:  0.82
Risk Level:  high
Reason:      Large transaction amount and merchant associated with crypto exchange activity.
```

## HTMX Dashboard

The root `/` serves an interactive terminal-style dashboard where you can create transactions, view them in a table, and trigger risk analysis — all without page reloads.

![Fraud Detection Dashboard](https://raw.githubusercontent.com/goanpeca/agile-code-interview/refs/heads/main/images/ui-dashboard.png)

### GET /

Returns the full HTML dashboard page. Features:

- **New Transaction** form to create transactions inline
- **Transactions table** with all stored records
- **SCAN** button on each row to trigger Claude risk analysis
- Risk results displayed as inline cards with color-coded badges (green/amber/red)

## API Endpoints

### POST /transactions

Create and store a new financial transaction.

**Request:**

```bash
curl -X POST http://localhost:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user_123",
    "amount": 9500,
    "currency": "USD",
    "merchant": "CryptoExchange",
    "country": "US"
  }'
```

**Response (201):**

```json
{
  "id": "txn_a1b2c3d4",
  "user_id": "user_123",
  "amount": 9500.0,
  "currency": "USD",
  "merchant": "CryptoExchange",
  "country": "US"
}
```

### POST /transactions/{id}/analyze

Analyze a stored transaction for suspicious activity using Claude.

**Request:**

```bash
curl -X POST http://localhost:8000/transactions/txn_8f8ba976/analyze
```

**Response (200):**

```json
{
  "transaction_id": "txn_a1b2c3d4",
  "risk_score": 0.82,
  "risk_level": "high",
  "reason": "Large transaction amount and merchant associated with crypto exchange activity."
}
```

### Error responses

| Status | Meaning |
|--------|---------|
| `404` | Transaction ID not found |
| `422` | Invalid request body (Pydantic validation) |

## Database migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Autogenerate a new migration after model changes
alembic revision --autogenerate -m "describe your change"

# View migration history
alembic history

# Downgrade one step
alembic downgrade -1
```

## Development

```bash
# Run linter
ruff check .

# Run formatter
ruff format .

# Run all pre-commit hooks
pre-commit run --all-files

# Run tests
pytest
```

## Project structure

```
.
├── main.py                      # Thin entrypoint (imports app)
├── pyproject.toml               # Dependencies, scripts, and tool config
├── app/
│   ├── __init__.py              # Application factory (create_app)
│   ├── cli.py                   # Typer CLI (fraud-cli command)
│   ├── database.py              # Engine, session, SQLite WAL config
│   ├── models.py                # SQLModel table definitions
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── services.py              # Pydantic AI agent + risk analysis
│   ├── templates.py             # HTML rendering helpers for HTMX
│   └── routers/
│       ├── __init__.py
│       ├── transactions.py      # REST API routes
│       └── ui.py                # HTMX UI fragment routes
├── tests/
│   ├── conftest.py              # Test DB fixtures + FastAPI test client
│   ├── test_endpoints.py        # API + UI endpoint tests
│   └── test_cli.py              # CLI command tests
├── alembic.ini                  # Alembic configuration
├── alembic/
│   ├── env.py                   # Migration environment
│   ├── script.py.mako           # Migration template
│   └── versions/                # Auto-generated migration scripts
├── .github/
│   └── workflows/
│       └── ci.yml               # GitHub Actions CI (lint + test)
├── images/
│   └── ui-dashboard.png         # HTMX dashboard screenshot
├── .env.example                 # Environment variable template
├── .env                         # Your actual API key (gitignored)
├── .pre-commit-config.yaml      # Pre-commit hook definitions
├── .gitignore
├── transactions.db              # SQLite database (auto-created, gitignored)
├── INSTRUCTIONS.md              # Original exercise prompt
└── README.md                    # This file
```

## Improvements

- Add real DB postgres, with docker and CI testing.
- Add more strict typing checks.
- Add more strict checks on documentation.
- Create additional documentation for developers.
- Create additional documentation for end users.
