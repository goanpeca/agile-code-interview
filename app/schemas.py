"""Pydantic schemas for API request/response validation and LLM I/O."""

from enum import Enum

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# API request schemas
# ---------------------------------------------------------------------------


class TransactionCreate(BaseModel):
    """Request body for creating a new transaction."""

    user_id: str
    amount: float
    currency: str = "USD"
    merchant: str
    country: str


# ---------------------------------------------------------------------------
# Risk analysis schemas
# ---------------------------------------------------------------------------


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
    """API response body for the risk analysis endpoint."""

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
