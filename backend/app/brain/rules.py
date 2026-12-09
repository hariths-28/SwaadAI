"""Health rules as hard filters (PRD 12.3). Owner: Person 2. Pure.

    allowed_dishes(dishes, members, rules, date) -> list[Dish]
    violations(menu, members, rules, date) -> list[str]   # must be [] for every returned menu
"""
from app.contracts import Dish, Menu  # noqa: F401
