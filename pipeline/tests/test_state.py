from cime_feed.state import canonicalize_url, url_hash


def test_canonicalize():
    url = "HTTPS://Example.COM/Path/?utm_source=a&ref=b&id=%2F1&UTM_Medium=c#top"
    assert canonicalize_url(url) == "https://example.com/Path?id=%2F1"


def test_variants_share_a_hash():
    assert url_hash("https://example.com/a/") == url_hash("https://EXAMPLE.com/a?utm_x=1#y")
    assert url_hash("https://example.com/a") != url_hash("https://example.com/A")
