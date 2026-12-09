"""07:00 daily job (APScheduler) + manual trigger. Owner: Person 3.

TODO(P3): start a BackgroundScheduler in main.py's lifespan, run daily_decay, then create
a call row in S1 at household.call_time. POST /api/demo/run-morning calls run_morning() directly.
"""


def run_morning() -> int:
    """Create today's call and return its id."""
    raise NotImplementedError
