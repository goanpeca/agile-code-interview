"""API routes for transaction CRUD and risk analysis."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.models import Transaction
from app.schemas import RiskAnalysis, TransactionCreate
from app.services import analyze_transaction

router = APIRouter()


@router.post(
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


@router.get(
    "/transactions",
    response_model=list[Transaction],
)
def list_transactions(
    session: Session = Depends(get_session),
) -> list[Transaction]:
    """List all stored transactions."""
    return list(session.exec(select(Transaction)).all())


@router.get(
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


@router.post(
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
