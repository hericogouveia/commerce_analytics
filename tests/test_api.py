from decimal import Decimal

import pytest

from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture(scope="module")
def client():

    with TestClient(app) as test_client:
        yield test_client


def get(client, path, params=None):

    response = client.get(path, params=params)

    assert response.status_code == 200, response.text

    return response.json()


def money(value):
    return Decimal(str(value))


def assert_money(actual, expected, tolerance="0.02"):

    assert abs(
        money(actual) - money(expected)
    ) <= Decimal(tolerance)


def test_health(client):

    data = get(client, "/health")

    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_commercial_indicators(client):

    data = get(client, "/api/comercial/indicadores")

    assert data["orders"] > 0
    assert data["items"] >= data["orders"]
    assert data["net_revenue_usd"] > 0

    assert_money(
        data["average_ticket_usd"],
        money(data["net_revenue_usd"])
        / data["orders"]
    )


def test_commercial_evolution(client):

    summary = get(
        client,
        "/api/comercial/indicadores"
    )

    evolution = get(
        client,
        "/api/comercial/evolucao"
    )

    assert sum(
        row["orders"] for row in evolution
    ) == summary["orders"]

    assert_money(
        sum(
            money(row["revenue_usd"])
            for row in evolution
        ),
        summary["net_revenue_usd"],
        tolerance=str(
            Decimal("0.01") * (len(evolution) + 1)
        )
    )


def test_currency_filter(client):

    total = get(
        client,
        "/api/comercial/indicadores"
    )

    filtered = get(
        client,
        "/api/comercial/indicadores",
        {"currency_code": "USD"}
    )

    assert 0 < filtered["orders"] <= total["orders"]


def test_product_ranking(client):

    products = get(
        client,
        "/api/comercial/produtos",
        {"limit": 10}
    )

    assert 0 < len(products) <= 10

    assert [p["ranking"] for p in products] == list(
        range(1, len(products) + 1)
    )

    revenues = [
        p["revenue_usd"] for p in products
    ]

    assert revenues == sorted(
        revenues,
        reverse=True
    )

    cumulative = [
        p["cumulative_pct"] for p in products
    ]

    assert cumulative == sorted(cumulative)
    assert all(0 <= v <= 100 for v in cumulative)


@pytest.mark.parametrize(
    "path, params, expected_status",
    [
        (
            "/api/comercial/indicadores",
            {
                "date_from": "2016-08-01",
                "date_to": "2016-05-01"
            },
            400
        ),
        (
            "/api/comercial/produtos",
            {"limit": 101},
            422
        ),
        (
            "/api/comercial/produtos",
            {"month_from": "2016-08-15"},
            400
        )
    ]
)
def test_invalid_parameters(
    client,
    path,
    params,
    expected_status
):

    response = client.get(path, params=params)

    assert response.status_code == expected_status


def test_financial_indicators(client):

    data = get(
        client,
        "/api/financeiro/indicadores"
    )

    assert data["movements"] == (
        data["receipts"] + data["refunds"]
    )

    assert_money(
        data["net_received_usd"],
        money(data["received_usd"])
        - money(data["refunded_usd"])
    )

    assert_money(
        data["fx_difference_usd"],
        money(data["net_received_usd"])
        - money(data["net_received_order_usd"])
    )


def test_payment_methods(client):

    summary = get(
        client,
        "/api/financeiro/indicadores"
    )

    methods = get(
        client,
        "/api/financeiro/meios-pagamento"
    )

    assert sum(
        row["movements"] for row in methods
    ) == summary["movements"]


def test_receivables(client):

    data = get(
        client,
        "/api/recebiveis/indicadores"
    )

    assert (
        0 <= data["overdue_installments"]
        <= data["outstanding_installments"]
        <= data["installments"]
    )

    assert (
        0 <= data["overdue_usd"]
        <= data["outstanding_usd"]
    )


def test_aging_reconciliation(client):

    summary = get(
        client,
        "/api/recebiveis/indicadores"
    )

    aging = get(
        client,
        "/api/recebiveis/aging"
    )

    assert sum(
        row["installments"] for row in aging
    ) == summary["installments"]

    assert sum(
        row["overdue_installments"]
        for row in aging
    ) == summary["overdue_installments"]

    assert_money(
        sum(
            money(row["overdue_usd"])
            for row in aging
        ),
        summary["overdue_usd"],
        tolerance=str(
            Decimal("0.01") * (len(aging) + 1)
        )
    )


def test_quality_summary(client):

    data = get(
        client,
        "/api/qualidade/resumo"
    )

    assert data["tests"]["total"] > 0
    assert data["tests"]["passed"] == data["tests"]["total"]

    if data.get("schema_version") == 2:
        assert data["validation_success"] is True
        assert data["build_success"] is None
        assert data["models"]["present"] == data["models"]["total"]
        assert data["total_resources"] == (
            data["models"]["total"] + data["tests"]["total"]
        )
        evidence = data["evidence"]
        assert evidence["legacy_passed"] + evidence["fresh_passed"] == data["tests"]["total"]
        assert sum(r["approved_tests"] for r in evidence["runs"]) == data["tests"]["total"]
        assert data["batches"]["reconciled"] == data["batches"]["total"]
        assert all(r["status"] == "present" for r in data["model_details"])
        assert all(r["execution_seconds"] is None for r in data["model_details"])
    else:
        assert data["build_success"] is True
        assert data["total_operations"] == (
            data["models"]["total"] + data["tests"]["total"]
        )


def test_batch_reconciliation(client):

    batches = get(
        client,
        "/api/qualidade/lotes"
    )

    assert len(batches) > 0
    assert all(b["reconciled"] for b in batches)

def test_dashboard_available(client):
    response = client.get("/dashboard/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Commerce Analytics" in response.text


def test_dashboard_css(client):
    response = client.get("/dashboard/styles.css")

    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]


def test_dashboard_javascript(client):
    response = client.get("/dashboard/dashboard.js")

    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]