"""Deterministic response replay cache for reproducible offline benchmark runs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .tool_selection import BenchmarkCase, ProviderDecision


def cache_key(case_id: str, model: str, prompt_hash: str) -> str:
    raw = f"{case_id}|{model}|{prompt_hash}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class ReplayCache:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir

    def _path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, case_id: str, model: str, prompt_hash: str) -> ProviderDecision | None:
        p = self._path(cache_key(case_id, model, prompt_hash))
        if not p.is_file():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        return ProviderDecision(
            tool=data.get("tool"),
            args=dict(data.get("args") or {}),
            confirmation_required=bool(data.get("confirmation_required", False)),
            clarification_asked=bool(data.get("clarification_asked", False)),
            tokens=int(data.get("tokens", 0)),
        )

    def put(self, case_id: str, model: str, prompt_hash: str, decision: ProviderDecision) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        p = self._path(cache_key(case_id, model, prompt_hash))
        p.write_text(json.dumps(asdict(decision), indent=2), encoding="utf-8")
        return p


class ReplayProvider:
    """Wraps another provider to serve cached responses (--replay) or record them (--record)."""

    def __init__(
        self,
        inner: object,
        cache: ReplayCache,
        *,
        model: str,
        prompt_hash: str,
        replay: bool = False,
        record: bool = False,
    ) -> None:
        self._inner = inner
        self._cache = cache
        self._model = model
        self._prompt_hash = prompt_hash
        self._replay = replay
        self._record = record
        self.name = f"{getattr(inner, 'name', 'provider')}{':replay' if replay else ''}"

    def predict(self, case: BenchmarkCase) -> ProviderDecision:
        if self._replay:
            hit = self._cache.get(case.id, self._model, self._prompt_hash)
            if hit is not None:
                return hit
            raise KeyError(f"Replay cache miss for case={case.id} model={self._model}")
        decision = self._inner.predict(case)  # type: ignore[attr-defined]
        if self._record:
            self._cache.put(case.id, self._model, self._prompt_hash, decision)
        return decision
