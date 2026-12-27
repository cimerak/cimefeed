"""RSS/Atom collector. One broken feed never affects the others."""

import calendar
import logging
import re
from datetime import datetime, timezone

import feedparser
import httpx

from . import TIMEOUT, USER_AGENT, Item, is_web_url, iso_utc, strip_html

log = logging.getLogger(__name__)


def collect(feeds: list[dict], client: httpx.Client | None = None) -> tuple[list[Item], list[str]]:
    """Return (items, names of failed feeds)."""
    items: list[Item] = []
    failed: list[str] = []
    owned = client is None
    client = client or httpx.Client(timeout=TIMEOUT)
    try:
        for feed in feeds:
            try:
                items.extend(_collect_one(feed, client))
            except Exception as error:  # deliberate per-feed isolation
                log.warning("feed %s failed: %s", feed.get("name"), error)
                failed.append(feed.get("name", "?"))
    finally:
        if owned:
            client.close()
    return items, failed


def _collect_one(feed: dict, client: httpx.Client) -> list[Item]:
    response = client.get(feed["url"], headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    if not parsed.entries and (parsed.bozo or not parsed.version):
        raise ValueError("response is not a readable RSS/Atom feed")

    required = feed.get("require_any")
    items = []
    for entry in parsed.entries:
        url = entry.get("link", "")
        title = _title(entry)
        # "Re:" entries are mailing list replies, not new reports.
        if not title or title.startswith("Re:") or not is_web_url(url):
            continue
        body = (entry.get("content") or [{}])[0].get("value") or entry.get("summary", "")
        text = strip_html(body)
        # A title that is only an ID says nothing: add the start of the text.
        if text and re.fullmatch(r"CVE-\d+-\d+", title):
            title = f"{title}: {text[:110].rstrip()}"
        if required and not any(
            re.search(rf"(?<!\w){re.escape(word)}", f"{title} {text}", re.IGNORECASE)
            for word in required
        ):
            continue
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        # A date in the future would pin an entry to the top of the site.
        now = datetime.now(timezone.utc)
        moment = min(datetime.fromtimestamp(calendar.timegm(stamp), timezone.utc), now) if stamp else now
        items.append(
            Item(
                title=title,
                url=url,
                source=feed["name"],
                published_at=iso_utc(moment),
                text=text,
                tags=[t.term for t in entry.get("tags", []) if t.get("term")][:8],
                trusted=bool(feed.get("trusted")),
                category=feed.get("category"),
            )
        )
    return items


def _title(entry) -> str:
    # Plain-text titles such as "XSS via <script>" must keep their markup.
    raw = entry.get("title", "")
    if (entry.get("title_detail") or {}).get("type") == "text/html":
        return strip_html(raw)
    return " ".join(raw.split())
