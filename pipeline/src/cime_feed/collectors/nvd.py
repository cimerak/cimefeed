"""NIST National Vulnerability Database, watched by product (for C/C++ libraries)."""

import logging
import os
import time
from datetime import datetime, timezone

import httpx

from . import USER_AGENT, Item, iso_utc

log = logging.getLogger(__name__)
API = "https://services.nvd.nist.gov/rest/json/cves/2.0"
TIMEOUT = httpx.Timeout(60.0, connect=10.0)  # large products answer slowly
PAUSE = 6.5  # seconds; NVD allows 5 requests per 30 seconds without a key
ATTEMPTS = 3


def collect(config: dict) -> tuple[list[Item], list[str]]:
    """Return (items, names of failed products)."""
    key = os.environ.get("NVD_API_KEY")
    headers = {"User-Agent": USER_AGENT} | ({"apiKey": key} if key else {})
    items: dict[str, Item] = {}
    failed: list[str] = []
    with httpx.Client(timeout=TIMEOUT, headers=headers) as client:
        for index, product in enumerate(config["products"]):
            if index:
                time.sleep(PAUSE)
            try:
                for entry in _fetch(client, product):
                    if item := _to_item(entry["cve"], product):
                        items[item.url] = item
            except Exception as error:  # one product must not lose the others
                log.warning("NVD %s failed: %s", product, error)
                failed.append(f"NVD {product}")
    return list(items.values()), failed


def _fetch(client: httpx.Client, product: str) -> list[dict]:
    params = {"virtualMatchString": f"cpe:2.3:a:{product}", "resultsPerPage": 2000}
    found: list[dict] = []
    for attempt in range(1, ATTEMPTS + 1):
        try:
            while True:
                response = client.get(API, params=params | {"startIndex": len(found)})
                response.raise_for_status()
                data = response.json()
                found += data["vulnerabilities"]
                if len(found) >= data["totalResults"] or not data["vulnerabilities"]:
                    return found
                time.sleep(PAUSE)
        except httpx.HTTPError:
            if attempt == ATTEMPTS:
                raise
            found = []
            time.sleep(PAUSE * attempt * 2)
    return found


def _to_item(cve: dict, product: str) -> Item | None:
    if cve.get("vulnStatus") == "Rejected":
        return None
    text = next((d["value"] for d in cve.get("descriptions", []) if d["lang"] == "en"), "")
    text = " ".join(text.split())
    cwes = [
        d["value"]
        for weakness in cve.get("weaknesses", [])
        for d in weakness.get("description", [])
        if d["value"].startswith("CWE-")
    ]
    cwes = list(dict.fromkeys(cwes))
    metrics = cve.get("metrics", {})
    severity = next(
        (
            m[0]["cvssData"]["baseSeverity"].lower()
            for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30")
            if (m := metrics.get(key))
        ),
        None,
    )
    published = datetime.fromisoformat(cve["published"]).replace(tzinfo=timezone.utc)
    name = product.split(":")[-1]
    headline = text if len(text) <= 110 else text[:109].rstrip() + "…"
    return Item(
        title=f"{cve['id']}: {headline}",
        url=f"https://nvd.nist.gov/vuln/detail/{cve['id']}",
        source="NVD",
        published_at=iso_utc(published),
        text=text,
        cwes=cwes,
        tags=[t for t in [cve["id"], severity, name, *cwes] if t],
        trusted=True,
    )
