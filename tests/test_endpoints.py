"""Tests for the transaction API endpoints."""

from pydantic_ai.models.test import TestModel

from app.schemas import RiskResult
from app.services import risk_agent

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


class TestAnalyzeTransaction:
    """Tests for the POST /transactions/{id}/analyze endpoint."""

    def test_analyze_transaction_not_found(self, client):
        """Should return 404 for a non-existent transaction."""
        response = client.post(
            "/transactions/txn_nonexistent/analyze",
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Transaction not found"

    def test_analyze_transaction_success(self, client):
        """Should return a risk analysis from the test model."""
        with risk_agent.override(model=TestModel()):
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

            response = client.post(f"/transactions/{txn_id}/analyze")

            assert response.status_code == 200
            data = response.json()
            assert data["transaction_id"] == txn_id
            assert "risk_score" in data
            assert data["risk_level"] in ("low", "medium", "high")
            assert "reason" in data

    def test_analyze_returns_valid_risk_result(self, client):
        """Should return a validated RiskResult structure."""
        with risk_agent.override(model=TestModel()):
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
            assert 0.0 <= data["risk_score"] <= 1.0
            risk_result = RiskResult(
                **{k: data[k] for k in ("risk_score", "risk_level", "reason")}
            )
            assert risk_result.risk_score == data["risk_score"]


# ---------------------------------------------------------------------------
# HTMX UI endpoints
# ---------------------------------------------------------------------------


class TestUIWelcomePage:
    """Tests for the GET / welcome page."""

    def test_welcome_page_returns_html(self, client):
        """Should return the full HTML page."""
        response = client.get("/")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "FRAUD DETECTION" in response.text
        assert "htmx.org" in response.text

    def test_welcome_page_contains_form(self, client):
        """Should contain the new-transaction form."""
        response = client.get("/")

        assert 'hx-post="/ui/transactions"' in response.text
        assert 'name="user_id"' in response.text
        assert 'name="amount"' in response.text

    def test_welcome_page_contains_table(self, client):
        """Should contain the transactions table with HTMX loader."""
        response = client.get("/")

        assert 'hx-get="/ui/transactions"' in response.text
        assert 'hx-trigger="load"' in response.text


class TestUITransactions:
    """Tests for the HTMX transaction fragment endpoints."""

    def test_ui_list_empty(self, client):
        """Should return empty-state HTML when no transactions exist."""
        response = client.get("/ui/transactions")

        assert response.status_code == 200
        assert "No transactions yet" in response.text

    def test_ui_list_with_data(self, client):
        """Should return table rows for existing transactions."""
        client.post(
            "/transactions",
            json={
                "user_id": "user_1",
                "amount": 100.0,
                "merchant": "Shop",
                "country": "US",
            },
        )

        response = client.get("/ui/transactions")

        assert response.status_code == 200
        assert "user_1" in response.text
        assert "Shop" in response.text
        assert "SCAN" in response.text

    def test_ui_create_transaction(self, client):
        """Should create a transaction via form and return updated rows."""
        response = client.post(
            "/ui/transactions",
            data={
                "user_id": "ui_user",
                "amount": "250.00",
                "currency": "EUR",
                "merchant": "Zara",
                "country": "ES",
            },
        )

        assert response.status_code == 200
        assert "ui_user" in response.text
        assert "Zara" in response.text
        assert "EUR" in response.text

    def test_ui_analyze_transaction(self, client):
        """Should return analysis HTML fragment."""
        with risk_agent.override(model=TestModel()):
            create_resp = client.post(
                "/transactions",
                json={
                    "user_id": "user_scan",
                    "amount": 5000.0,
                    "merchant": "CryptoEx",
                    "country": "US",
                },
            )
            txn_id = create_resp.json()["id"]

            response = client.post(f"/ui/transactions/{txn_id}/analyze")

            assert response.status_code == 200
            assert "analysis-card" in response.text
            assert "risk-badge" in response.text

    def test_ui_analyze_not_found(self, client):
        """Should return not-found message for missing transaction."""
        response = client.post("/ui/transactions/txn_missing/analyze")

        assert response.status_code == 200
        assert "Transaction not found" in response.text
