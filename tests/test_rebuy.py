import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import wafer

from lib import rebuy

FEED = json.loads((Path(__file__).parent / "fixtures" / "rebuy_top_sellers.json").read_text())


@pytest.fixture(autouse=True)
def _reset_key(monkeypatch):
    monkeypatch.setattr(rebuy, "_api_key", None)


class FakeStore:
    def __init__(self, key="live-key"):
        self.key = key

    def fetch(self, url, timeout=None):
        if url == rebuy.SCRIPT_URL:
            return SimpleNamespace(status_code=200, text=f'{{"currencies":["CAD"],"api_key":"{self.key}"}}')
        if url == rebuy.FEED_URL.format(key=self.key):
            return SimpleNamespace(status_code=200, json=lambda: FEED)
        return SimpleNamespace(status_code=400, json=lambda: {"status": False, "errorCode": "invalid-api-key"})


def test_recorded_feed_yields_only_positive_counts_by_variant():
    assert rebuy.fetch_inventory(FakeStore()) == {
        31289962987604: 1903,
        41431625105598: 160,
        41431625171134: 159,
        41431625334974: 2,
    }


def test_rejected_key_is_reread_from_store_script(monkeypatch):
    monkeypatch.setattr(rebuy, "_api_key", "old-key")
    assert rebuy.fetch_inventory(FakeStore(key="new-key"))[31289962987604] == 1903


@pytest.mark.parametrize("fetch", [
    lambda url, timeout=None: (_ for _ in ()).throw(wafer.WaferError("down")),
    lambda url, timeout=None: SimpleNamespace(status_code=500, text="", json=dict),
    lambda url, timeout=None: SimpleNamespace(status_code=200, text='"api_key":"k"', json=lambda: {"data": None}),
])
def test_feed_failure_returns_no_counts(fetch):
    assert rebuy.fetch_inventory(SimpleNamespace(fetch=fetch)) == {}
