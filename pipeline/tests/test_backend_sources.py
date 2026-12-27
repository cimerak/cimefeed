import yaml
from pathlib import Path

import respx

from cime_feed import cli
from cime_feed.collectors import ghsa, nvd, rss


def cve(number, **extra):
    return {"cve": {"id": number, "published": "2026-12-01T10:00:00.000",
                    "descriptions": [{"lang": "en", "value": "Heap overflow."}],
                    "weaknesses": [{"description": [{"value": "CWE-787"}]}],
                    "metrics": {"cvssMetricV31": [{"cvssData": {"baseSeverity": "HIGH"}}]},
                    **extra}}


@respx.mock
def test_nvd_skips_rejected_and_reports_failed_products(monkeypatch):
    monkeypatch.setattr(nvd.time, "sleep", lambda _: None)
    found = [cve("CVE-1"), cve("CVE-2", vulnStatus="Rejected")]
    respx.get(nvd.API, params={"virtualMatchString": "cpe:2.3:a:a:good"}).respond(
        json={"totalResults": 2, "vulnerabilities": found})
    respx.get(nvd.API, params={"virtualMatchString": "cpe:2.3:a:a:bad"}).respond(503)

    items, failed = nvd.collect({"products": ["a:good", "a:bad"]})

    assert failed == ["NVD a:bad"]
    assert [(i.title, i.tags, i.published_at) for i in items] == [
        ("CVE-1: Heap overflow.", ["CVE-1", "high", "good", "CWE-787"], "2026-12-01T10:00:00Z")]


@respx.mock
def test_ghsa_queries_each_ecosystem():
    route = respx.get(ghsa.API).respond(json=[])
    ghsa.collect([{"ecosystem": "pip", "packages": ["django"]},
                  {"ecosystem": "go", "packages": ["stdlib"]}])
    assert [dict(c.request.url.params)["ecosystem"] for c in route.calls] == ["pip", "go"]
    assert all("cwes" not in c.request.url.params for c in route.calls)


@respx.mock
def test_mailing_list_replies_are_skipped():
    entry = "<item><title>{}</title><link>https://l.test/{}</link></item>"
    body = entry.format("Bug in curl", 1) + entry.format("Re: Bug in curl", 2)
    respx.get("https://l.test/").respond(content=f'<rss version="2.0"><channel>{body}</channel></rss>')
    items, _ = rss.collect([{"name": "L", "url": "https://l.test/"}])
    assert [i.title for i in items] == ["Bug in curl"]


def test_priority_decides_which_domain_goes_first():
    root = Path(__file__).parents[2]
    assert [c["domain"] for c in cli.load_domains(root)] == ["supply-chain", "android", "frontend", "cloud-devops", "backend", "news"]


@respx.mock
def test_ghsa_malware_block_says_which_versions_are_bad():
    advisory = {
        "type": "malware", "html_url": "https://g.test/1", "published_at": "2026-12-01T00:00:00Z",
        "summary": "Malicious code in evil (npm)",
        "description": "## Source: scanner (abc123)\nSteals tokens.",
        "vulnerabilities": [{"package": {"ecosystem": "npm", "name": "evil"},
                             "vulnerable_version_range": "= 1.0.1"}],
    }
    route = respx.get(ghsa.API).respond(json=[advisory])

    [item] = ghsa.collect([{"type": "malware", "category": "malicious-package"}])

    assert dict(route.calls[0].request.url.params)["type"] == "malware"
    assert item.category == "malicious-package"
    assert item.text == "Bad versions: 1.0.1. Steals tokens."
    assert item.tags == ["evil", "npm"]


def test_feed_names_are_text():
    # Unquoted YAML such as 0xdf is read as a number.
    root = Path(__file__).resolve().parents[2] / "config" / "domains"
    for path in root.glob("*.yaml"):
        for feed in yaml.safe_load(path.read_text()).get("feeds") or []:
            assert isinstance(feed["name"], str), f"{path.name}: {feed['name']!r}"
