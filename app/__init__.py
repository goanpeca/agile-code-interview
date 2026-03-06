"""Fraud Detection API — FastAPI application factory."""

from fastapi import FastAPI

from app.routers import transactions, ui


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application."""
    application = FastAPI(
        title="Fraud Detection API",
        description="Financial transaction risk analysis powered by Claude",
        version="0.1.0",
    )
    application.include_router(transactions.router)
    application.include_router(ui.router)
    return application


app = create_app()
