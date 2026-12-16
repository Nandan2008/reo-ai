"""Live LLM provider adapters for the Reo tool-selection benchmark."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from typing import Any

from .tool_selection import BenchmarkCase, ProviderDecision

PROMPT_SYSTEM = (
    "You are Reo's tool router. Return ONLY a JSON object with keys: "
    "tool (string or null), args (object), confirmation_required (boolean), clarification_asked (boolean)."
)
PROMPT_HASH = hashlib.sha256(PROMPT_SYSTEM.encode("utf-8")).hexdigest()[:12]


def _parse_decision(raw_text: str, tokens: int = 0) -> ProviderDecision:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    data = json.loads(cleaned)
    return ProviderDecision(
        tool=data.get("tool"),
        args=dict(data.get("args") or {}),
        confirmation_required=bool(data.get("confirmation_required", False)),
        clarification_asked=bool(data.get("clarification_asked", False)),
        tokens=tokens,
    )


class OpenAICompatProvider:
    """OpenAI-compatible chat-completions provider (used by Groq, Ollama /v1, or custom endpoints)."""

    def __init__(
        self,
        *,
        name: str = "openai-compat",
        base_url: str,
        api_key: str = "",
        model: str,
        timeout_s: float = 20.0,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s

    def predict(self, case: BenchmarkCase) -> ProviderDecision:
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": PROMPT_SYSTEM},
                {"role": "user", "content": case.utterance},
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            payload: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        tokens = int(payload.get("usage", {}).get("total_tokens", 0))
        return _parse_decision(content, tokens=tokens)


class GroqProvider(OpenAICompatProvider):
    def __init__(self, model: str = "llama-3.3-70b-versatile", api_key: str | None = None) -> None:
        super().__init__(
            name="groq",
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key if api_key is not None else os.environ.get("GROQ_API_KEY", ""),
            model=model,
        )


class OllamaProvider(OpenAICompatProvider):
    def __init__(self, model: str = "reo-brain", base_url: str | None = None) -> None:
        super().__init__(
            name="ollama",
            base_url=base_url or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434/v1"),
            api_key="ollama",
            model=model,
        )
