from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from agent.llm.config import GeminiConfig, fingerprint_key
from agent.llm.quota import QuotaStore, QuotaStoreRouter

_COOLDOWN_RATE_LIMIT_S = 60
_COOLDOWN_UNAUTHORIZED_S = 3600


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
    key_id: str | None = None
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
            "key_id": self.key_id,
        }
        if self.raw:
            data["raw"] = self.raw
        return data


def _should_try_next_key(result: LlmResult) -> bool:
    if result.status in {"rate_limited", "unauthorized", "timeout", "server_error", "quota_blocked"}:
        return True
    return result.status == "http_error" and (result.error or "").startswith("http_error:")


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

    def _headers(self, api_key: str) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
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
                    safe = msg
                    for key in self.config.keys:
                        safe = safe.replace(key, "[redacted]")
                    if isinstance(status, str) and status:
                        return f"{status}: {safe[:300]}"
                    return safe[:300]
        if response is not None:
            return f"HTTP {response.status_code}"
        return fallback

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        api_key: str,
        json_body: dict[str, Any] | None = None,
    ) -> tuple[httpx.Response | None, Any, str | None]:
        try:
            with httpx.Client(timeout=self.config.timeout_s, transport=self.transport) as client:
                response = client.request(
                    method,
                    self._url(path),
                    headers=self._headers(api_key),
                    json=json_body,
                )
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

    def _quota_check(self, *, estimated_tokens: int, key_id: str, now_ts: float | None = None):
        return self.quota.check(
            estimated_tokens=estimated_tokens,
            now_ts=now_ts,
            rpm=self.config.rpm,
            tpm=self.config.tpm,
            rpd=self.config.rpd,
            tpd=self.config.tpd,
            key_id=key_id,
        )

    def _reserve(
        self,
        *,
        model_name: str,
        kind: str,
        estimated_tokens: int,
        key_id: str,
        now_ts: float | None = None,
    ):
        return self.quota.reserve(
            model=model_name,
            kind=kind,
            estimated_tokens=estimated_tokens,
            now_ts=now_ts,
            rpm=self.config.rpm,
            tpm=self.config.tpm,
            rpd=self.config.rpd,
            tpd=self.config.tpd,
            key_id=key_id,
        )

    def _denied_result(self, *, model_name: str, key_id: str, decision) -> LlmResult:
        reason = decision.reason or "quota_blocked"
        status = "rate_limited" if reason == "cooldown" else "quota_blocked"
        return LlmResult(
            ok=False,
            status=status,
            model=model_name,
            error=reason,
            retry_after_s=decision.retry_after_s,
            key_id=key_id,
        )

    def _key_candidates(
        self, *, estimated_tokens: int, now_ts: float
    ) -> tuple[list[tuple[str, str]], list[tuple[str, int | None]]]:
        candidates: list[tuple[int, int, str, str]] = []
        skipped: list[tuple[str, int | None]] = []
        for index, api_key in enumerate(self.config.keys):
            key_id = fingerprint_key(api_key)
            decision = self._quota_check(estimated_tokens=estimated_tokens, key_id=key_id, now_ts=now_ts)
            if decision.allowed:
                candidates.append((decision.snapshot.day_requests, index, api_key, key_id))
            else:
                skipped.append((decision.reason or "quota_blocked", decision.retry_after_s))
        # least-used key today first; stable by env order
        candidates.sort(key=lambda item: (item[0], item[1]))
        return [(api_key, key_id) for _, _, api_key, key_id in candidates], skipped

    def _no_candidate_result(
        self, *, model_name: str, skipped: list[tuple[str, int | None]]
    ) -> LlmResult:
        reasons = [reason for reason, _ in skipped]
        retries = [retry for _, retry in skipped if retry]
        status = "rate_limited" if reasons and all(reason == "cooldown" for reason in reasons) else "quota_blocked"
        reason = reasons[0] if reasons else "no_key"
        return LlmResult(
            ok=False,
            status=status,
            model=model_name,
            error=reason,
            retry_after_s=min(retries) if retries else None,
        )

    def _generate_with_key(
        self,
        *,
        api_key: str,
        key_id: str,
        model_name: str,
        body: dict[str, Any],
        kind: str,
        est: int,
    ) -> LlmResult:
        attempts = max(self.config.max_retries, 0) + 1
        last: LlmResult | None = None
        for attempt in range(attempts):
            decision, reservation_id = self._reserve(
                model_name=model_name,
                kind=kind,
                estimated_tokens=est,
                key_id=key_id,
            )
            if not decision.allowed:
                if last is not None:
                    return last
                return self._denied_result(
                    model_name=model_name, key_id=key_id, decision=decision
                )
            t0 = time.time()
            response, payload, transport_error = self._request_json(
                "POST",
                f"models/{model_name}:generateContent",
                api_key=api_key,
                json_body=body,
            )
            latency_ms = int((time.time() - t0) * 1000)

            if transport_error == "timeout":
                self.quota.record(
                    model=model_name, kind=kind, status="error",
                    prompt_tokens=0, output_tokens=0, total_tokens=est,
                    latency_ms=latency_ms, key_id=key_id,
                    reservation_id=reservation_id,
                )
                return LlmResult(
                    ok=False, status="timeout", model=model_name,
                    error="Request timeout", latency_ms=latency_ms, key_id=key_id,
                )
            if transport_error or response is None:
                self.quota.record(
                    model=model_name, kind=kind, status="error",
                    prompt_tokens=0, output_tokens=0, total_tokens=est,
                    latency_ms=latency_ms, key_id=key_id,
                    reservation_id=reservation_id,
                )
                return LlmResult(
                    ok=False,
                    status="http_error",
                    model=model_name,
                    error=transport_error or "No response object",
                    latency_ms=latency_ms,
                    key_id=key_id,
                )

            status_code = response.status_code
            if status_code == 200 and isinstance(payload, dict) and "__non_json__" not in payload:
                usage = payload.get("usageMetadata") or {}
                prompt_tokens = int(usage.get("promptTokenCount") or 0)
                output_tokens = int(usage.get("candidatesTokenCount") or 0)
                total_tokens = int(usage.get("totalTokenCount") or (prompt_tokens + output_tokens))
                text = self._extract_text(payload)
                self.quota.record(
                    model=model_name, kind=kind, status="ok",
                    prompt_tokens=prompt_tokens, output_tokens=output_tokens,
                    total_tokens=total_tokens, latency_ms=latency_ms, key_id=key_id,
                    reservation_id=reservation_id,
                )
                if not text:
                    return LlmResult(
                        ok=False, status="empty_response", model=model_name,
                        prompt_tokens=prompt_tokens, output_tokens=output_tokens,
                        total_tokens=total_tokens, latency_ms=latency_ms,
                        error="No text candidate returned", key_id=key_id, raw=payload,
                    )
                return LlmResult(
                    ok=True, status="ok", text=text, model=model_name,
                    prompt_tokens=prompt_tokens, output_tokens=output_tokens,
                    total_tokens=total_tokens, latency_ms=latency_ms,
                    key_id=key_id, raw=payload,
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

            cooldown_s: int | None = None
            if status == "rate_limited":
                cooldown_s = retry_after if retry_after else _COOLDOWN_RATE_LIMIT_S
                record_status = "rate_limited"
            elif status == "unauthorized":
                cooldown_s = _COOLDOWN_UNAUTHORIZED_S
                record_status = "unauthorized"
            else:
                record_status = "error"
            # on error we don't know real tokens; record conservative estimate so quota guard stays safe
            self.quota.record(
                model=model_name, kind=kind, status=record_status,
                prompt_tokens=0, output_tokens=0, total_tokens=est,
                latency_ms=latency_ms, key_id=key_id, retry_after_s=cooldown_s,
                reservation_id=reservation_id,
            )

            last = LlmResult(
                ok=False,
                status=status,
                model=model_name,
                latency_ms=latency_ms,
                retry_after_s=cooldown_s if cooldown_s is not None else retry_after,
                error=safe_err,
                key_id=key_id,
                raw=payload if isinstance(payload, dict) else {},
            )

            if status in {"rate_limited", "unauthorized"}:
                # key-specific: caller rotates to another key without sleeping
                return last
            should_retry = status == "server_error" and attempt < attempts - 1
            if not should_retry:
                return last
            wait_s = retry_after if (retry_after and retry_after <= 15) else min(2 * (attempt + 1), 5)
            future_check = self._quota_check(
                estimated_tokens=est, key_id=key_id, now_ts=time.time() + wait_s
            )
            if not future_check.allowed:
                return last
            time.sleep(wait_s)
        return last or LlmResult(ok=False, status="unknown_error", model=model_name, error="Unknown error", key_id=key_id)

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
        candidates, skipped = self._key_candidates(estimated_tokens=est, now_ts=time.time())
        if not candidates:
            return self._no_candidate_result(model_name=model_name, skipped=skipped)

        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self.config.temperature if temperature is None else float(temperature),
                "maxOutputTokens": max_out,
            },
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}

        tried: list[LlmResult] = []
        for api_key, key_id in candidates:
            result = self._generate_with_key(
                api_key=api_key, key_id=key_id, model_name=model_name,
                body=body, kind=kind, est=est,
            )
            if result.ok:
                return result
            tried.append(result)
            if _should_try_next_key(result):
                continue
            return result

        rate_limited = [r for r in tried if r.status == "rate_limited"]
        if rate_limited:
            return min(rate_limited, key=lambda r: r.retry_after_s or _COOLDOWN_RATE_LIMIT_S)
        return tried[-1] if tried else LlmResult(ok=False, status="unknown_error", model=model_name, error="Unknown error")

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
        candidates, skipped = self._key_candidates(estimated_tokens=50, now_ts=time.time())
        if not candidates:
            return self._no_candidate_result(model_name=model_name, skipped=skipped)

        tried: list[LlmResult] = []
        for api_key, key_id in candidates:
            decision, reservation_id = self._reserve(
                model_name=model_name,
                kind="models",
                estimated_tokens=50,
                key_id=key_id,
            )
            if not decision.allowed:
                tried.append(
                    self._denied_result(
                        model_name=model_name, key_id=key_id, decision=decision
                    )
                )
                continue
            t0 = time.time()
            response, payload, transport_error = self._request_json("GET", "models", api_key=api_key)
            latency_ms = int((time.time() - t0) * 1000)
            if transport_error == "timeout":
                self.quota.record(
                    model=model_name, kind="models", status="error",
                    total_tokens=50, latency_ms=latency_ms, key_id=key_id,
                    reservation_id=reservation_id,
                )
                tried.append(LlmResult(ok=False, status="timeout", error="Request timeout", latency_ms=latency_ms, key_id=key_id))
                continue
            if transport_error or response is None:
                self.quota.record(
                    model=model_name, kind="models", status="error",
                    total_tokens=50, latency_ms=latency_ms, key_id=key_id,
                    reservation_id=reservation_id,
                )
                tried.append(LlmResult(
                    ok=False, status="http_error",
                    error=transport_error or "No response object",
                    latency_ms=latency_ms, key_id=key_id,
                ))
                continue

            if response.status_code != 200 or not isinstance(payload, dict):
                status = "unauthorized" if response.status_code in (401, 403) else "http_error"
                if response.status_code == 429:
                    status = "rate_limited"
                elif 500 <= response.status_code < 600:
                    status = "server_error"
                cooldown_s: int | None = None
                record_status = "rate_limited" if status == "rate_limited" else "error"
                if status == "rate_limited":
                    cooldown_s = _extract_retry_after(response, payload) or _COOLDOWN_RATE_LIMIT_S
                elif status == "unauthorized":
                    cooldown_s = _COOLDOWN_UNAUTHORIZED_S
                    record_status = "unauthorized"
                self.quota.record(
                    model=model_name, kind="models", status=record_status,
                    total_tokens=50, latency_ms=latency_ms, key_id=key_id,
                    retry_after_s=cooldown_s, reservation_id=reservation_id,
                )
                result = LlmResult(
                    ok=False, status=status,
                    error=self._safe_error(response, payload, "Failed to list models"),
                    latency_ms=latency_ms, retry_after_s=cooldown_s,
                    key_id=key_id, raw=payload if isinstance(payload, dict) else {},
                )
                tried.append(result)
                if status in {"rate_limited", "unauthorized", "server_error"}:
                    continue
                return result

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
            self.quota.record(
                model=model_name, kind="models", status="ok",
                total_tokens=50, latency_ms=latency_ms, key_id=key_id,
                reservation_id=reservation_id,
            )
            return LlmResult(
                ok=True, status="ok", model=model_name,
                latency_ms=latency_ms, key_id=key_id,
                raw={"models": models, "count": len(models)},
            )

        rate_limited = [r for r in tried if r.status == "rate_limited"]
        if rate_limited:
            return min(rate_limited, key=lambda r: r.retry_after_s or _COOLDOWN_RATE_LIMIT_S)
        return tried[-1] if tried else LlmResult(ok=False, status="unknown_error", model=model_name, error="Unknown error")
