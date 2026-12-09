"""Pantry model: decay, cook reports, questions, deliveries (PRD 12.2). Owner: Person 2. Pure.

    apply_reports(pantry, reports, today) -> list[PantryItem]
    daily_decay(pantry, days=1) -> list[PantryItem]
    pick_questions(pantry, candidate_dishes, max_q=2) -> list[str]
    add_delivery(pantry, lines, catalog) -> list[PantryItem]
"""
from app.contracts import Dish, OrderLine, PantryItem, StockReport  # noqa: F401
