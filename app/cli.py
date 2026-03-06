"""Typer CLI for transaction risk analysis."""

import typer
from sqlmodel import Session, select

from app.database import engine
from app.models import Transaction
from app.services import analyze_transaction

cli = typer.Typer(help="Fraud Detection CLI — analyze transactions from the terminal.")


@cli.command()
def analyze(transaction_id: str) -> None:
    """Analyze a stored transaction for fraud risk."""
    with Session(engine) as session:
        txn = session.get(Transaction, transaction_id)

    if txn is None:
        typer.echo(f"Transaction '{transaction_id}' not found.")
        raise typer.Exit(code=1)

    typer.echo(f"Analyzing transaction {txn.id}...")
    result = analyze_transaction(txn)

    typer.echo(f"\nTransaction: {result.transaction_id}")
    typer.echo(f"Risk Score:  {result.risk_score:.2f}")
    typer.echo(f"Risk Level:  {result.risk_level.value}")
    typer.echo(f"Reason:      {result.reason}")


@cli.command(name="list")
def list_transactions() -> None:
    """List all stored transactions."""
    with Session(engine) as session:
        transactions = list(session.exec(select(Transaction)).all())

    if not transactions:
        typer.echo("No transactions found.")
        raise typer.Exit()

    typer.echo(f"{'ID':<20} {'User':<15} {'Amount':>10} {'Merchant':<20} {'Country'}")
    typer.echo("-" * 80)
    for txn in transactions:
        line = (
            f"{txn.id:<20} {txn.user_id:<15} "
            f"{txn.amount:>10.2f} {txn.merchant:<20} {txn.country}"
        )
        typer.echo(line)


if __name__ == "__main__":
    cli()
