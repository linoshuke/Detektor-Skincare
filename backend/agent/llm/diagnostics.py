from __future__ import annotations

import time
from typing import Any

from dotenv import load_dotenv

from agent.llm.client import GeminiClient
from agent.llm.config import GeminiConfig
from agent.llm.quota import QuotaStoreRouter


def load_config() -> GeminiConfig:
    # Load .env for CLI diagnostics; safe to call multiple times.
    load_dotenv()
    return GeminiConfig.from_env()


def status_report(config: GeminiConfig | None = None) -> dict[str, Any]:
    config = config or load_config()
    store = QuotaStoreRouter(config.usage_db)
    now = time.time()
    snap = store.snapshot(rpm=config.rpm, tpm=config.tpm, rpd=config.rpd, tpd=config.tpd)
    keys_info: list[dict[str, Any]] = []
    for index, key_id in enumerate(config.key_ids):
        key_snap = store.snapshot(
            now_ts=now,
            rpm=config.rpm,
            tpm=config.tpm,
            rpd=config.rpd,
            tpd=config.tpd,
            key_id=key_id,
        )
        keys_info.append({
            "index": index + 1,
            "id": key_id,
            "usage": key_snap.as_dict(),
            "cooldown_remaining_s": max(int(key_snap.cooldown_until - now), 0),
        })
    availability, reason = config.availability()
    return {
        "config": config.masked_dict(),
        "available": availability,
        "availability_reason": reason,
        "usage": snap.as_dict(),
        "keys": keys_info,
        "notes": [
            "Local quota guard is conservative and per key; it does not see usage from AI Studio or other apps using the same project key.",
            "Gemini free-tier limits are per project and can change; confirm actual limits in AI Studio rate-limit page. Rotation only adds quota when keys belong to different projects.",
        ],
    }


def print_status(report: dict[str, Any]) -> None:
    cfg = report["config"]
    usage = report["usage"]
    print("Gemini LLM")
    print(f"  Enabled: {cfg['enabled']}")
    print(f"  Key: {cfg['api_key']} ({cfg.get('api_key_count', 0)} key)")
    for key_info in report.get("keys", []):
        key_usage = key_info.get("usage", {})
        cooldown = key_info.get("cooldown_remaining_s", 0)
        print(
            f"    - {key_info.get('id')}: today={key_usage.get('day_requests', 0)} req"
            f" / {key_usage.get('day_tokens', 0)} tokens"
            + (f", cooldown={cooldown}s" if cooldown else "")
        )
    print(f"  Model: {cfg['model']}")
    print(f"  Base URL: {cfg['base_url']}")
    print(f"  Available: {report['available']}" + (f" ({report['availability_reason']})" if report.get("availability_reason") else ""))
    print(
        "  Limits (local guard): "
        f"RPM={cfg['rpm']} TPM={cfg['tpm']} RPD={cfg['rpd']} TPD={cfg['tpd']}"
    )
    print(
        "  Used last minute: "
        f"{usage['minute_requests']} req / {usage['minute_tokens']} tokens"
    )
    print(
        f"  Used today ({usage['day']}, Pacific): "
        f"{usage['day_requests']} req / {usage['day_tokens']} tokens"
    )
    rem_req = usage.get("remaining_requests_today")
    rem_tok = usage.get("remaining_tokens_today")
    print(
        "  Remaining today: "
        f"{rem_req if rem_req is not None else 'unlimited'} req / "
        f"{rem_tok if rem_tok is not None else 'unlimited'} tokens"
    )
    if cfg.get("errors"):
        print("  Config errors:")
        for err in cfg["errors"]:
            print(f"    - {err}")
    print("  Notes:")
    for note in report.get("notes", []):
        print(f"    - {note}")


def run_ping(config: GeminiConfig | None = None) -> dict[str, Any]:
    config = config or load_config()
    store = QuotaStoreRouter(config.usage_db)
    client = GeminiClient(config=config, quota=store)
    result = client.ping()
    snap = store.snapshot(rpm=config.rpm, tpm=config.tpm, rpd=config.rpd, tpd=config.tpd)
    return {"result": result.as_dict(), "usage": snap.as_dict()}


def run_list_models(config: GeminiConfig | None = None) -> dict[str, Any]:
    config = config or load_config()
    store = QuotaStoreRouter(config.usage_db)
    client = GeminiClient(config=config, quota=store)
    result = client.list_models()
    snap = store.snapshot(rpm=config.rpm, tpm=config.tpm, rpd=config.rpd, tpd=config.tpd)
    return {"result": result.as_dict(), "usage": snap.as_dict()}
