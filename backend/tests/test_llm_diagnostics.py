from __future__ import annotations

from agent.llm import diagnostics
from agent.llm.config import GeminiConfig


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
