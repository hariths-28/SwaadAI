"""LLM wrapper over any OpenAI-compatible chat API (PRD 9.2, 15.1).

def chat_with_tools(messages: list[dict], tools: list[dict], model: str | None = None,
                    temperature: float = 0.2) -> LLMReply: ...
def chat_json(prompt: str, schema_hint: str, model: str | None = None) -> dict: ...   # JSON-only answer

Owner: P2. Edit only if you are P2 (PRD Section 7.2)."""
