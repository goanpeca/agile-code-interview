"""Tests for the transaction API endpoints."""

import json
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# POST /transactions
# ---------------------------------------------------------------------------


class TestCreateTransaction:
    """Tests for the POST /transactions endpoint."""

    def test_create_transaction_success(self, client):
        """Should create a transaction and return it with a generated ID."""
        payload = {
            "user_id": "user_42",
            "amount": 150.0,
            "currency": "USD",
            "merchant": "Amazon",
            "country": "US",
        }
        response = client.post("/transactions", json=payload)

        assert response.status_code == 201
        data = response.json()
        assert data["user_id"] == "user_42"
        assert data["amount"] == 150.0
        assert data["currency"] == "USD"
        assert data["merchant"] == "Amazon"
        assert data["country"] == "US"
        assert data["id"].startswith("txn_")

    def test_create_transaction_default_currency(self, client):
        """Should default currency to USD when not provided."""
        payload = {
            "user_id": "user_1",
            "amount": 50.0,
            "merchant": "Walmart",
            "country": "US",
        }
        response = client.post("/transactions", json=payload)

        assert response.status_code == 201
        assert response.json()["currency"] == "USD"

    def test_create_transaction_custom_currency(self, client):
        """Should accept a custom currency."""
        payload = {
            "user_id": "user_1",
            "amount": 200.0,
            "currency": "EUR",
            "merchant": "Zara",
            "country": "ES",
        }
        response = client.post("/transactions", json=payload)

        assert response.status_code == 201
        assert response.json()["currency"] == "EUR"

    def test_create_transaction_missing_required_field(self, client):
        """Should return 422 when a required field is missing."""
        payload = {
            "user_id": "user_1",
            "amount": 100.0,
            # missing merchant and country
        }
        response = client.post("/transactions", json=payload)

        assert response.status_code == 422

    def test_create_transaction_invalid_body(self, client):
        """Should return 422 for a completely invalid body."""
        response = client.post("/transactions", json={"bad": "data"})

        assert response.status_code == 422

    def test_create_multiple_transactions(self, client):
        """Should generate unique IDs for each transaction."""
        payload = {
            "user_id": "user_99",
            "amount": 10.0,
            "merchant": "Store",
            "country": "US",
        }
        resp1 = client.post("/transactions", json=payload)
        resp2 = client.post("/transactions", json=payload)

        assert resp1.status_code == 201
        assert resp2.status_code == 201
        assert resp1.json()["id"] != resp2.json()["id"]


# ---------------------------------------------------------------------------
# GET /transactions
# ---------------------------------------------------------------------------


class TestListTransactions:
    """Tests for the GET /transactions endpoint."""

    def test_list_empty(self, client):
        """Should return an empty list when no transactions exist."""
        response = client.get("/transactions")

        assert response.status_code == 200
        assert response.json() == []

    def test_list_multiple(self, client):
        """Should return all created transactions."""
        for i in range(3):
            client.post(
                "/transactions",
                json={
                    "user_id": f"user_{i}",
                    "amount": 100.0 * (i + 1),
                    "merchant": "Store",
                    "country": "US",
                },
            )

        response = client.get("/transactions")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        user_ids = {t["user_id"] for t in data}
        assert user_ids == {"user_0", "user_1", "user_2"}


# ---------------------------------------------------------------------------
# GET /transactions/{id}
# ---------------------------------------------------------------------------


class TestGetTransaction:
    """Tests for the GET /transactions/{id} endpoint."""

    def test_get_transaction_success(self, client):
        """Should return a previously created transaction."""
        create_resp = client.post(
            "/transactions",
            json={
                "user_id": "user_1",
                "amount": 250.0,
                "merchant": "Target",
                "country": "US",
            },
        )
        txn_id = create_resp.json()["id"]

        response = client.get(f"/transactions/{txn_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == txn_id
        assert data["user_id"] == "user_1"
        assert data["amount"] == 250.0
        assert data["merchant"] == "Target"

    def test_get_transaction_not_found(self, client):
        """Should return 404 for a non-existent transaction."""
        response = client.get("/transactions/txn_doesnotexist")

        assert response.status_code == 404
        assert response.json()["detail"] == "Transaction not found"


# ---------------------------------------------------------------------------
# POST /transactions/{id}/analyze
# ---------------------------------------------------------------------------


def _mock_claude_response(
    risk_score: float = 0.75,
    risk_level: str = "high",
    reason: str = "Test risk reason.",
):
    """Build a mock Anthropic API response."""
    mock_message = MagicMock()
    mock_message.content = [
        MagicMock(
            text=json.dumps(
                {
                    "risk_score": risk_score,
                    "risk_level": risk_level,
                    "reason": reason,
                }
            )
        )
    ]
    return mock_message


class TestAnalyzeTransaction:
    """Tests for the POST /transactions/{id}/analyze endpoint."""

    def test_analyze_transaction_not_found(self, client):
        """Should return 404 for a non-existent transaction."""
        response = client.post(
            "/transactions/txn_nonexistent/analyze",
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Transaction not found"

    @patch("main.anthropic.Anthropic")
    def test_analyze_transaction_success(self, mock_anthropic_cls, client):
        """Should return a risk analysis from the mocked Claude API."""
        mock_client = MagicMock()
        mock_client.messages.create.return_value = _mock_claude_response(
            risk_score=0.82,
            risk_level="high",
            reason="Large crypto transaction.",
        )
        mock_anthropic_cls.return_value = mock_client

        # First create a transaction
        create_resp = client.post(
            "/transactions",
            json={
                "user_id": "user_123",
                "amount": 9500.0,
                "currency": "USD",
                "merchant": "CryptoExchange",
                "country": "US",
            },
        )
        txn_id = create_resp.json()["id"]

        # Now analyze it
        response = client.post(f"/transactions/{txn_id}/analyze")

        assert response.status_code == 200
        data = response.json()
        assert data["transaction_id"] == txn_id
        assert data["risk_score"] == 0.82
        assert data["risk_level"] == "high"
        assert data["reason"] == "Large crypto transaction."

        # Verify Claude was called
        mock_client.messages.create.assert_called_once()

    @patch("main.anthropic.Anthropic")
    def test_analyze_low_risk_transaction(self, mock_anthropic_cls, client):
        """Should handle a low-risk analysis result."""
        mock_client = MagicMock()
        mock_client.messages.create.return_value = _mock_claude_response(
            risk_score=0.1,
            risk_level="low",
            reason="Normal grocery purchase.",
        )
        mock_anthropic_cls.return_value = mock_client

        create_resp = client.post(
            "/transactions",
            json={
                "user_id": "user_456",
                "amount": 45.0,
                "currency": "USD",
                "merchant": "Whole Foods",
                "country": "US",
            },
        )
        txn_id = create_resp.json()["id"]

        response = client.post(f"/transactions/{txn_id}/analyze")

        assert response.status_code == 200
        data = response.json()
        assert data["risk_score"] == 0.1
        assert data["risk_level"] == "low"

    @patch("main.anthropic.Anthropic")
    def test_analyze_medium_risk_transaction(self, mock_anthropic_cls, client):
        """Should handle a medium-risk analysis result."""
        mock_client = MagicMock()
        mock_client.messages.create.return_value = _mock_claude_response(
            risk_score=0.55,
            risk_level="medium",
            reason="Moderately large foreign transaction.",
        )
        mock_anthropic_cls.return_value = mock_client

        create_resp = client.post(
            "/transactions",
            json={
                "user_id": "user_789",
                "amount": 3000.0,
                "currency": "GBP",
                "merchant": "TransferWise",
                "country": "GB",
            },
        )
        txn_id = create_resp.json()["id"]

        response = client.post(f"/transactions/{txn_id}/analyze")

        assert response.status_code == 200
        data = response.json()
        assert data["risk_level"] == "medium"
        assert data["risk_score"] == 0.55
