import json
from datetime import date
from pathlib import Path

import pytest
import respx

from cime_feed import cli, storage

FEED = (Path(__file__).parent / "fixtures" / "feed.xml").read_bytes()
CONFIG = """
domain: {domain}
default_category: xss-dom
feeds: [{{name: F, url: "https://{domain}.test/"}}]
categories:
  - {{slug: xss-dom, keywords: [XSS]}}
  - {{slug: auth-cors-csrf, keywords: [CORS]}}
"""


def write_config(root, domain, extra=""):
    path = root / "config" / "domains" / f"{domain}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CONFIG.format(domain=domain) + extra)


@respx.mock
def test_run_stores_by_month_dedups_and_merges(tmp_path):
    write_config(tmp_path, "frontend")
    route = respx.get("https://frontend.test/").respond(content=FEED)
    month = tmp_path / "data" / "frontend" / "2026-12.jsonl"

    assert cli.run(tmp_path, limit=1) == 0
    assert [r["url"] for r in storage.read_month(month)] == [
        "https://Example.com/a/?utm_source=x#frag"
    ]

    assert cli.run(tmp_path) == 0  # the item skipped by the limit arrives now
    assert cli.run(tmp_path) == 0  # and nothing is duplicated
    assert [r["category"] for r in storage.read_month(month)] == ["xss-dom", "auth-cors-csrf"]

    # Same month, later run: merged rather than overwritten.
    route.respond(content=FEED.replace(b"/a/?", b"/a2/?"))
    cli.run(tmp_path)
    assert len(storage.read_month(month)) == 3


@respx.mock
def test_new_domain_needs_only_a_yaml_file(tmp_path):
    write_config(tmp_path, "web3")
    respx.get("https://web3.test/").respond(content=FEED)
    assert cli.run(tmp_path) == 0
    assert (tmp_path / "data" / "web3" / "2026-12.jsonl").exists()


@respx.mock
def test_total_failure_is_reported(tmp_path):
    write_config(tmp_path, "frontend")
    respx.get("https://frontend.test/").respond(503)
    assert cli.run(tmp_path) == 1


@respx.mock
def test_status_records_failed_sources(tmp_path):
    write_config(tmp_path, "frontend")
    write_config(tmp_path, "web3")
    respx.get("https://frontend.test/").respond(content=FEED)
    respx.get("https://web3.test/").respond(503)
    assert cli.run(tmp_path) == 0
    status = json.loads((tmp_path / "data" / "status.json").read_text())
    assert (status["sources"], status["failed"]) == (2, ["F"])
    assert status["last_run"].endswith("Z")


@pytest.mark.parametrize(
    "today,expected",
    [(date(2026, 12, 27), "2026-06"), (date(2027, 1, 1), "2026-07"), (date(2027, 7, 31), "2027-01")],
)
def test_cutoff_month(today, expected):
    assert storage.cutoff_month(today, 6) == expected


@respx.mock
def test_old_months_are_deleted_and_not_collected_again(tmp_path):
    write_config(tmp_path, "frontend", "keep_months: 0\n")
    old = b"Sat, 26 Dec 2020"
    respx.get("https://frontend.test/").respond(content=FEED.replace(b"Sat, 26 Dec 2026", old))
    stale = tmp_path / "data" / "frontend" / "2020-12.jsonl"
    stale.parent.mkdir(parents=True)
    stale.write_text("")
    assert cli.run(tmp_path) == 0
    assert list(stale.parent.iterdir()) == []
