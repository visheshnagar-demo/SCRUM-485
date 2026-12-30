from decimal import Decimal
import pytest
from fastapi.testclient import TestClient


def test_list_supported_currencies_and_base_currency(client: TestClient):
    response = client.get("/api/v1/currencies")
    assert response.status_code == 200
    currencies = response.json()
    assert len(currencies) >= 5
    codes = [c["code"] for c in currencies]
    for required_code in ["USD", "EUR", "GBP", "JPY", "CAD"]:
        assert required_code in codes

    base_currencies = [c for c in currencies if c.get("is_base") is True]
    assert len(base_currencies) == 1
    assert base_currencies[0]["is_active"] is True


def test_add_valid_iso_currency(client: TestClient):
    payload = {"code": "AUD", "symbol": "A$", "is_base": False, "is_active": True}
    response = client.post("/api/v1/currencies", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "AUD"
    assert data["symbol"] == "A$"
    assert data["is_base"] is False
    assert data["is_active"] is True


def test_invalid_iso_currency_code_returns_422(client: TestClient):
    res = client.post("/api/v1/currencies", json={"code": "USDD", "symbol": "$"})
    assert res.status_code == 422
    assert "Invalid ISO 4217 currency code" in res.text

    res_num = client.post("/api/v1/currencies", json={"code": "123", "symbol": "$"})
    assert res_num.status_code == 422
    assert "Invalid ISO 4217 currency code" in res_num.text


def test_deactivating_primary_base_currency_is_blocked(client: TestClient):
    response = client.put("/api/v1/currencies/USD", json={"is_active": False})
    assert response.status_code in (400, 422)


def test_configure_explicit_product_price_and_status(client: TestClient):
    payload = {"currency_code": "EUR", "price": 139.99, "is_active": True}
    response = client.post("/api/v1/products/prod-8832/prices", json=payload)
    assert response.status_code in (200, 201)
    data = response.json()
    assert data["currency_code"] == "EUR"
    assert Decimal(str(data["price"])) == Decimal("139.99")
    assert data["is_active"] is True

    # Retrieve per-product prices list
    prices_res = client.get("/api/v1/products/prod-8832/prices")
    assert prices_res.status_code == 200
    prices = prices_res.json()
    eur_price = next((p for p in prices if p["currency_code"] == "EUR"), None)
    assert eur_price is not None
    assert Decimal(str(eur_price["price"])) == Decimal("139.99")


def test_negative_price_rejected_with_422(client: TestClient):
    payload = {"currency_code": "EUR", "price": -10.00, "is_active": True}
    response = client.post("/api/v1/products/prod-8832/prices", json=payload)
    assert response.status_code == 422
    assert "Price must be a positive decimal value greater than or equal to 0.00" in response.text


def test_exact_decimal_price_storage(client: TestClient):
    payload = {"currency_code": "GBP", "price": 119.9950, "is_active": True}
    response = client.post("/api/v1/products/prod-8832/prices", json=payload)
    assert response.status_code in (200, 201)
    data = response.json()
    assert Decimal(str(data["price"])) == Decimal("119.9950")


def test_idempotent_concurrent_price_updates(client: TestClient):
    payload1 = {"currency_code": "EUR", "price": 135.50, "is_active": True}
    res1 = client.post("/api/v1/products/prod-8832/prices", json=payload1)
    assert res1.status_code in (200, 201)

    prices_res = client.get("/api/v1/products/prod-8832/prices")
    assert prices_res.status_code == 200
    eur_prices = [p for p in prices_res.json() if p["currency_code"] == "EUR"]
    assert len(eur_prices) == 1
    assert Decimal(str(eur_prices[0]["price"])) == Decimal("135.50")