from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from typing import Any, Mapping

_DEFAULT_MODEL = "gemini-3.5-flash-lite"
_DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
_DEFAULT_USAGE_DB = "data/cache/llm_usage.db"
_KEY_ENV_RE = re.compile(r"^GEMINI_API_KEY(\d*)$")


def fingerprint_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]


def _collect_api_keys(source: Mapping[str, str]) -> tuple[str, ...]:
    found: list[tuple[int, str]] = []
    for name, raw in source.items():
        match = _KEY_ENV_RE.fullmatch(name)
        if not match or not isinstance(raw, str):
            continue
        key = raw.strip()
        if not key:
            continue
        index = int(match.group(1)) if match.group(1) else 1
        found.append((index, key))
    found.sort(key=lambda item: item[0])
    keys: list[str] = []
    for _, key in found:
        if key not in keys:
            keys.append(key)
    return tuple(keys)


def _parse_bool(name: str, raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean (0/1/true/false), got: {raw!r}")


def _parse_int(name: str, raw: str | None, default: int, *, minimum: int = 0) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got: {raw!r}") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got: {value}")
    return value


def _parse_float(name: str, raw: str | None, default: float, *, minimum: float = 0.0) -> float:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be a number, got: {raw!r}") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got: {value}")
    return value


@dataclass(frozen=True)
class GeminiConfig:
    enabled: bool = False
    api_key: str = ""
    api_keys: tuple[str, ...] = ()
    model: str = _DEFAULT_MODEL
    base_url: str = _DEFAULT_BASE_URL
    rpm: int = 10
    tpm: int = 200_000
    rpd: int = 200
    tpd: int = 2_000_000
    max_output_tokens: int = 512
    temperature: float = 0.2
    timeout_s: float = 30.0
    max_retries: int = 1
    usage_db: str = _DEFAULT_USAGE_DB
    _errors: tuple[str, ...] = field(default_factory=tuple, repr=False, compare=False)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "GeminiConfig":
        source = os.environ if env is None else env
        errors: list[str] = []
        values: dict[str, Any] = {}

        def read(name: str, parser, default, **kwargs):
            try:
                values[name.lower()] = parser(name, source.get(name), default, **kwargs)
            except ValueError as exc:
                errors.append(str(exc))
                values[name.lower()] = default

        read("GEMINI_ENABLED", _parse_bool, False)
        read("GEMINI_RPM", _parse_int, 10)
        read("GEMINI_TPM", _parse_int, 200_000)
        read("GEMINI_RPD", _parse_int, 200)
        read("GEMINI_TPD", _parse_int, 2_000_000)
        read("GEMINI_MAX_OUTPUT_TOKENS", _parse_int, 512, minimum=1)
        read("GEMINI_TEMPERATURE", _parse_float, 0.2)
        read("GEMINI_TIMEOUT_S", _parse_float, 30.0, minimum=0.1)
        read("GEMINI_MAX_RETRIES", _parse_int, 1)

        api_keys = _collect_api_keys(source)
        api_key = api_keys[0] if api_keys else ""
        model = (source.get("GEMINI_MODEL") or _DEFAULT_MODEL).strip() or _DEFAULT_MODEL
        base_url = (source.get("GEMINI_BASE_URL") or _DEFAULT_BASE_URL).strip().rstrip("/")
        usage_db = (source.get("GEMINI_USAGE_DB") or _DEFAULT_USAGE_DB).strip() or _DEFAULT_USAGE_DB

        if not base_url.startswith("http://") and not base_url.startswith("https://"):
            errors.append("GEMINI_BASE_URL must start with http:// or https://")
            base_url = _DEFAULT_BASE_URL

        return cls(
            enabled=values["gemini_enabled"],
            api_key=api_key,
            api_keys=api_keys,
            model=model,
            base_url=base_url,
            rpm=values["gemini_rpm"],
            tpm=values["gemini_tpm"],
            rpd=values["gemini_rpd"],
            tpd=values["gemini_tpd"],
            max_output_tokens=values["gemini_max_output_tokens"],
            temperature=values["gemini_temperature"],
            timeout_s=values["gemini_timeout_s"],
            max_retries=values["gemini_max_retries"],
            usage_db=usage_db,
            _errors=tuple(errors),
        )

    @property
    def errors(self) -> tuple[str, ...]:
        return self._errors

    @property
    def is_valid(self) -> bool:
        return not self._errors

    @property
    def keys(self) -> tuple[str, ...]:
        if self.api_keys:
            return self.api_keys
        return (self.api_key,) if self.api_key else ()

    @property
    def has_key(self) -> bool:
        return bool(self.keys)

    @property
    def key_state(self) -> str:
        return "set (hidden)" if self.has_key else "missing"

    @property
    def key_ids(self) -> tuple[str, ...]:
        return tuple(fingerprint_key(key) for key in self.keys)

    def availability(self) -> tuple[bool, str | None]:
        if not self.is_valid:
            return False, "; ".join(self._errors)
        if not self.enabled:
            return False, "disabled"
        if not self.has_key:
            return False, "no_key"
        return True, None

    def masked_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "api_key": self.key_state,
            "api_key_count": len(self.keys),
            "api_keys": [{"id": kid, "state": "set (hidden)"} for kid in self.key_ids],
            "model": self.model,
            "base_url": self.base_url,
            "rpm": self.rpm,
            "tpm": self.tpm,
            "rpd": self.rpd,
            "tpd": self.tpd,
            "max_output_tokens": self.max_output_tokens,
            "temperature": self.temperature,
            "timeout_s": self.timeout_s,
            "max_retries": self.max_retries,
            "usage_db": self.usage_db,
            "valid": self.is_valid,
            "errors": list(self._errors),
        }

    def __repr__(self) -> str:  # pragma: no cover - simple guard
        return (
            "GeminiConfig("
            f"enabled={self.enabled!r}, api_key={self.key_state!r}, "
            f"api_keys={len(self.keys)!r}, "
            f"model={self.model!r}, base_url={self.base_url!r}, "
            f"rpm={self.rpm!r}, tpm={self.tpm!r}, rpd={self.rpd!r}, tpd={self.tpd!r})"
        )
