"""Mozilla Foundation Security Advisories, read from Mozilla's public repository."""

import re
from datetime import datetime, timezone

import httpx
import yaml

from . import TIMEOUT, Item, iso_utc, strip_html
from .ghsa import get

REPO = "https://api.github.com/repos/mozilla/foundation-security-advisories/contents/announce"


def collect(config: dict) -> list[Item]:
    latest = config.get("latest", 15)
    year = datetime.now(timezone.utc).year
    with httpx.Client(timeout=TIMEOUT) as client:
        files: list[dict] = []
        for y in (year, year - 1):  # the previous year covers early January
            try:
                listing = get(client, f"{REPO}/{y}").json()
            except httpx.HTTPStatusError as error:
                if y == year and error.response.status_code == 404:
                    continue  # no advisory published yet this year
                raise
            listing = [f for f in listing if f["name"].endswith(".yml")]
            files += sorted(listing, key=lambda f: _number(f["name"]), reverse=True)
            if len(files) >= latest:
                break
        items = []
        for file in files[:latest]:
            response = client.get(file["download_url"])
            response.raise_for_status()
            if item := parse(file["name"], response.text):
                items.append(item)
    return items


def _number(name: str) -> int:
    match = re.search(r"-(\d+)\.", name)
    return int(match.group(1)) if match else 0


def parse(name: str, source: str) -> Item | None:
    advisory = yaml.safe_load(source)
    if not any(str(p).startswith("Firefox") for p in advisory.get("fixed_in", [])):
        return None
    announced = datetime.strptime(str(advisory["announced"]), "%B %d, %Y")
    bugs = advisory.get("advisories") or {}
    return Item(
        title=strip_html(advisory["title"]),
        url=f"https://www.mozilla.org/en-US/security/advisories/{name.removesuffix('.yml')}/",
        source="Mozilla Advisory",
        published_at=iso_utc(announced.replace(tzinfo=timezone.utc)),
        text="; ".join(f"{cve}: {strip_html(b.get('title', ''))}" for cve, b in bugs.items()),
        tags=[t for t in [advisory.get("impact"), *bugs] if t][:8],
        trusted=True,
        category="browser-engine",
    )
