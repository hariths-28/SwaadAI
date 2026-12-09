import importlib
from app.contracts import ToolSpec  # CONFIRM import path

# Each module exports a TOOLS list. Tonight: only PRD 10.4's tools.
_MODULES = [
    "app.agent.memory",
    # P3 / P4 add their modules here, e.g. "app.tools.pantry", "app.tools.orders"
]
_cache: list[ToolSpec] | None = None


def all_tools() -> list[ToolSpec]:
    global _cache
    if _cache is None:
        tools: list[ToolSpec] = []
        for m in _MODULES:
            tools.extend(importlib.import_module(m).TOOLS)
        names = [t.name for t in tools]
        dupes = {n for n in names if names.count(n) > 1}
        if dupes:
            raise RuntimeError(f"duplicate tool names: {dupes}")
        _cache = tools
    return _cache


def tools_for(agent: str) -> list[ToolSpec]:
    return [t for t in all_tools() if agent in t.agents]


def get(name: str) -> ToolSpec:
    for t in all_tools():
        if t.name == name:
            return t
    raise KeyError(name)