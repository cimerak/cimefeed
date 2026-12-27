from pathlib import Path

import pytest

from cime_feed.classifier import classify
from cime_feed.cli import load_domains
from cime_feed.collectors import Item

CONFIG = next(c for c in load_domains(Path(__file__).parents[2]) if c["domain"] == "frontend")


def item(title, **kwargs):
    return Item(title=title, url="https://x.test", source="s",
                published_at="2026-01-01T00:00:00Z", **kwargs)


@pytest.mark.parametrize(
    "title,expected",
    [
        ("Prototype Pollution gadget", "xss-dom"),
        ("V8 type confusion in Chrome", "browser-engine"),
        ("postMessage and cache poisoning", "auth-cors-csrf"),
        ("Next.js middleware flaw", "framework-npm"),
        ("Random domain news", None),  # whole words only: "domain" is not "DOM"
    ],
)
def test_routing(title, expected):
    assert classify(item(title), CONFIG) == expected


def test_cwe_outranks_keywords():
    assert classify(item("React issue", cwes=["CWE-352"]), CONFIG) == "auth-cors-csrf"


def test_trusted_items_are_never_dropped():
    assert classify(item("Novel research", trusted=True), CONFIG) == "framework-npm"


def test_feed_category_overrides_keywords():
    assert classify(item("Use after free in DOM", category="browser-engine"), CONFIG) == "browser-engine"
