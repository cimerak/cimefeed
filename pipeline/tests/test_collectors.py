import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import respx

from cime_feed.collectors import asb, ghsa, iso_utc, kev, mfsa, rss, strip_html

FEED = (Path(__file__).parent / "fixtures" / "feed.xml").read_bytes()


@respx.mock
def test_broken_feeds_are_isolated():
    respx.get("https://ok.test/").respond(content=FEED)
    respx.get("https://html.test/").respond(content=b"<html><body>nope")
    respx.get("https://down.test/").mock(side_effect=httpx.ConnectTimeout("slow"))
    respx.get("https://error.test/").respond(500)
    feeds = [{"name": n, "url": f"https://{n}.test/"} for n in ("html", "down", "error", "ok")]
    items, failed = rss.collect(feeds)
    assert failed == ["html", "down", "error"]
    assert [i.title for i in items] == [
        "DOM XSS through innerHTML",
        "CORS misconfiguration and CSRF",
        "Company picnic",
    ]  # the javascript: link is rejected
    assert items[0].text == "A DOMPurify bypass."


@respx.mock
def test_require_any():
    respx.get("https://ok.test/").respond(content=FEED)
    items, _ = rss.collect([{"name": "ok", "url": "https://ok.test/", "require_any": ["CSRF"]}])
    assert [i.url for i in items] == ["https://example.com/b"]


def test_summary_is_stripped_and_capped():
    assert strip_html("<p>a&amp;b</p><style>x{}</style>") == "a&b"
    item = ghsa._to_item(
        {"html_url": "https://g.test/1", "published_at": "2026-12-01T00:00:00Z",
         "summary": "s", "description": "word " * 200}
    )
    assert len(item.summary) <= 320


@respx.mock
def test_ghsa_bad_token_falls_back(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "bad")
    advisory = {
        "html_url": "https://github.com/advisories/GHSA-x",
        "published_at": "2026-12-01T00:00:00Z",
        "summary": "XSS in <Widget>",
        "description": "### Impact\nbad",
        "severity": "high",
        "cwes": [{"cwe_id": "CWE-79"}],
        "vulnerabilities": [{"package": {"name": "widget"}}],
    }
    route = respx.get(ghsa.API).mock(
        side_effect=[
            httpx.Response(401),
            httpx.Response(200, json=[advisory, {**advisory, "html_url": "https://g.test/w", "withdrawn_at": "x"}]),
        ]
    )
    items = ghsa.collect({"ecosystem": "npm", "cwes": ["CWE-79", "CWE-352"]})
    assert route.calls.last.request.url.params["cwes"] == "79,352"
    assert "authorization" not in route.calls.last.request.headers
    assert [(i.title, i.text, i.tags) for i in items] == [
        ("XSS in <Widget>", "Impact bad", ["high", "CWE-79", "widget"])
    ]


@respx.mock
def test_ghsa_runs_every_query_follows_pages_and_dedups():
    def advisory(n):
        return {"html_url": f"https://g.test/{n}", "published_at": "2026-12-01T00:00:00Z"}

    respx.get(ghsa.API).mock(
        side_effect=[
            httpx.Response(200, json=[advisory(1)],
                           headers={"Link": '<https://api.github.com/advisories?p=2>; rel="next"'}),
            httpx.Response(200, json=[advisory(2)]),
            httpx.Response(200, json=[advisory(1), advisory(3)]),
        ]
    )
    config = {"ecosystem": "npm", "cwes": ["CWE-79"], "packages": ["next"], "max_pages": 2}
    assert len(ghsa.collect(config)) == 3


@respx.mock
def test_kev_keeps_only_matching_products():
    def entry(cve, vendor, product):
        return {"cveID": cve, "vendorProject": vendor, "product": product,
                "vulnerabilityName": "bug", "dateAdded": "2026-12-01", "shortDescription": "d"}

    respx.get(kev.URL).respond(json={"vulnerabilities": [
        entry("CVE-1", "Google", "Chromium V8"), entry("CVE-2", "Acme", "Router")]})
    items = kev.collect({"match": ["chromium"]})
    assert [(i.url, i.tags[0]) for i in items] == [
        ("https://nvd.nist.gov/vuln/detail/CVE-1", "actively-exploited")]


def test_mfsa_parses_firefox_advisories_only():
    source = """
announced: December 1, 2026
impact: high
fixed_in: [Firefox 162]
title: Security Vulnerabilities fixed in Firefox 162
advisories:
  CVE-2026-1: {title: Use-after-free in DOM}
"""
    item = mfsa.parse("mfsa2026-09.yml", source)
    assert item.url == "https://www.mozilla.org/en-US/security/advisories/mfsa2026-09/"
    assert item.published_at == "2026-12-01T00:00:00Z"
    assert item.text == "CVE-2026-1: Use-after-free in DOM"
    assert mfsa.parse("mfsa2026-10.yml", source.replace("Firefox 162", "Thunderbird 1")) is None


@respx.mock
def test_future_dates_are_capped_at_now():
    respx.get("https://future.test/").respond(
        content=b'<rss version="2.0"><channel><item><title>Early</title>'
        b"<link>https://future.test/a</link>"
        b"<pubDate>Fri, 01 Jan 2100 00:00:00 GMT</pubDate></item></channel></rss>"
    )
    items, _ = rss.collect([{"name": "f", "url": "https://future.test/"}])
    assert items[0].published_at < "2100"


@respx.mock
def test_asb_reads_recent_bulletin_entries():
    def entry(ident, published, types, **extra):
        specific = {"severity": "High", "types": types}
        return {
            "id": ident,
            "published": published,
            "aliases": ["A-1", "CVE-2026-1"],
            "details": "A possible\nbypass.",
            "affected": [{"package": {"name": "platform/frameworks/base"}, "ecosystem_specific": specific}],
            **extra,
        }

    now = iso_utc(datetime.now(timezone.utc))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for record in (
            entry("ASB-A-1", now, ["DoS", "EoP"]),
            entry("ASB-A-2", "2019-01-01T00:00:00Z", ["RCE"]),
            entry("ASB-A-3", now, ["RCE"], withdrawn=now),
        ):
            archive.writestr(f"{record['id']}.json", json.dumps(record))
    respx.get(asb.URL).respond(content=buffer.getvalue())

    [item] = asb.collect({})
    assert item.title == "CVE-2026-1: High privilege escalation in platform/frameworks/base"
    assert item.category == "privilege-escalation"
    assert item.url == "https://osv.dev/vulnerability/ASB-A-1"
    assert item.summary == "A possible bypass."
