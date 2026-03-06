"""SQLModel table definitions (database models)."""

from uuid import uuid4

from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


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
