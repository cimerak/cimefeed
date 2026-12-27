"""Collectors and the item type they share."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

USER_AGENT = "cime-feed/0.1"
TIMEOUT = httpx.Timeout(15.0, connect=10.0)
SUMMARY_LIMIT = 320


@dataclass
class Item:
    title: str
    url: str
    source: str
    published_at: str  # ISO 8601, UTC
    text: str = ""  # plain text used for classification and the summary
    cwes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    trusted: bool = False
    category: str | None = None  # fixed by the source, overrides routing

    @property
    def summary(self) -> str:
        if len(self.text) <= SUMMARY_LIMIT:
            return self.text
        return self.text[: SUMMARY_LIMIT - 1].rstrip() + "…"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1
        self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def strip_html(value: str) -> str:
    parser = _Text()
    parser.feed(value or "")
    parser.close()
    return " ".join("".join(parser.parts).split())


def is_web_url(url: str) -> bool:
    """Feed links are untrusted: anything like javascript: or data: is rejected."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme.lower() in ("http", "https") and bool(parts.netloc)


def iso_utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
