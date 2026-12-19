import httpx
from agent.tools.obf import OBFClient

def _no_cache(monkeypatch):
    monkeypatch.setattr("agent.tools.obf.cache_get", lambda *a, **k: None)
    monkeypatch.setattr("agent.tools.obf.cache_set", lambda *a, **k: {"from_cache": False, "fetched_at": None, "cache_age_s": 0})

def test_obf_search_respects_zero_remaining_budget(monkeypatch):
    _no_cache(monkeypatch)
    calls = []
    def handler(request):
        calls.append(1)
        return httpx.Response(200, json={"products": [{"code":"1","product_name":"X","brands":"Y"}]})

    c = OBFClient(base_url='https://obf.test', retries=0, transport=httpx.MockTransport(handler), request_budget_s=5)
    ticks = iter([100.0, 106.0])  # start, then budget check before first variant
    monkeypatch.setattr('agent.tools.obf.time.monotonic', lambda: next(ticks))
    res = c.search('wardah uv shield')
    assert res == []
    assert c.last_error == 'request budget exceeded'
    assert calls == []

def test_obf_search_caps_variants_when_budget_active(monkeypatch):
    _no_cache(monkeypatch)
    calls = []
    def handler(request):
        calls.append(request.url.params.get('search_terms'))
        return httpx.Response(200, json={"products": []})

    c = OBFClient(base_url='https://obf.test', retries=0, transport=httpx.MockTransport(handler), request_budget_s=10)
    monkeypatch.setattr('agent.tools.obf.time.monotonic', lambda: 100.0)
    res = c.search('wardah uv shield aqua fresh essence')
    assert res == []
    assert len(calls) == 4
    assert calls[0] == 'wardah uv shield aqua fresh essence'

def test_obf_search_no_cap_without_budget(monkeypatch):
    _no_cache(monkeypatch)
    calls = []
    def handler(request):
        calls.append(request.url.params.get('search_terms'))
        return httpx.Response(200, json={"products": []})
    c = OBFClient(base_url='https://obf.test', retries=0, transport=httpx.MockTransport(handler), request_budget_s=0)
    monkeypatch.setattr('agent.tools.obf.time.monotonic', lambda: 100.0)
    res = c.search('wardah uv shield aqua fresh essence')
    assert res == []
    assert len(calls) > 4
