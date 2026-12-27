import json

import pytest

from cime_feed.state import SeenStore, canonicalize_url, url_hash


def test_canonicalize():
    url = "HTTPS://Example.COM/Path/?utm_source=a&ref=b&id=%2F1&UTM_Medium=c#top"
    assert canonicalize_url(url) == "https://example.com/Path?id=%2F1"


def test_variants_share_a_hash():
    assert url_hash("https://example.com/a/") == url_hash("https://EXAMPLE.com/a?utm_x=1#y")
    assert url_hash("https://example.com/a") != url_hash("https://example.com/A")


def test_store_is_sorted_and_persistent(tmp_path):
    path = tmp_path / ".seen_hashes.json"
    store = SeenStore(path)
    store.add("b")
    store.add("a")
    store.save()
    assert json.loads(path.read_text()) == ["a", "b"]
    assert "a" in SeenStore(path)


def test_corrupt_registry_is_not_silently_reset(tmp_path):
    path = tmp_path / ".seen_hashes.json"
    path.write_text("[")
    with pytest.raises(json.JSONDecodeError):
        SeenStore(path)
