from calendar import monthrange
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def get(client, path, params=None):
    response = client.get("/api/recebiveis/" + path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def assert_close(actual, expected, tolerance="0.05"):
    assert abs(Decimal(str(actual)) - Decimal(str(expected))) <= Decimal(tolerance)


def test_monthly_references(client):
    rows = get(client, "filtros")
    dates = [date.fromisoformat(r["as_of_date"]) for r in rows]
    assert len(dates) >= 116
    assert date(2016, 5, 31) in dates
    assert date(2025, 12, 31) in dates
    assert dates == sorted(set(dates), reverse=True)
    assert all(d.day == monthrange(d.year, d.month)[1] for d in dates)
    for newer, older in zip(dates, dates[1:]):
        assert newer.year * 12 + newer.month - older.year * 12 - older.month == 1


def test_latest_reference_matches_evolution(client):
    refs = get(client, "filtros")
    latest = get(client, "indicadores")
    rows = get(client, "evolucao")
    assert latest["as_of_date"] == refs[0]["as_of_date"] == rows[-1]["period"]
    assert len(rows) == len(refs)
    for key in ("installments", "outstanding_installments",
                "overdue_installments", "outstanding_usd", "overdue_usd",
                "collection_rate_pct", "overdue_rate_pct"):
        assert latest[key] == rows[-1][key]


def test_v2_reconciliation_at_cutoff(client):
    data = get(client, "indicadores", {"as_of_date": "2025-12-31"})
    assert data["installments"] == 30382029
    assert data["overdue_installments"] == 4864505
    assert_close(data["outstanding_usd"], "2767707949.68")
    assert_close(data["overdue_usd"], "2341482191.35")


def test_filtered_historical_position(client):
    snapshot = "2020-12-31"
    filters = {"currency_code": "USD"}
    summary = get(client, "indicadores", {**filters, "as_of_date": snapshot})
    aging = get(client, "aging", {**filters, "as_of_date": snapshot})
    history = get(client, "evolucao", {**filters, "date_from": snapshot, "date_to": snapshot})
    assert summary["as_of_date"] == snapshot
    assert summary["installments"] > 0
    assert len(history) == 1 and history[0]["period"] == snapshot
    assert history[0]["installments"] == summary["installments"]
    assert sum(row["installments"] for row in aging) == summary["installments"]
    assert_close(history[0]["overdue_usd"], summary["overdue_usd"])
    assert_close(sum(Decimal(str(row["overdue_usd"])) for row in aging),
                 summary["overdue_usd"])


def test_history_invariants_and_bounds(client):
    rows = get(client, "evolucao", {"date_from": "2018-01-01", "date_to": "2020-12-31"})
    assert len(rows) == 36
    assert rows[0]["period"] == "2018-01-31"
    assert rows[-1]["period"] == "2020-12-31"
    assert [r["period"] for r in rows] == sorted(r["period"] for r in rows)
    for row in rows:
        assert 0 <= row["overdue_installments"] <= row["outstanding_installments"] <= row["installments"]
        assert 0 <= row["overdue_usd"] <= row["outstanding_usd"]
        aging_total = sum(Decimal(str(row[k])) for k in (
            "overdue_01_30_usd", "overdue_31_60_usd",
            "overdue_61_90_usd", "overdue_91_plus_usd"))
        assert_close(aging_total, row["overdue_usd"])
        if row["outstanding_usd"] > 0:
            assert_close(row["overdue_rate_pct"],
                         100 * Decimal(str(row["overdue_usd"])) /
                         Decimal(str(row["outstanding_usd"])))


@pytest.mark.parametrize("path,params,status", [
    ("indicadores", {"as_of_date": "2016-05-18"}, 400),
    ("indicadores", {"as_of_date": "1900-01-31"}, 404),
    ("evolucao", {"date_from": "2025-12-31", "date_to": "2025-01-31"}, 400),
])
def test_invalid_history_parameters(client, path, params, status):
    assert client.get("/api/recebiveis/" + path, params=params).status_code == status
