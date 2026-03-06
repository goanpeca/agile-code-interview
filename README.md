# Fraud Detection API

A small Python API that processes financial transactions and flags potentially suspicious activity using Claude (Anthropic LLM).

## Stack

| Layer | Choice | Why |
|-------|--------|-----|
| **Web framework** | [FastAPI](https://fastapi.tiangolo.com/) | Async-ready, automatic OpenAPI docs, Pydantic-native validation |
| **ORM / models** | [SQLModel](https://sqlmodel.tiangolo.com/) | Combines SQLAlchemy + Pydantic — one class is both the DB table and the API schema |
| **Migrations** | [Alembic](https://alembic.sqlalchemy.org/) | Industry-standard SQLAlchemy migration tool; autogenerate from model changes |
| **Database** | SQLite | Zero-config, single-file DB — perfect for a portable prototype |
| **LLM** | [Anthropic SDK](https://docs.anthropic.com/en/api) (Claude) | Direct SDK gives full control over the prompt with no framework overhead |
| **Env config** | python-dotenv | Loads `.env` into `os.environ` at startup |
| **Linting/formatting** | Ruff | Single tool replaces flake8 + isort + black — fast, minimal config |
| **Pre-commit** | pre-commit framework | Enforces code quality on every commit |

## Architecture decisions

1. **Single-file layout** (`main.py`) — Maximizes portability. The entire API can be shared, reviewed, or deployed as one file.

2. **SQLModel instead of raw sqlite3** — The `Transaction` class serves as both the SQLAlchemy table model and the Pydantic response schema. This eliminates duplication between DB and API layers. FastAPI's `Depends()` injects a session per request for clean transaction management.

3. **Alembic for migrations** — Even for a prototype, having versioned schema changes is good practice. The autogenerate feature detects model changes and creates migration scripts automatically. `render_as_batch=True` is enabled for SQLite compatibility (SQLite doesn't support `ALTER TABLE` for all operations).

4. **Claude instead of OpenAI** — The Anthropic SDK is used directly (no LangChain). The prompt asks Claude to return raw JSON with `risk_score`, `risk_level`, and `reason`. This keeps the integration simple and transparent.

5. **Structured JSON via prompt engineering** — Rather than adding a JSON parsing library or function-calling, we instruct Claude to respond with only a JSON object. The response is parsed with `json.loads()` and validated through the Pydantic `RiskAnalysis` model.

6. **Pre-commit with Ruff** — Ruff handles both linting and formatting in a single fast pass. Additional hooks catch trailing whitespace, missing newlines, and YAML issues.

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

The API will be available at `http://localhost:8000`. Interactive docs are at `http://localhost:8000/docs`.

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
```

## Project structure

```
.
├── main.py                  # Entire API (models, DB, analysis, routes)
├── pyproject.toml           # Dependencies and tool config
├── alembic.ini              # Alembic configuration
├── alembic/
│   ├── env.py               # Migration environment (imports SQLModel metadata)
│   ├── script.py.mako       # Migration template
│   └── versions/            # Auto-generated migration scripts
├── .env.example             # Environment variable template
├── .env                     # Your actual API key (gitignored)
├── .pre-commit-config.yaml  # Pre-commit hook definitions
├── .gitignore
├── transactions.db          # SQLite database (auto-created, gitignored)
├── INSTRUCTIONS.md          # Original exercise prompt
└── README.md                # This file
```
