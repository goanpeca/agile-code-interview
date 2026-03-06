"""HTMX UI routes for the dashboard."""

from fastapi import APIRouter, Depends, Form
from fastapi.responses import HTMLResponse
from sqlmodel import Session, select

from app.database import get_session
from app.models import Transaction
from app.services import analyze_transaction
from app.templates import PAGE_HTML, render_analysis, render_txn_table

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def welcome_page() -> str:
    """Serve the HTMX-powered welcome / dashboard page."""
    return PAGE_HTML


@router.get("/ui/transactions", response_class=HTMLResponse)
def ui_list_transactions(
    session: Session = Depends(get_session),
) -> str:
    """Return transaction table rows as an HTML fragment."""
    txns = list(session.exec(select(Transaction)).all())
    return render_txn_table(txns)


@router.post("/ui/transactions", response_class=HTMLResponse)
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
    return render_txn_table(txns)


@router.post(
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
    return render_analysis(result)
