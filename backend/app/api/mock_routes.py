"""Mock shop routes (PRD 9.4 and 15.5). Owner: P4."""
from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.contracts import OrderLine
from app.db import repo
from app.integrations import shop_mock

router = APIRouter()


class ShopOrderLineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1)
    sku: str = Field(min_length=1)
    qty_packs: int = Field(ge=1, le=10)


class ShopOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lines: list[ShopOrderLineRequest] = Field(min_length=1, max_length=50)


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
