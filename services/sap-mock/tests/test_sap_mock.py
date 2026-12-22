from contextlib import contextmanager
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


class FakeCursor:
    def __init__(self, fetchone_result=None, fetchall_result=None):
        self.fetchone_result = fetchone_result
        self.fetchall_result = fetchall_result if fetchall_result is not None else []
        self.queries = []

    def execute(self, query, params=None):
        self.queries.append((query, params))

    def fetchone(self):
        return self.fetchone_result

    def fetchall(self):
        return self.fetchall_result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def patch_db(monkeypatch, fetchone_result=None, fetchall_result=None):
    cursor = FakeCursor(fetchone_result=fetchone_result, fetchall_result=fetchall_result)
    conn = FakeConnection(cursor)

    @contextmanager
    def _fake_conn():
        yield conn

    monkeypatch.setattr(main, "get_connection", _fake_conn)
    return cursor, conn


def test_health_ok(monkeypatch):
    patch_db(monkeypatch, fetchone_result={"?column?": 1})
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["service"] == "sap-mock"


def test_list_suppliers_odata_format(monkeypatch):
    sample = [
        {
            "id": uuid4(),
            "sap_vendor_id": "VEND-10045",
            "name": "Bosch Sistemas Automotrices Puebla",
            "tier": 1,
            "country_code": "MX",
            "contact_email": "logistics.pue@bosch-tier1.example",
            "sla_compliance_rate": Decimal("98.40"),
        }
    ]
    patch_db(monkeypatch, fetchall_result=sample)
    res = client.get("/sap/opu/odata4/sap/api_business_partner/v1/A_Supplier")
    assert res.status_code == 200
    body = res.json()
    assert body["@odata.context"] == "$metadata#A_Supplier"
    assert body["@odata.count"] == 1
    assert body["value"][0]["sap_vendor_id"] == "VEND-10045"


def test_update_missing_production_line_returns_404(monkeypatch):
    patch_db(monkeypatch, fetchone_result=None)
    res = client.patch(
        "/sap/opu/odata4/sap/api_production_line/v1/A_ProductionLine/UNKNOWN-01",
        json={"status": "stopped"},
    )
    assert res.status_code == 404


def test_update_production_line_rejects_invalid_status():
    res = client.patch(
        "/sap/opu/odata4/sap/api_production_line/v1/A_ProductionLine/PUE1-BODY-01",
        json={"status": "invalid_state"},
    )
    assert res.status_code == 422