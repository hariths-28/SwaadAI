"""Mock shop standing in for an ONDC seller / kirana (PRD 15.5)."""
from __future__ import annotations

from app.contracts import OrderLine


class ShopOrderError(Exception):
    def __init__(self, reason_code: str, reason: str):
        super().__init__(reason)
        self.reason_code = reason_code
        self.reason = reason


def place(
    lines: list[OrderLine], catalog: dict, idempotency_key: str
) -> dict:
    """Confirm a mock shop order after validating every canonical SKU and stock flag."""
    if not lines:
        raise ShopOrderError("INVALID_ORDER", "Cannot place an empty order.")
    for line in lines:
        product = catalog.get(line.item_id)
        if product is None or product.get("sku") != line.sku:
            raise ShopOrderError(
                "NOT_IN_CATALOG",
                f"{line.item_id} is not available with the requested shop SKU.",
            )
        if not product.get("in_stock", True):
            raise ShopOrderError(
                "OUT_OF_STOCK", f"{line.name_en} is currently out of stock."
            )
        if line.qty_packs < 1:
            raise ShopOrderError(
                "INVALID_ORDER", f"{line.item_id} must have at least one pack."
            )
    if not idempotency_key:
        raise ValueError("An idempotency key is required for shop orders.")
    return {
        "shop_order_id": f"SHOP-{idempotency_key}",
        "status": "CONFIRMED",
    }
