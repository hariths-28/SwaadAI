from app.contracts import ToolSpec, ToolContext


def _finish(ctx: ToolContext, summary: str = "", **extra) -> dict:
    return {"ok": True, "summary": summary, **extra}


TOOLS = [
    ToolSpec(
        name="finish",
        description="Call this when the task is complete, with a short summary of what was done and why.",
        parameters={"type": "object",
                    "properties": {"summary": {"type": "string"}},
                    "required": ["summary"]},
        fn=_finish, kind="terminal", agents=("ops", "call"), owner="P2",
    ),
]