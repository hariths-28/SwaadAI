"""WhatsApp Cloud API family alerts with Approve/Reject buttons (PRD 11.4). Owner: Person 3.
Button ids: approve:<order_id>, reject:<order_id>."""
from typing import Optional


def send_text(to: str, body: str) -> dict:
    raise NotImplementedError


def send_approval(to: str, order_id: int, body: str) -> dict:
    raise NotImplementedError


def parse_webhook(payload: dict) -> Optional[tuple[str, int]]:
    """-> ("approve" | "reject", order_id), or None if the payload isn't a button reply."""
    raise NotImplementedError
