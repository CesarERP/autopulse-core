import os
import time
from typing import Any
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg import Error as PsycopgError

from app.db import get_connection
from app.schemas import (
    HealthStatus,
    LineStatus,
    ODataCollection,
    ProductionLineOut,
    ProductionLineStatusUpdate,
    PurchaseOrderOut,
    PurchaseOrderStatus,
    PurchaseOrderStatusUpdate,
    SupplierOut,
)

app = FastAPI(
    title="AutoPulse SAP S/4HANA Mock Gateway",
    version="1.0.0",
    description="Decoupled OData v4 style ERP simulator for Clean Core integrations.",
)

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed_origins if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthStatus, tags=["Observability"])
def health_check() -> HealthStatus:
    started = time.perf_counter()
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        latency = round((time.perf_counter() - started) * 1000, 2)
        return HealthStatus(
            status="ok",
            service="sap-mock",
            database="connected",
            db_latency_ms=latency,
        )
    except PsycopgError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database health check failed: {exc}",
        ) from exc


@app.get(
    "/sap/opu/odata4/sap/api_business_partner/v1/A_Supplier",
    response_model=ODataCollection[SupplierOut],
    tags=["SAP Business Partner"],
)
def list_suppliers(
    tier: int | None = Query(default=None, ge=1, le=3),
) -> ODataCollection[SupplierOut]:
    query = """
        SELECT id, sap_vendor_id, name, tier, country_code, contact_email, sla_compliance_rate
        FROM suppliers
    """
    params: list[Any] = []
    if tier is not None:
        query += " WHERE tier = %s"
        params.append(tier)
    query += " ORDER BY sap_vendor_id ASC"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

    return ODataCollection(
        odata_context="$metadata#A_Supplier",
        odata_count=len(rows),
        value=[SupplierOut(**row) for row in rows],
    )


@app.get(
    "/sap/opu/odata4/sap/api_production_line/v1/A_ProductionLine",
    response_model=ODataCollection[ProductionLineOut],
    tags=["SAP Manufacturing"],
)
def list_production_lines(
    plant_code: str | None = Query(default=None, max_length=16),
    status: LineStatus | None = Query(default=None),
) -> ODataCollection[ProductionLineOut]:
    query = """
        SELECT id, plant_code, line_code, name, area, status, updated_at
        FROM production_lines
    """
    filters: list[str] = []
    params: list[Any] = []

    if plant_code:
        filters.append("plant_code = %s")
        params.append(plant_code.upper())
    if status:
        filters.append("status = %s")
        params.append(status)

    if filters:
        query += " WHERE " + " AND ".join(filters)
    query += " ORDER BY line_code ASC"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

    return ODataCollection(
        odata_context="$metadata#A_ProductionLine",
        odata_count=len(rows),
        value=[ProductionLineOut(**row) for row in rows],
    )


@app.patch(
    "/sap/opu/odata4/sap/api_production_line/v1/A_ProductionLine/{line_code}",
    response_model=ProductionLineOut,
    tags=["SAP Manufacturing"],
)
def update_production_line_status(
    line_code: str,
    payload: ProductionLineStatusUpdate,
) -> ProductionLineOut:
    query = """
        UPDATE production_lines
        SET status = %s, updated_at = NOW()
        WHERE line_code = %s
        RETURNING id, plant_code, line_code, name, area, status, updated_at
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (payload.status, line_code.upper()))
            row = cur.fetchone()
        conn.commit()

    if not row:
        raise HTTPException(status_code=404, detail="Production line not found")

    return ProductionLineOut(**row)


@app.get(
    "/sap/opu/odata4/sap/api_purchaseorder_process/v1/A_PurchaseOrder",
    response_model=ODataCollection[PurchaseOrderOut],
    tags=["SAP Procure-to-Pay"],
)
def list_purchase_orders(
    status: PurchaseOrderStatus | None = Query(default=None),
    supplier_id: UUID | None = Query(default=None),
) -> ODataCollection[PurchaseOrderOut]:
    query = """
        SELECT
            po.id,
            po.sap_po_number,
            po.supplier_id,
            s.sap_vendor_id,
            s.name AS supplier_name,
            po.line_id,
            pl.line_code,
            po.material_sku,
            po.material_desc,
            po.quantity,
            po.expected_delivery_at,
            po.actual_delivery_at,
            po.status,
            po.updated_at
        FROM purchase_orders po
        JOIN suppliers s ON s.id = po.supplier_id
        JOIN production_lines pl ON pl.id = po.line_id
    """
    filters: list[str] = []
    params: list[Any] = []

    if status:
        filters.append("po.status = %s")
        params.append(status)
    if supplier_id:
        filters.append("po.supplier_id = %s")
        params.append(supplier_id)

    if filters:
        query += " WHERE " + " AND ".join(filters)
    query += " ORDER BY po.expected_delivery_at ASC"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

    return ODataCollection(
        odata_context="$metadata#A_PurchaseOrder",
        odata_count=len(rows),
        value=[PurchaseOrderOut(**row) for row in rows],
    )


@app.patch(
    "/sap/opu/odata4/sap/api_purchaseorder_process/v1/A_PurchaseOrder/{sap_po_number}",
    response_model=PurchaseOrderOut,
    tags=["SAP Procure-to-Pay"],
)
def update_purchase_order_status(
    sap_po_number: str,
    payload: PurchaseOrderStatusUpdate,
) -> PurchaseOrderOut:
    update_query = """
        UPDATE purchase_orders
        SET
            status = %s,
            actual_delivery_at = CASE WHEN %s = 'delivered' THEN NOW() ELSE actual_delivery_at END,
            updated_at = NOW()
        WHERE sap_po_number = %s
        RETURNING id
    """
    select_query = """
        SELECT
            po.id,
            po.sap_po_number,
            po.supplier_id,
            s.sap_vendor_id,
            s.name AS supplier_name,
            po.line_id,
            pl.line_code,
            po.material_sku,
            po.material_desc,
            po.quantity,
            po.expected_delivery_at,
            po.actual_delivery_at,
            po.status,
            po.updated_at
        FROM purchase_orders po
        JOIN suppliers s ON s.id = po.supplier_id
        JOIN production_lines pl ON pl.id = po.line_id
        WHERE po.id = %s
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(update_query, (payload.status, payload.status, sap_po_number))
            updated = cur.fetchone()
            if not updated:
                raise HTTPException(status_code=404, detail="Purchase order not found")
            cur.execute(select_query, (updated["id"],))
            row = cur.fetchone()
        conn.commit()

    return PurchaseOrderOut(**row)