"""Reorder and decision (PRD 9.2, 13.4). Pure.

def build_reorder(pantry: list[PantryItem], catalog: dict, horizon_days: int = 7) -> tuple[list[OrderLine], list[dict]]: ...
def decide(lines: list[OrderLine], pantry: list[PantryItem], household: dict,
           hold: dict | None, pincode_ok: bool, catalog: dict, approved: bool = False) -> Decision: ...

Owner: P4. Edit only if you are P4 (PRD Section 7.2)."""
