"""Tests for the Typer CLI."""

from unittest.mock import patch

from pydantic_ai.models.test import TestModel
from typer.testing import CliRunner

from app.cli import cli
from app.services import risk_agent

runner = CliRunner()


class TestCLIList:
    """Tests for the 'list' CLI command."""

    def test_list_empty(self, test_engine):
        """Should show a message when no transactions exist."""
        with patch("app.cli.engine", test_engine):
            result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        assert "No transactions found" in result.output

    def test_list_with_data(self, client, test_engine):
        """Should display stored transactions in a table."""
        client.post(
            "/transactions",
            json={
                "user_id": "cli_user",
                "amount": 100.0,
                "merchant": "Shop",
                "country": "US",
            },
        )

        with patch("app.cli.engine", test_engine):
            result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        assert "cli_user" in result.output
        assert "Shop" in result.output


class TestCLIAnalyze:
    """Tests for the 'analyze' CLI command."""

    def test_analyze_not_found(self, test_engine):
        """Should exit with code 1 for a missing transaction."""
        with patch("app.cli.engine", test_engine):
            result = runner.invoke(cli, ["analyze", "txn_missing"])

        assert result.exit_code == 1
        assert "not found" in result.output

    def test_analyze_success(self, client, test_engine):
        """Should display risk analysis for a valid transaction."""
        create_resp = client.post(
            "/transactions",
            json={
                "user_id": "cli_analyze",
                "amount": 5000.0,
                "merchant": "CryptoEx",
                "country": "US",
            },
        )
        txn_id = create_resp.json()["id"]

        with (
            risk_agent.override(model=TestModel()),
            patch("app.cli.engine", test_engine),
        ):
            result = runner.invoke(cli, ["analyze", txn_id])

        assert result.exit_code == 0
        assert txn_id in result.output
        assert "Risk Score" in result.output
        assert "Risk Level" in result.output
        assert "Reason" in result.output
