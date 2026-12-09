"""Cook speech text -> structured data (PRD 12.1). Owner: Person 2. Pure: no DB, no FastAPI.

Implement with the same signatures as the stubs in app/contracts.py:
    parse_stock(text) -> list[StockReport]
    parse_menu_choice(text, menus) -> Optional[int]
    parse_yes_no(text) -> Optional[bool]
"""
from app.contracts import Menu, StockReport  # noqa: F401
