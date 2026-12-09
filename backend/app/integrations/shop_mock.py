"""Mock shop standing in for an ONDC seller / kirana (PRD 11.5). Owner: Person 3.
GET /mock/shop/catalog -> data/catalog.json
POST /mock/shop/orders {lines} -> {shop_order_id: "SHOP-<n>", status: "CONFIRMED"}; unknown SKU -> 400
"""
