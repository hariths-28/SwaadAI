"""Mock shop routes (PRD 9.4 and 15.5). Owner: P4."""
from __future__ import annotations

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.contracts import OrderLine
from app.db import repo
from app.integrations import delhivery_mock, shop_mock

router = APIRouter()


class ShopOrderLineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1)
    sku: str = Field(min_length=1)
    qty_packs: int = Field(ge=1, le=10)


class ShopOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lines: list[ShopOrderLineRequest] = Field(min_length=1, max_length=50)


class ShipmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: int = Field(gt=0)


class DemoFlagsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pincode_ok: StrictBool | None = None
    out_of_stock: list[str] | None = None
    rider_available: StrictBool | None = None
    today: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.get("/api/demo/flags")
def get_demo_flags() -> dict:
    return repo.get_demo_flags()


@router.post("/api/demo/flags")
def update_demo_flags(body: DemoFlagsPatch) -> dict:
    values = body.model_dump(exclude_unset=True)
    if "today" in values and values["today"] is not None:
        try:
            date.fromisoformat(values["today"])
        except ValueError as error:
            raise HTTPException(status_code=422, detail="today must be a valid ISO date.") from error
    if "out_of_stock" in values:
        known = set(repo.get_items_meta())
        unknown = set(values["out_of_stock"]) - known
        if unknown:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown catalog items: {', '.join(sorted(unknown))}",
            )
    try:
        return repo.set_demo_flags(**values)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/mock/shop/catalog")
def get_mock_catalog() -> dict:
    catalog = repo.get_catalog()
    return {
        "items": [
            {"item_id": item_id, **product}
            for item_id, product in catalog.items()
        ],
    }


@router.post("/mock/shop/orders")
def create_mock_shop_order(
    payload: ShopOrderRequest,
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", max_length=128
    ),
) -> dict:
    catalog = repo.get_catalog()
    metadata = repo.get_items_meta()
    lines = []
    for requested in payload.lines:
        product = catalog.get(requested.item_id, {})
        item = metadata.get(requested.item_id, {})
        lines.append(OrderLine(
            item_id=requested.item_id,
            sku=requested.sku,
            name_en=item.get("name_en", requested.item_id),
            qty_packs=requested.qty_packs,
            price_inr=requested.qty_packs * product.get("price_inr", 0),
        ))

    try:
        key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else uuid4().hex
        return shop_mock.place(
            lines,
            catalog,
            idempotency_key=key,
        )
    except shop_mock.ShopOrderError as error:
        raise HTTPException(
            status_code=400,
            detail={"reason_code": error.reason_code, "reason": error.reason},
        ) from error


@router.get("/mock/delhivery/pincode/{pincode}")
def get_mock_pincode(pincode: str) -> dict:
    try:
        return delhivery_mock.check_pincode(pincode)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/mock/delhivery/shipments")
def create_mock_shipment(payload: ShipmentRequest) -> dict:
    try:
        order = repo.get_order(payload.order_id)
        if order["status"] != "PLACED":
            raise HTTPException(status_code=409, detail="Only placed orders can be shipped.")
        if order["waybill"]:
            return {
                "waybill": order["waybill"],
                "status": order["shipment_status"],
            }
        shipment = delhivery_mock.create_shipment(payload.order_id)
        repo.set_shipment(
            payload.order_id,
            shipment["waybill"],
            shipment["status"],
        )
        return shipment
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
