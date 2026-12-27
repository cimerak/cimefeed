import json
import shutil
from pathlib import Path

import respx

from cime_feed import cli

FEED = (Path(__file__).parent / "fixtures" / "feed.xml").read_bytes()
CONFIG = """
domain: {domain}
default_category: xss-dom
feeds: [{{name: F, url: "https://{domain}.test/"}}]
categories:
  - {{slug: xss-dom, keywords: [XSS]}}
  - {{slug: auth-cors-csrf, keywords: [CORS]}}
"""


def load(path):
    return json.loads(path.read_text())


def write_config(root, domain):
    path = root / "config" / "domains" / f"{domain}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CONFIG.format(domain=domain))


@respx.mock
def test_run_partitions_dedups_and_merges(tmp_path):
    write_config(tmp_path, "frontend")
    route = respx.get("https://frontend.test/").respond(content=FEED)
    data = tmp_path / "data"
    day = data / "frontend" / "2026-12-26"

    assert cli.run(tmp_path, limit=1) == 0
    assert [r["url"] for r in load(data / "index.json")] == [
        "https://Example.com/a/?utm_source=x#frag"
    ]

    assert cli.run(tmp_path) == 0  # the item skipped by the limit arrives now
    assert cli.run(tmp_path) == 0  # and nothing is duplicated
    index = load(data / "index.json")
    assert [r["category"] for r in index] == ["xss-dom", "auth-cors-csrf"]
    assert index == sorted(index, key=lambda r: r["published_at"], reverse=True)
    assert len(load(data / ".seen_hashes.json")) == 2
    assert len(load(day / "xss-dom.json")) == 1

    # Same day and category, later run: merged rather than overwritten.
    route.respond(content=FEED.replace(b"/a/?", b"/a2/?"))
    cli.run(tmp_path)
    assert len(load(day / "xss-dom.json")) == 2


@respx.mock
def test_new_domain_needs_only_a_yaml_file(tmp_path):
    write_config(tmp_path, "web3")
    respx.get("https://web3.test/").respond(content=FEED)
    assert cli.run(tmp_path) == 0
    assert (tmp_path / "data" / "web3" / "2026-12-26" / "xss-dom.json").exists()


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
    status = load(tmp_path / "data" / "status.json")
    assert (status["sources"], status["failed"]) == (2, ["F"])
    assert status["last_run"].endswith("Z")
