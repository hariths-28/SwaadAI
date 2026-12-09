"""Mock shop and mock Delhivery (PRD 9.4, 15.5).
Tonight: POST /mock/shop/orders. Later: GET /mock/shop/catalog, GET /mock/delhivery/pincode/{pin},
POST /mock/delhivery/shipments.

Use full paths: this router has no prefix.

Owner: P4. Edit only if you are P4 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
