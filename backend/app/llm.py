"""Single LLM wrapper so the provider can be swapped (PRD 12.6). Owner: Person 2.

Provider is picked by LLM_PROVIDER / LLM_API_KEY / LLM_MODEL / OLLAMA_URL in .env.
"""


class LLMError(Exception):
    pass


def call_llm_json(prompt: str, schema_hint: str, temperature: float = 0) -> dict:
    """Calls the configured provider, forces JSON output, retries once on invalid JSON,
    raises LLMError otherwise."""
    raise NotImplementedError
