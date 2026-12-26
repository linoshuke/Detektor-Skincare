from __future__ import annotations

from agent.llm.config import GeminiConfig


def test_config_defaults_disabled():
    cfg = GeminiConfig.from_env({})
    assert cfg.enabled is False
    assert cfg.api_key == ""
    assert cfg.model == "gemini-3.5-flash-lite"
    assert cfg.rpm == 10
    assert cfg.tpd == 2_000_000
    assert cfg.is_valid is True
    ok, reason = cfg.availability()
    assert ok is False
    assert reason == "disabled"


def test_config_enabled_requires_key():
    cfg = GeminiConfig.from_env({"GEMINI_ENABLED": "1"})
    ok, reason = cfg.availability()
    assert ok is False
    assert reason == "no_key"
    assert cfg.key_state == "missing"


def test_config_parses_values_and_masks_key():
    cfg = GeminiConfig.from_env(
        {
            "GEMINI_ENABLED": "true",
            "GEMINI_API_KEY": "super-secret-key",
            "GEMINI_MODEL": "gemini-2.5-flash-lite",
            "GEMINI_RPM": "5",
            "GEMINI_TPM": "1000",
            "GEMINI_RPD": "20",
            "GEMINI_TPD": "2000",
            "GEMINI_TIMEOUT_S": "12.5",
        }
    )
    assert cfg.enabled is True
    assert cfg.has_key is True
    assert cfg.key_state == "set (hidden)"
    assert cfg.model == "gemini-2.5-flash-lite"
    assert cfg.rpm == 5
    assert cfg.timeout_s == 12.5
    masked = cfg.masked_dict()
    assert masked["api_key"] == "set (hidden)"
    assert "super-secret-key" not in repr(cfg)
    assert "super-secret-key" not in str(masked)


def test_config_collects_extra_keys_in_order_and_masks_them():
    cfg = GeminiConfig.from_env(
        {
            "GEMINI_ENABLED": "1",
            "GEMINI_API_KEY": "key-one-secret",
            "GEMINI_API_KEY3": "key-three-secret",
            "GEMINI_API_KEY2": "key-two-secret",
            "GEMINI_API_KEY4": "key-two-secret",
        }
    )
    assert cfg.keys == ("key-one-secret", "key-two-secret", "key-three-secret")
    assert cfg.api_key == "key-one-secret"
    assert cfg.has_key is True
    assert len(cfg.key_ids) == 3
    assert len(set(cfg.key_ids)) == 3
    masked = cfg.masked_dict()
    assert masked["api_key"] == "set (hidden)"
    assert masked["api_key_count"] == 3
    assert len(masked["api_keys"]) == 3
    rendered = repr(cfg) + str(masked)
    for secret in ("key-one-secret", "key-two-secret", "key-three-secret"):
        assert secret not in rendered


def test_config_invalid_values_reported_safely():
    cfg = GeminiConfig.from_env(
        {
            "GEMINI_ENABLED": "maybe",
            "GEMINI_RPM": "-1",
            "GEMINI_TIMEOUT_S": "nope",
            "GEMINI_BASE_URL": "ftp://bad",
        }
    )
    assert cfg.is_valid is False
    joined = " | ".join(cfg.errors)
    assert "GEMINI_ENABLED" in joined
    assert "GEMINI_RPM" in joined
    assert "GEMINI_TIMEOUT_S" in joined
    assert "GEMINI_BASE_URL" in joined
    ok, reason = cfg.availability()
    assert ok is False
    assert "GEMINI_ENABLED" in (reason or "")
