"""Fraud Detection API — Financial transaction risk analysis powered by Claude.

Single-file FastAPI application that stores transactions in a SQLite database
(via SQLModel/SQLAlchemy) and uses the Anthropic API (Claude) to evaluate
fraud risk. Migrations are managed with Alembic.

Run with: uvicorn main:app --reload
"""

import os
from enum import Enum
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from sqlalchemy import event
from sqlmodel import Field as SQLField
from sqlmodel import Session, SQLModel, create_engine, select

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///transactions.db")

engine = create_engine(DATABASE_URL, echo=False)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _connection_record):  # type: ignore[no-untyped-def]
    """Enable WAL mode for better concurrent read performance."""
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Transaction(SQLModel, table=True):
    """SQLModel table and response schema for transactions."""

    __tablename__ = "transactions"  # type: ignore[assignment]

    id: str = SQLField(
        default_factory=lambda: f"txn_{uuid4().hex[:8]}",
        primary_key=True,
    )
    user_id: str
    amount: float
    currency: str = "USD"
    merchant: str
    country: str


# Schemas
class TransactionCreate(BaseModel):
    """Request body for creating a new transaction."""

    user_id: str
    amount: float
    currency: str = "USD"
    merchant: str
    country: str


class RiskLevel(str, Enum):
    """Risk classification levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RiskResult(BaseModel):
    """Structured output from the LLM risk analysis."""

    risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: RiskLevel
    reason: str


class RiskAnalysis(BaseModel):
    """Response body for the risk analysis endpoint."""

    transaction_id: str
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: RiskLevel
    reason: str


class TransactionInput(BaseModel):
    """Structured input sent to the LLM for risk analysis."""

    transaction_id: str
    user_id: str
    amount: float
    currency: str
    merchant: str
    country: str


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------


def get_session():
    """Yield a SQLModel session for dependency injection."""
    with Session(engine) as session:
        yield session


# ---------------------------------------------------------------------------
# Analysis service (Pydantic AI)
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """<SYSTEMPROMPT>
You are a financial fraud analyst. Analyze the provided
transaction and assess its risk of being fraudulent or suspicious.
</SYSTEMPROMPT>
<RULES>
</RULES>
"""

risk_agent = Agent(
    "anthropic:claude-sonnet-4-20250514",
    output_type=RiskResult,
    system_prompt=SYSTEM_PROMPT,
)


def analyze_transaction(transaction: Transaction) -> RiskAnalysis:
    """Analyze a transaction for suspicious activity using Claude.

    Uses a Pydantic AI Agent with structured output to evaluate fraud
    risk. The agent returns a validated RiskResult which is combined
    with the transaction ID to produce the final RiskAnalysis.
    """
    txn_input = TransactionInput(
        transaction_id=transaction.id,
        user_id=transaction.user_id,
        amount=transaction.amount,
        currency=transaction.currency,
        merchant=transaction.merchant,
        country=transaction.country,
    )

    result = risk_agent.run_sync(
        f"""\
Transaction details:
- Transaction ID: {txn_input.transaction_id}
- User ID: {txn_input.user_id}
- Amount: {txn_input.amount} {txn_input.currency}
- Merchant: {txn_input.merchant}
- Country: {txn_input.country}"""
    )

    return RiskAnalysis(
        transaction_id=transaction.id,
        risk_score=result.output.risk_score,
        risk_level=result.output.risk_level,
        reason=result.output.reason,
    )


# ---------------------------------------------------------------------------
# App & routes
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Fraud Detection API",
    description="Financial transaction risk analysis powered by Claude",
    version="0.1.0",
)


@app.post(
    "/transactions",
    response_model=Transaction,
    status_code=201,
)
def create_transaction(
    payload: TransactionCreate,
    session: Session = Depends(get_session),
) -> Transaction:
    """Create and store a new financial transaction.

    Accepts transaction details (user, amount, merchant, country),
    persists them to a SQLite database via SQLModel, and returns
    the record with a generated unique ID.
    """
    txn = Transaction(**payload.model_dump())
    session.add(txn)
    session.commit()
    session.refresh(txn)
    return txn


@app.get(
    "/transactions",
    response_model=list[Transaction],
)
def list_transactions(
    session: Session = Depends(get_session),
) -> list[Transaction]:
    """List all stored transactions."""
    return list(session.exec(select(Transaction)).all())


@app.get(
    "/transactions/{transaction_id}",
    response_model=Transaction,
)
def get_transaction(
    transaction_id: str,
    session: Session = Depends(get_session),
) -> Transaction:
    """Retrieve a stored transaction by ID.

    Returns the full transaction record or 404 if not found.
    """
    txn = session.get(Transaction, transaction_id)
    if txn is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found",
        )
    return txn


@app.post(
    "/transactions/{transaction_id}/analyze",
    response_model=RiskAnalysis,
)
def analyze(
    transaction_id: str,
    session: Session = Depends(get_session),
) -> RiskAnalysis:
    """Analyze a stored transaction for suspicious activity.

    Uses Claude to evaluate fraud risk based on the transaction's
    amount, merchant, country, and other attributes. Returns a risk
    score, risk level, and a human-readable explanation.
    """
    txn = session.get(Transaction, transaction_id)
    if txn is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found",
        )
    return analyze_transaction(txn)


# ---------------------------------------------------------------------------
# HTMX UI
# ---------------------------------------------------------------------------

_RISK_COLORS = {
    "low": "#22c55e",
    "medium": "#f59e0b",
    "high": "#ef4444",
}


def _render_txn_row(txn: Transaction) -> str:
    """Render a single transaction as an HTML table row."""
    return f"""\
<tr id="row-{txn.id}">
  <td><code>{txn.id}</code></td>
  <td>{txn.user_id}</td>
  <td class="num">{txn.amount:,.2f}</td>
  <td>{txn.currency}</td>
  <td>{txn.merchant}</td>
  <td>{txn.country}</td>
  <td class="action-cell">
    <button
      hx-post="/ui/transactions/{txn.id}/analyze"
      hx-target="#result-{txn.id}"
      hx-swap="innerHTML"
      hx-indicator="#spinner-{txn.id}"
    >SCAN</button>
    <span id="spinner-{txn.id}" class="htmx-indicator spinner"></span>
  </td>
</tr>
<tr id="analysis-row-{txn.id}" class="analysis-row">
  <td colspan="7">
    <div id="result-{txn.id}" class="result-slot"></div>
  </td>
</tr>"""


def _render_txn_table(transactions: list[Transaction]) -> str:
    """Render the full transaction table body."""
    if not transactions:
        return (
            '<tr><td colspan="7" class="empty">'
            "No transactions yet. Add one above.</td></tr>"
        )
    return "\n".join(_render_txn_row(t) for t in transactions)


def _render_analysis(analysis: RiskAnalysis) -> str:
    """Render analysis result as an HTML fragment."""
    color = _RISK_COLORS.get(analysis.risk_level.value, "#94a3b8")
    pct = int(analysis.risk_score * 100)
    return f"""\
<div class="analysis-card" style="border-left-color:{color}">
  <div class="analysis-header">
    <span class="risk-badge" style="background:{color}">\
{analysis.risk_level.value.upper()}</span>
    <span class="risk-pct" style="color:{color}">{pct}%</span>
  </div>
  <div class="risk-bar-track">
    <div class="risk-bar-fill" style="\
background:{color};width:{pct}%"></div>
  </div>
  <p class="risk-reason">{analysis.reason}</p>
</div>"""


PAGE_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fraud Detection Terminal</title>
<script src="https://unpkg.com/htmx.org@2.0.4"></script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?\
family=JetBrains+Mono:wght@400;600;700&\
family=DM+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#0a0e17;--surface:#111827;--border:#1e293b;
  --text:#e2e8f0;--muted:#64748b;--accent:#38bdf8;
  --green:#22c55e;--amber:#f59e0b;--red:#ef4444;
  --mono:"JetBrains Mono",monospace;
  --sans:"DM Sans",sans-serif;
}
html{font-size:14px}
body{
  background:var(--bg);color:var(--text);
  font-family:var(--sans);min-height:100vh;
  background-image:
    repeating-linear-gradient(
      0deg,transparent,transparent 1px,
      rgba(56,189,248,.015) 1px,rgba(56,189,248,.015) 2px
    );
}

/* --- Header --- */
header{
  border-bottom:1px solid var(--border);
  padding:2rem 2.5rem 1.5rem;
  display:flex;align-items:baseline;gap:1.5rem;
  flex-wrap:wrap;
}
header h1{
  font-family:var(--mono);font-weight:700;
  font-size:1.4rem;letter-spacing:-.02em;
  color:var(--accent);
}
header h1 span{color:var(--muted);font-weight:400}
header p{color:var(--muted);font-size:.85rem;max-width:44ch}

/* --- Layout --- */
.container{max-width:1100px;margin:0 auto;padding:1.5rem 2.5rem 3rem}

/* --- Form --- */
.form-section{margin-bottom:2rem}
.form-section h2{
  font-family:var(--mono);font-size:.75rem;
  text-transform:uppercase;letter-spacing:.12em;
  color:var(--muted);margin-bottom:.75rem;
}
.tx-form{
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(140px,1fr));
  gap:.5rem;align-items:end;
}
.tx-form label{
  font-family:var(--mono);font-size:.65rem;
  text-transform:uppercase;letter-spacing:.08em;
  color:var(--muted);display:flex;flex-direction:column;
  gap:.2rem;
}
.tx-form input,.tx-form select{
  background:var(--surface);border:1px solid var(--border);
  color:var(--text);padding:.45rem .6rem;border-radius:4px;
  font-family:var(--mono);font-size:.85rem;
  transition:border-color .15s;
}
.tx-form input:focus,.tx-form select:focus{
  outline:none;border-color:var(--accent);
}
.tx-form button[type=submit]{
  background:var(--accent);color:var(--bg);border:none;
  font-family:var(--mono);font-weight:600;font-size:.8rem;
  padding:.5rem 1.2rem;border-radius:4px;cursor:pointer;
  letter-spacing:.04em;text-transform:uppercase;
  transition:opacity .15s;align-self:end;
}
.tx-form button[type=submit]:hover{opacity:.85}

/* --- Table --- */
.table-section h2{
  font-family:var(--mono);font-size:.75rem;
  text-transform:uppercase;letter-spacing:.12em;
  color:var(--muted);margin-bottom:.75rem;
}
table{width:100%;border-collapse:collapse}
thead th{
  font-family:var(--mono);font-size:.65rem;
  text-transform:uppercase;letter-spacing:.1em;
  color:var(--muted);text-align:left;padding:.5rem .6rem;
  border-bottom:2px solid var(--border);
}
tbody td{
  padding:.55rem .6rem;border-bottom:1px solid var(--border);
  font-size:.85rem;vertical-align:middle;
}
tbody td code{
  color:var(--accent);font-family:var(--mono);font-size:.8rem;
}
td.num{font-family:var(--mono);text-align:right}
td.action-cell{text-align:center;white-space:nowrap}
tr.analysis-row td{padding:0;border-bottom:1px solid var(--border)}
.empty{color:var(--muted);text-align:center;padding:2rem!important;
  font-style:italic}

/* --- Scan button --- */
td button{
  background:transparent;border:1px solid var(--accent);
  color:var(--accent);font-family:var(--mono);font-size:.7rem;
  padding:.3rem .7rem;border-radius:3px;cursor:pointer;
  letter-spacing:.06em;transition:all .15s;
}
td button:hover{background:var(--accent);color:var(--bg)}

/* --- Spinner --- */
.spinner{display:none}
.htmx-indicator.spinner{
  display:inline-block;width:14px;height:14px;
  border:2px solid var(--border);border-top-color:var(--accent);
  border-radius:50%;animation:spin .6s linear infinite;
  margin-left:.4rem;vertical-align:middle;
}
@keyframes spin{to{transform:rotate(360deg)}}

/* --- Analysis card --- */
.result-slot:empty{display:none}
.result-slot:not(:empty){padding:.6rem 0}
.analysis-card{
  background:var(--surface);border-left:3px solid;
  border-radius:0 4px 4px 0;padding:.7rem 1rem;
  animation:slideIn .25s ease-out;
}
@keyframes slideIn{
  from{opacity:0;transform:translateY(-6px)}
  to{opacity:1;transform:translateY(0)}
}
.analysis-header{
  display:flex;align-items:center;gap:.6rem;margin-bottom:.4rem;
}
.risk-badge{
  font-family:var(--mono);font-size:.65rem;font-weight:700;
  padding:.15rem .5rem;border-radius:3px;color:var(--bg);
  letter-spacing:.06em;
}
.risk-pct{
  font-family:var(--mono);font-size:1.2rem;font-weight:700;
}
.risk-bar-track{
  height:4px;background:var(--border);border-radius:2px;
  margin-bottom:.4rem;overflow:hidden;
}
.risk-bar-fill{
  height:100%;border-radius:2px;
  transition:width .4s ease-out;
}
.risk-reason{color:var(--muted);font-size:.8rem;line-height:1.5}

/* --- Footer --- */
footer{
  text-align:center;padding:1.5rem;
  color:var(--muted);font-size:.7rem;
  font-family:var(--mono);
  border-top:1px solid var(--border);
}
footer a{color:var(--accent);text-decoration:none}
</style>
</head>
<body>

<header>
  <h1>FRAUD DETECTION <span>// terminal</span></h1>
  <p>Financial transaction risk analysis powered by Claude.
     Submit transactions and scan them for suspicious activity.</p>
</header>

<div class="container">

  <section class="form-section">
    <h2>New Transaction</h2>
    <form class="tx-form"
          hx-post="/ui/transactions"
          hx-target="#txn-body"
          hx-swap="innerHTML"
          hx-on::after-request="if(event.detail.successful) this.reset()">
      <label>User ID
        <input name="user_id" required placeholder="user_123">
      </label>
      <label>Amount
        <input name="amount" type="number" step="0.01"
               min="0" required placeholder="9500.00">
      </label>
      <label>Currency
        <select name="currency">
          <option value="USD" selected>USD</option>
          <option value="EUR">EUR</option>
          <option value="GBP">GBP</option>
          <option value="JPY">JPY</option>
          <option value="BRL">BRL</option>
        </select>
      </label>
      <label>Merchant
        <input name="merchant" required placeholder="CryptoExchange">
      </label>
      <label>Country
        <input name="country" required placeholder="US"
               maxlength="3">
      </label>
      <button type="submit">+ Add</button>
    </form>
  </section>

  <section class="table-section">
    <h2>Transactions</h2>
    <table>
      <thead>
        <tr>
          <th>ID</th><th>User</th><th>Amount</th>
          <th>Cur</th><th>Merchant</th><th>Country</th>
          <th>Risk</th>
        </tr>
      </thead>
      <tbody id="txn-body"
             hx-get="/ui/transactions"
             hx-trigger="load"
             hx-swap="innerHTML">
      </tbody>
    </table>
  </section>

</div>

<footer>
  FRAUD DETECTION API v0.1.0 &mdash;
  <a href="/docs">OpenAPI docs</a> &mdash;
  Built with FastAPI + HTMX + Claude
</footer>

</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def welcome_page() -> str:
    """Serve the HTMX-powered welcome / dashboard page."""
    return PAGE_HTML


@app.get("/ui/transactions", response_class=HTMLResponse)
def ui_list_transactions(
    session: Session = Depends(get_session),
) -> str:
    """Return transaction table rows as an HTML fragment."""
    txns = list(session.exec(select(Transaction)).all())
    return _render_txn_table(txns)


@app.post("/ui/transactions", response_class=HTMLResponse)
def ui_create_transaction(
    session: Session = Depends(get_session),
    user_id: str = Form(""),
    amount: float = Form(0.0),
    currency: str = Form("USD"),
    merchant: str = Form(""),
    country: str = Form(""),
) -> str:
    """Create a transaction from a form POST and return updated rows."""
    txn = Transaction(
        user_id=user_id,
        amount=amount,
        currency=currency,
        merchant=merchant,
        country=country,
    )
    session.add(txn)
    session.commit()
    session.refresh(txn)
    txns = list(session.exec(select(Transaction)).all())
    return _render_txn_table(txns)


@app.post(
    "/ui/transactions/{transaction_id}/analyze",
    response_class=HTMLResponse,
)
def ui_analyze_transaction(
    transaction_id: str,
    session: Session = Depends(get_session),
) -> str:
    """Analyze a transaction and return the result as an HTML fragment."""
    txn = session.get(Transaction, transaction_id)
    if txn is None:
        return '<p class="risk-reason">Transaction not found.</p>'
    result = analyze_transaction(txn)
    return _render_analysis(result)
