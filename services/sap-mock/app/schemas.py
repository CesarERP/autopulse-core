from datetime import datetime
from decimal import Decimal
from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

LineStatus = Literal["operational", "degraded", "stopped", "maintenance"]
PurchaseOrderStatus = Literal[
    "scheduled", "in_transit", "delayed", "delivered", "cancelled"
]


class ODataCollection(BaseModel, Generic[T]):
    model_config = ConfigDict(populate_by_name=True)

    odata_context: str = Field(serialization_alias="@odata.context")
    odata_count: int = Field(serialization_alias="@odata.count")
    value: list[T]


class HealthStatus(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    database: Literal["connected", "error"]
    db_latency_ms: float


class SupplierOut(BaseModel):
    id: UUID
    sap_vendor_id: str
    name: str
    tier: int
    country_code: str
    contact_email: str
    sla_compliance_rate: Decimal


class ProductionLineOut(BaseModel):
    id: UUID
    plant_code: str
    line_code: str
    name: str
    area: str
    status: LineStatus
    updated_at: datetime


class ProductionLineStatusUpdate(BaseModel):
    status: LineStatus


class PurchaseOrderOut(BaseModel):
    id: UUID
    sap_po_number: str
    supplier_id: UUID
    sap_vendor_id: str
    supplier_name: str
    line_id: UUID
    line_code: str
    material_sku: str
    material_desc: str
    quantity: int
    expected_delivery_at: datetime
    actual_delivery_at: datetime | None
    status: PurchaseOrderStatus
    updated_at: datetime


class PurchaseOrderStatusUpdate(BaseModel):
    status: PurchaseOrderStatus