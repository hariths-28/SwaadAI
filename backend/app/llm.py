"""LLM wrapper over any OpenAI-compatible chat API (PRD 9.2, 15.1). Owner: P2."""
import json
import time
import uuid

from openai import OpenAI

from app.config import settings
from app.contracts import LLMReply, ToolCall

MODEL = settings.llm_model
FAST_MODEL = settings.llm_fast_model or settings.llm_model

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(base_url=settings.llm_base_url or None,
                         api_key=settings.llm_api_key or "none",
                         timeout=float(settings.llm_timeout_s),
                         max_retries=settings.llm_max_retries)
    return _client


def _mock() -> bool:
    return settings.llm_provider == "mock"


def chat_with_tools(messages: list[dict], tools: list[dict], model: str | None = None,
                    temperature: float = 0.2) -> LLMReply:
    if _mock():
        from app.agent import fake_llm
        return fake_llm.chat_with_tools(messages, tools, model, temperature)
    t0 = time.time()
    kwargs = dict(model=model or MODEL, messages=messages, temperature=temperature)
    if tools:
        kwargs.update(tools=tools, tool_choice="auto")
    r = _get_client().chat.completions.create(**kwargs)
    m = r.choices[0].message
    calls, raw_calls = [], []
    for c in (m.tool_calls or []):
        cid = c.id or f"call_{uuid.uuid4().hex[:8]}"          # some providers return empty ids
        try:
            args = json.loads(c.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        calls.append(ToolCall(id=cid, name=c.function.name, args=args))
        raw_calls.append({"id": cid, "type": "function",
                          "function": {"name": c.function.name,
                                       "arguments": c.function.arguments or "{}"}})
    raw = {"role": "assistant", "content": m.content or ""}
    if raw_calls:
        raw["tool_calls"] = raw_calls
    usage = r.usage.model_dump() if getattr(r, "usage", None) else {}
    return LLMReply(text=m.content or "", tool_calls=calls, raw_message=raw, usage=usage,
                    latency_ms=int((time.time() - t0) * 1000))


def chat_json(prompt: str, schema_hint: str, model: str | None = None) -> dict:
    """JSON-only answer; retries once on invalid JSON; raises ValueError otherwise."""
    if _mock():
        from app.agent import fake_llm
        return fake_llm.chat_json(prompt, schema_hint, model)
    last = ""
    for attempt in range(2):
        msgs = [{"role": "system", "content": f"Reply with ONLY valid JSON. Shape: {schema_hint}"},
                {"role": "user", "content": prompt if attempt == 0 else prompt + "\nReturn valid JSON only."}]
        try:
            r = _get_client().chat.completions.create(
                model=model or FAST_MODEL, messages=msgs, temperature=0,
                response_format={"type": "json_object"})
        except Exception:
            r = _get_client().chat.completions.create(model=model or FAST_MODEL, messages=msgs, temperature=0)
        last = (r.choices[0].message.content or "").strip()
        if last.startswith("```"):
            last = last.strip("`").removeprefix("json").strip()
        try:
            return json.loads(last)
        except json.JSONDecodeError:
            continue
    raise ValueError(f"LLM did not return valid JSON: {last[:200]}")
