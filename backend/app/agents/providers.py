"""LLM providers.

Four implementations share one interface:
  * GeminiProvider  - Google AI Studio (free tier), the documented default
  * OpenAIProvider  - OpenAI chat completions
  * GroqProvider    - Groq's OpenAI-compatible endpoint
  * LocalProvider   - no key needed: a deterministic planner + composer that
                      drives the SAME LangGraph graph and the SAME real tools.
                      It is labelled as such everywhere in the UI; it does not
                      fake results, it reads real tool outputs and writes
                      sentences from them.

The graph does not care which one is active.
"""
from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

from ..core.config import get_settings
from ..core.logging import get_logger
from . import prompts
from .local_planner import LocalPlanner

log = get_logger(__name__)
settings = get_settings()

JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


class LLMError(RuntimeError):
    pass


class LLMProvider(Protocol):
    name: str
    model: str
    mode: str

    def plan(self, *, request: str, profile: dict, tools: list[dict], previous_results: list[dict], history: list[dict]) -> dict: ...
    def synthesize(self, *, request: str, results: list[dict], profile: dict, retrieved: list[dict]) -> dict: ...
    def critique(self, *, request: str, findings: list[dict], results: list[dict]) -> dict: ...


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text).strip()
    match = JSON_BLOCK.search(text)
    if not match:
        raise LLMError("The model did not return JSON.")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model returned invalid JSON: {exc}") from exc


class _HTTPProvider:
    mode = "llm"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def _complete(self, system: str, user: str, *, json_mode: bool = True, temperature: float = 0.1) -> str:  # pragma: no cover - overridden
        raise NotImplementedError

    def plan(self, *, request, profile, tools, previous_results, history) -> dict:
        user = prompts.planner_user_prompt(request, _profile_summary(profile), tools, _results_summary(previous_results), _history_summary(history))
        raw = self._complete(prompts.PLANNER_SYSTEM, user)
        data = _extract_json(raw)
        steps = data.get("steps") or []
        if not isinstance(steps, list):
            steps = []
        return {"analysis_goal": data.get("analysis_goal", ""), "steps": [s for s in steps if isinstance(s, dict)]}

    def synthesize(self, *, request, results, profile, retrieved) -> dict:
        user = (
            f"USER REQUEST:\n{request}\n\nDATASET PROFILE:\n{_profile_summary(profile)}\n\n"
            f"TOOL RESULTS (the only allowed source of numbers):\n{_results_summary(results, verbose=True)}\n\n"
            f"DOCUMENTATION PASSAGES (context only, never dataset numbers):\n{_retrieved_summary(retrieved)}"
        )
        return _extract_json(self._complete(prompts.SYNTH_SYSTEM, user))

    def critique(self, *, request, findings, results) -> dict:
        user = f"USER REQUEST:\n{request}\n\nFINDINGS TO VERIFY:\n{json.dumps(findings, default=str)[:8000]}\n\nTOOL RESULTS:\n{_results_summary(results, verbose=True)}"
        data = _extract_json(self._complete(prompts.CRITIC_SYSTEM, user))
        data.setdefault("supported", True)
        data.setdefault("issues", [])
        data.setdefault("missing_evidence", [])
        return data


class GeminiProvider(_HTTPProvider):
    ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        super().__init__(api_key)
        self.model = model or settings.gemini_model
        self.name = "gemini"

    def _complete(self, system: str, user: str, *, json_mode: bool = True, temperature: float = 0.1) -> str:
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 4096},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(self.ENDPOINT.format(model=self.model), params={"key": self.api_key}, json=body)
        if resp.status_code >= 400:
            raise LLMError(f"Gemini API error {resp.status_code}: {resp.text[:400]}")
        payload = resp.json()
        try:
            parts = payload["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError) as exc:
            raise LLMError(f"Gemini returned no content: {json.dumps(payload)[:300]}") from exc
        return "".join(p.get("text", "") for p in parts)


class OpenAIProvider(_HTTPProvider):
    ENDPOINT = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        super().__init__(api_key)
        self.model = model or settings.openai_model
        self.name = "openai"

    def _complete(self, system: str, user: str, *, json_mode: bool = True, temperature: float = 0.1) -> str:
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(self.ENDPOINT, headers={"Authorization": f"Bearer {self.api_key}"}, json=body)
        if resp.status_code >= 400:
            raise LLMError(f"OpenAI API error {resp.status_code}: {resp.text[:400]}")
        return resp.json()["choices"][0]["message"]["content"]


class GroqProvider(OpenAIProvider):
    ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        super().__init__(api_key, model or settings.groq_model)
        self.name = "groq"


class LocalProvider:
    """Deterministic planner/composer used when no API key is configured."""

    name = "local"
    mode = "local"
    model = "rule-based planner"

    def __init__(self) -> None:
        self._planner = LocalPlanner()

    def plan(self, *, request, profile, tools, previous_results, history) -> dict:
        return self._planner.plan(request=request, profile=profile, results=previous_results, history=history)

    def synthesize(self, *, request, results, profile, retrieved) -> dict:
        return self._planner.synthesize(request=request, results=results, profile=profile, retrieved=retrieved)

    def critique(self, *, request, findings, results) -> dict:
        return self._planner.critique(request=request, findings=findings, results=results)


def get_provider() -> LLMProvider:
    provider = (settings.llm_provider or "gemini").lower()
    key = settings.provider_key(provider)
    if provider == "gemini" and key:
        return GeminiProvider(key)
    if provider == "openai" and key:
        return OpenAIProvider(key)
    if provider == "groq" and key:
        return GroqProvider(key)
    if provider in ("gemini", "openai", "groq") and not key:
        log.warning("provider '%s' has no API key; falling back to the local deterministic planner", provider)
    return LocalProvider()


def provider_status() -> dict[str, Any]:
    provider = (settings.llm_provider or "gemini").lower()
    key = bool(settings.provider_key(provider))
    active = get_provider()
    return {
        "configured_provider": provider,
        "active_provider": active.name,
        "mode": active.mode,
        "model": active.model,
        "api_key_present": key,
        "demo_mode": active.mode == "local",
        "message": (
            f"Running with {active.name} ({active.model})."
            if active.mode == "llm"
            else "No LLM key configured: the agent runs with the local deterministic planner. "
            "Every tool call is real; add a free Gemini key in .env to switch the reasoning to an LLM."
        ),
    }


def _profile_summary(profile: dict) -> str:
    if not profile:
        return ""
    cols = ", ".join(f"{c['name']}({c['kind']})" for c in profile.get("column_profiles", [])[:30])
    return (
        f"{profile.get('rows', 0):,} rows x {profile.get('columns', 0)} columns. "
        f"Columns: {cols}. Numeric: {', '.join(profile.get('numeric_columns', [])[:10])}. "
        f"Categorical: {', '.join(profile.get('categorical_columns', [])[:10])}. "
        f"Date column: {profile.get('detected_date_column') or 'none'}. "
        f"Duplicates: {profile.get('duplicate_rows', 0)}. Missing: {profile.get('missing_pct', 0)}%."
    )


def _results_summary(results: list[dict], verbose: bool = False) -> str:
    if not results:
        return ""
    lines = []
    for r in results:
        if r.get("status") != "ok":
            lines.append(f"- {r.get('tool')}: FAILED ({r.get('error')})")
            continue
        payload = r.get("output", {})
        text = json.dumps(payload, default=str)
        limit = 2200 if verbose else 500
        lines.append(f"- {r.get('tool')} (args={json.dumps(r.get('arguments', {}), default=str)[:200]}): {text[:limit]}")
    return "\n".join(lines)


def _retrieved_summary(retrieved: list[dict]) -> str:
    if not retrieved:
        return "None."
    return "\n".join(f"- [{r['source']}] {r['text'][:400]}" for r in retrieved[:5])


def _history_summary(history: list[dict]) -> str:
    if not history:
        return ""
    return "\n".join(f"{m.get('role')}: {str(m.get('content'))[:300]}" for m in history[-6:])
