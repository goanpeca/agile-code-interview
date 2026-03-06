"""Risk analysis service powered by Pydantic AI and Claude."""

from pydantic_ai import Agent

from app.models import Transaction
from app.schemas import RiskAnalysis, RiskResult, TransactionInput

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
