"""Collects every ToolSpec (PRD 10). Owner: P2. Modules/lists that don't exist yet are skipped."""
import importlib
import logging

from app.contracts import ToolSpec

log = logging.getLogger(__name__)

# (module, exported list names). P3/P4 export these lists (PRD 10).
_SOURCES = [
    ("app.tools.household_tools", ("TOOLS",)),   # P4
    ("app.tools.order_tools", ("TOOLS",)),       # P4
    ("app.tools.notify_tools", ("TOOLS",)),      # P4
    ("app.call.call_tools", ("CALL_TOOLS", "OPS_CALL_TOOLS")),  # P3
    ("app.agent.memory", ("TOOLS",)),            # P2
]
_cache: list[ToolSpec] | None = None


def all_tools() -> list[ToolSpec]:
    global _cache
    if _cache is None:
        tools: list[ToolSpec] = []
        for mod, names in _SOURCES:
            try:
                m = importlib.import_module(mod)
            except ImportError as e:
                log.warning("tool module %s not importable: %s", mod, e)
                continue
            for n in names:
                tools.extend(getattr(m, n, []))
        seen = [t.name for t in tools]
        dupes = {n for n in seen if seen.count(n) > 1}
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
