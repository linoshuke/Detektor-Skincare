from __future__ import annotations

from agent.tools.obf import OBFClient


def test_get_by_barcode_rejects_invalid_characters():
    client = OBFClient(base_url="https://obf.test")
    result = client.get_by_barcode("../bad")
    assert result is None
    assert client.last_error == "invalid barcode"
