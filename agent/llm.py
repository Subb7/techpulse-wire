"""Multi-tier free LLM router supporting FreeLLMAPI/OmniRoute + automatic multi-provider failover."""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class LLMRouter:
    """Routes prompts across FreeLLMAPI/OmniRoute and direct free-tier LLM providers with automatic failover."""

    def __init__(self, settings: dict[str, Any], usage_path: Path) -> None:
        self.providers = settings.get("pipeline", {}).get("providers", [])
        caps = settings.get("pipeline", {}).get("llm_caps", {})
        self.max_per_run = int(caps.get("max_requests_per_run", 15))
        self.max_per_day = int(caps.get("max_requests_per_day", 250))
        self.usage_path = usage_path
        self.run_requests = 0
        self.usage = self._load_usage()

    def _today(self) -> str:
        return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    def _load_usage(self) -> dict[str, Any]:
        today = self._today()
        if self.usage_path.exists():
            try:
                data = json.loads(self.usage_path.read_text(encoding="utf-8"))
                if data.get("date") == today:
                    return data
            except json.JSONDecodeError:
                pass
        return {"date": today, "requests": 0, "by_provider": {}}

    def _save_usage(self) -> None:
        self.usage_path.parent.mkdir(parents=True, exist_ok=True)
        self.usage_path.write_text(json.dumps(self.usage, indent=2), encoding="utf-8")

    def _check_caps(self) -> None:
        if self.run_requests >= self.max_per_run:
            raise RuntimeError(f"Per-run LLM cap reached ({self.max_per_run}).")
        if self.usage["requests"] >= self.max_per_day:
            raise RuntimeError(f"Daily LLM cap reached ({self.max_per_day}).")

    def _call_gemini(self, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openai_compat(
        self,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        endpoint = base_url.rstrip("/")
        if not endpoint.endswith("/chat/completions"):
            endpoint = f"{endpoint}/chat/completions"
        payload = {
            "model": model,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=50) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"]

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Try every configured provider/model tier in order; cascade immediately on 429/5xx/quota errors."""
        self._check_caps()
        errors: list[str] = []

        for provider in self.providers:
            name = provider["name"]
            api_key = os.getenv(provider["env_key"], "").strip()
            if not api_key:
                continue

            base_url = provider.get("base_url", "")
            if provider.get("base_url_env"):
                base_url = os.getenv(provider["base_url_env"], "").strip()
                if not base_url:
                    continue

            model = provider.get("model", "auto")
            if provider.get("model_env"):
                model = os.getenv(provider["model_env"], "").strip() or model

            try:
                if provider.get("protocol") == "gemini" or name.startswith("gemini"):
                    raw = self._call_gemini(api_key, model, system_prompt, user_prompt)
                else:
                    raw = self._call_openai_compat(base_url, api_key, model, system_prompt, user_prompt)

                cleaned = raw.strip()
                if cleaned.startswith("```"):
                    cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

                parsed = json.loads(cleaned)
                self.run_requests += 1
                self.usage["requests"] += 1
                key_label = f"{name}:{model}"
                self.usage["by_provider"][key_label] = self.usage["by_provider"].get(key_label, 0) + 1
                self._save_usage()
                print(f"[llm] Succeeded via {key_label}")
                return parsed
            except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError, TimeoutError) as exc:
                print(f"[llm-failover] {name} ({model}) failed -> trying next backup: {exc}")
                errors.append(f"{name}({model}): {exc}")
                continue

        if not errors:
            raise RuntimeError(
                "No LLM API keys found. Set CUSTOM_LLM_API_KEY + CUSTOM_LLM_BASE_URL (FreeLLMAPI/OmniRoute) or GEMINI_API_KEY / GROQ_API_KEY / OPENROUTER_API_KEY."
            )
        raise RuntimeError("All configured LLM models failed: " + " | ".join(errors))
