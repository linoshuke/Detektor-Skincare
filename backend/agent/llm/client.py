from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from agent.llm.config import GeminiConfig
from agent.llm.quota import QuotaStore, QuotaStoreRouter


@dataclass
class LlmResult:
    ok: bool
    status: str
    text: str | None = None
    model: str | None = None
    prompt_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int | None = None
    retry_after_s: int | None = None
    error: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        data = {
            "ok": self.ok,
            "status": self.status,
            "text": self.text,
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": self.latency_ms,
            "retry_after_s": self.retry_after_s,
            "error": self.error,
        }
        if self.raw:
            data["raw"] = self.raw
        return data


def _parse_retry_delay(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return max(int(value), 1)
    if isinstance(value, str):
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", value)
        if m:
            return max(int(float(m.group(1))), 1)
    return None


def _extract_retry_after(response: httpx.Response | None, payload: Any) -> int | None:
    if response is not None:
        header = response.headers.get("retry-after")
        parsed = _parse_retry_delay(header)
        if parsed is not None:
            return parsed
    if isinstance(payload, dict):
        # google.rpc.RetryInfo
        details = ((payload.get("error") or {}).get("details") or [])
        if isinstance(details, list):
            for detail in details:
                if not isinstance(detail, dict):
                    continue
                if "retryDelay" in detail:
                    parsed = _parse_retry_delay(detail.get("retryDelay"))
                    if parsed is not None:
                        return parsed
    return None


class GeminiClient:
    def __init__(
        self,
        config: GeminiConfig | None = None,
        quota: QuotaStore | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        self.config = config or GeminiConfig.from_env()
        self.quota = quota or QuotaStoreRouter(self.config.usage_db)
        self.transport = transport

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self.config.api_key,
        }

    def _model_name(self, model: str | None = None) -> str:
        name = (model or self.config.model).strip()
        if name.startswith("models/"):
            name = name.split("/", 1)[1]
        return name

    def _url(self, path: str) -> str:
        return f"{self.config.base_url.rstrip('/')}/{path.lstrip('/')}"

    def _safe_error(self, response: httpx.Response | None, payload: Any, fallback: str) -> str:
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                msg = err.get("message")
                status = err.get("status")
                if isinstance(msg, str) and msg.strip():
                    # never leak key; api key should not be in message, but redact defensively
                    safe = msg.replace(self.config.api_key, "[redacted]") if self.config.api_key else msg
                    if isinstance(status, str) and status:
                        return f"{status}: {safe[:300]}"
                    return safe[:300]
        if response is not None:
            return f"HTTP {response.status_code}"
        return fallback

    def _request_json(self, method: str, path: str, *, json_body: dict[str, Any] | None = None) -> tuple[httpx.Response | None, Any, str | None]:
        try:
            with httpx.Client(timeout=self.config.timeout_s, transport=self.transport) as client:
                response = client.request(method, self._url(path), headers=self._headers(), json=json_body)
        except httpx.TimeoutException:
            return None, None, "timeout"
        except httpx.HTTPError as exc:
            return None, None, f"http_error:{exc.__class__.__name__}"

        payload: Any = None
        text = response.text or ""
        if text.strip():
            try:
                payload = response.json()
            except ValueError:
                payload = {"__non_json__": text[:500]}
        return response, payload, None

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        model: str | None = None,
        max_output_tokens: int | None = None,
        temperature: float | None = None,
        kind: str = "generate",
    ) -> LlmResult:
        ok, reason = self.config.availability()
        if not ok:
            status = reason or "unavailable"
            return LlmResult(ok=False, status=status, model=self._model_name(model), error=status)

        model_name = self._model_name(model)
        max_out = int(self.config.max_output_tokens if max_output_tokens is None else max_output_tokens)
        est = self.quota.estimate_tokens(prompt, max_out)
        decision = self.quota.check(
            estimated_tokens=est,
            rpm=self.config.rpm,
            tpm=self.config.tpm,
            rpd=self.config.rpd,
            tpd=self.config.tpd,
        )
        if not decision.allowed:
            return LlmResult(
                ok=False,
                status="quota_blocked",
                model=model_name,
                error=decision.reason,
                retry_after_s=decision.retry_after_s,
            )

        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self.config.temperature if temperature is None else float(temperature),
                "maxOutputTokens": max_out,
            },
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}

        attempts = max(self.config.max_retries, 0) + 1
        last: LlmResult | None = None
        for attempt in range(attempts):
            t0 = time.time()
            response, payload, transport_error = self._request_json(
                "POST", f"models/{model_name}:generateContent", json_body=body
            )
            latency_ms = int((time.time() - t0) * 1000)

            if transport_error == "timeout":
                self.quota.record(model=model_name, kind=kind, status="error", prompt_tokens=0, output_tokens=0, total_tokens=est, latency_ms=latency_ms)
                return LlmResult(ok=False, status="timeout", model=model_name, error="Request timeout", latency_ms=latency_ms)
            if transport_error or response is None:
                self.quota.record(model=model_name, kind=kind, status="error", prompt_tokens=0, output_tokens=0, total_tokens=est, latency_ms=latency_ms)
                return LlmResult(
                    ok=False,
                    status="http_error",
                    model=model_name,
                    error=transport_error or "No response object",
                    latency_ms=latency_ms,
                )

            status_code = response.status_code
            if status_code == 200 and isinstance(payload, dict) and "__non_json__" not in payload:
                usage = payload.get("usageMetadata") or {}
                prompt_tokens = int(usage.get("promptTokenCount") or 0)
                output_tokens = int(usage.get("candidatesTokenCount") or 0)
                total_tokens = int(usage.get("totalTokenCount") or (prompt_tokens + output_tokens))
                text = self._extract_text(payload)
                self.quota.record(
                    model=model_name,
                    kind=kind,
                    status="ok",
                    prompt_tokens=prompt_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                )
                if not text:
                    return LlmResult(
                        ok=False,
                        status="empty_response",
                        model=model_name,
                        prompt_tokens=prompt_tokens,
                        output_tokens=output_tokens,
                        total_tokens=total_tokens,
                        latency_ms=latency_ms,
                        error="No text candidate returned",
                        raw=payload,
                    )
                return LlmResult(
                    ok=True,
                    status="ok",
                    text=text,
                    model=model_name,
                    prompt_tokens=prompt_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                    raw=payload,
                )

            # non-200 / malformed
            retry_after = _extract_retry_after(response, payload)
            safe_err = self._safe_error(response, payload, "Gemini request failed")
            if isinstance(payload, dict) and "__non_json__" in payload:
                status = "malformed_response"
            elif status_code == 401 or status_code == 403:
                status = "unauthorized"
            elif status_code == 404:
                status = "model_not_found"
            elif status_code == 429:
                status = "rate_limited"
            elif 500 <= status_code < 600:
                status = "server_error"
            else:
                status = "http_error"

            record_status = "rate_limited" if status == "rate_limited" else "error"
            # on error we don't know real tokens; record conservative estimate so quota guard stays safe
            self.quota.record(model=model_name, kind=kind, status=record_status, prompt_tokens=0, output_tokens=0, total_tokens=est, latency_ms=latency_ms)

            last = LlmResult(
                ok=False,
                status=status,
                model=model_name,
                latency_ms=latency_ms,
                retry_after_s=retry_after,
                error=safe_err,
                raw=payload if isinstance(payload, dict) else {},
            )

            should_retry = status in {"rate_limited", "server_error"} and attempt < attempts - 1
            if not should_retry:
                return last
            wait_s = retry_after if (retry_after and retry_after <= 15) else min(2 * (attempt + 1), 5)
            # don't retry if local quota would be violated after wait
            future_check = self.quota.check(
                estimated_tokens=est,
                now_ts=time.time() + wait_s,
                rpm=self.config.rpm,
                tpm=self.config.tpm,
                rpd=self.config.rpd,
                tpd=self.config.tpd,
            )
            if not future_check.allowed:
                return last
            time.sleep(wait_s)

        return last or LlmResult(ok=False, status="unknown_error", model=model_name, error="Unknown error")

    def _extract_text(self, payload: dict[str, Any]) -> str | None:
        candidates = payload.get("candidates") or []
        if not isinstance(candidates, list):
            return None
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            content = cand.get("content") or {}
            parts = content.get("parts") or []
            texts: list[str] = []
            if isinstance(parts, list):
                for part in parts:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        texts.append(part["text"])
            if texts:
                return "\n".join(texts).strip()
        return None

    def ping(self, prompt: str = "Reply with the single word: OK") -> LlmResult:
        return self.generate(prompt, kind="ping", max_output_tokens=8, temperature=0.0)

    def list_models(self) -> LlmResult:
        ok, reason = self.config.availability()
        if not ok:
            status = reason or "unavailable"
            return LlmResult(ok=False, status=status, error=status)

        model_name = self._model_name()
        decision = self.quota.check(
            estimated_tokens=50,
            rpm=self.config.rpm,
            tpm=self.config.tpm,
            rpd=self.config.rpd,
            tpd=self.config.tpd,
        )
        if not decision.allowed:
            return LlmResult(ok=False, status="quota_blocked", model=model_name, error=decision.reason, retry_after_s=decision.retry_after_s)

        t0 = time.time()
        response, payload, transport_error = self._request_json("GET", "models")
        latency_ms = int((time.time() - t0) * 1000)
        if transport_error == "timeout":
            self.quota.record(model=model_name, kind="models", status="error", total_tokens=50, latency_ms=latency_ms)
            return LlmResult(ok=False, status="timeout", error="Request timeout", latency_ms=latency_ms)
        if transport_error or response is None:
            self.quota.record(model=model_name, kind="models", status="error", total_tokens=50, latency_ms=latency_ms)
            return LlmResult(ok=False, status="http_error", error=transport_error or "No response object", latency_ms=latency_ms)

        if response.status_code != 200 or not isinstance(payload, dict):
            status = "unauthorized" if response.status_code in (401, 403) else "http_error"
            if response.status_code == 429:
                status = "rate_limited"
            self.quota.record(model=model_name, kind="models", status=("rate_limited" if status == "rate_limited" else "error"), total_tokens=50, latency_ms=latency_ms)
            return LlmResult(ok=False, status=status, error=self._safe_error(response, payload, "Failed to list models"), latency_ms=latency_ms, raw=payload if isinstance(payload, dict) else {})

        models = []
        for item in payload.get("models") or []:
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods") or []
            if isinstance(methods, list) and "generateContent" in methods:
                models.append({
                    "name": item.get("name"),
                    "display_name": item.get("displayName"),
                    "input_token_limit": item.get("inputTokenLimit"),
                    "output_token_limit": item.get("outputTokenLimit"),
                })
        self.quota.record(model=model_name, kind="models", status="ok", total_tokens=50, latency_ms=latency_ms)
        return LlmResult(ok=True, status="ok", model=model_name, latency_ms=latency_ms, raw={"models": models, "count": len(models)})
