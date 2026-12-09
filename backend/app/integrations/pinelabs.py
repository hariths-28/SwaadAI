"""Pine Labs Online (Plural) UAT: weekly card pre-auth hold + one capture (PRD 11.3). Owner: Person 3.
Set PAYMENTS_MOCK=true to fake these if the sandbox misbehaves."""


def get_token() -> str:
    raise NotImplementedError


def create_hold(amount_inr: float) -> dict:
    """-> {pinelabs_order_id, redirect_url}"""
    raise NotImplementedError


def capture(pinelabs_order_id: str, amount_inr: float) -> dict:
    raise NotImplementedError


def cancel(pinelabs_order_id: str) -> dict:
    raise NotImplementedError


def handle_webhook(payload: dict) -> None:
    raise NotImplementedError
