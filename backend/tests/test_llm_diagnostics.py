from __future__ import annotations

from agent.llm import diagnostics
from agent.llm.config import GeminiConfig, fingerprint_key
from agent.llm.quota import QuotaStore


class _FakeSnapshot:
    def as_dict(self) -> dict[str, object]:
        return {"day_requests": 1}


class _FakeResult:
    def as_dict(self) -> dict[str, object]:
        return {"ok": True, "status": "ok"}


class _FakeRouter:
    instances: list[str] = []

    def __init__(self, usage_db: str):
        self.instances.append(str(usage_db))

    def snapshot(self, **kwargs):  # pragma: no cover - simple fake
        return _FakeSnapshot()


class _FakeClient:
    def __init__(self, *, config, quota):
        self.config = config
        self.quota = quota

    def ping(self):
        return _FakeResult()

    def list_models(self):
        return _FakeResult()


def test_diagnostics_use_context_aware_quota_router(monkeypatch):
    _FakeRouter.instances.clear()
    monkeypatch.setattr(diagnostics, "QuotaStoreRouter", _FakeRouter)
    monkeypatch.setattr(diagnostics, "GeminiClient", _FakeClient)
    config = GeminiConfig()

    ping = diagnostics.run_ping(config)
    models = diagnostics.run_list_models(config)

    assert ping["result"]["ok"] is True
    assert models["result"]["ok"] is True
    assert _FakeRouter.instances == [config.usage_db, config.usage_db]


def test_status_report_lists_keys_without_leaking_secrets(tmp_path):
    cfg = GeminiConfig(
        enabled=True,
        api_keys=("secret-one", "secret-two"),
        usage_db=str(tmp_path / "usage.db"),
    )
    store = QuotaStore(cfg.usage_db)
    store.record(model=cfg.model, kind="ping", status="ok", total_tokens=4, key_id=fingerprint_key("secret-one"))

    report = diagnostics.status_report(cfg)
    assert [item["id"] for item in report["keys"]] == list(cfg.key_ids)
    assert report["keys"][0]["usage"]["day_requests"] == 1
    assert report["keys"][1]["usage"]["day_requests"] == 0
    rendered = str(report)
    assert "secret-one" not in rendered
    assert "secret-two" not in rendered
