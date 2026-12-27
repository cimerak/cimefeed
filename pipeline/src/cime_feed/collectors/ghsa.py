"""GitHub Security Advisories via the REST API."""

import os
import re
from datetime import datetime

import httpx

from . import TIMEOUT, USER_AGENT, Item, is_web_url, iso_utc, strip_html

API = "https://api.github.com/advisories"


def _queries(config: dict) -> list[dict]:
    queries = []
    if config.get("cwes"):
        queries.append({"cwes": ",".join(c.removeprefix("CWE-") for c in config["cwes"])})
    if config.get("packages"):
        queries.append({"affects": ",".join(config["packages"])})
    queries += [{"severity": s} for s in config.get("severities", [])]
    return queries


def collect(config: dict | list[dict], client: httpx.Client | None = None) -> list[Item]:
    """config is one query block, or a list of them (one per package ecosystem)."""
    blocks = config if isinstance(config, list) else [config]
    owned = client is None
    client = client or httpx.Client(timeout=TIMEOUT)
    advisories: dict[str, dict] = {}
    try:
        for block in blocks:
            for query in _queries(block):
                params = {
                    "ecosystem": block["ecosystem"],
                    # "updated" also catches advisories reviewed long after publication.
                    "sort": "updated",
                    "per_page": block.get("per_page", 100),
                    **query,
                }
                url = API
                for _ in range(block.get("max_pages", 1)):
                    response = get(client, url, params)
                    advisories.update({a["html_url"]: a for a in response.json()})
                    url, params = response.links.get("next", {}).get("url"), None
                    if not url:
                        break
    finally:
        if owned:
            client.close()
    return [item for a in advisories.values() if (item := _to_item(a))]


def get(client: httpx.Client, url: str, params: dict | None = None) -> httpx.Response:
    """GitHub API request; a rejected token falls back to unauthenticated."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    auth = {"Authorization": f"Bearer {token}"} if token else {}
    response = client.get(url, params=params, headers=headers | auth)
    if token and response.status_code == 401:
        response = client.get(url, params=params, headers=headers)
    response.raise_for_status()
    return response


def _to_item(advisory: dict) -> Item | None:
    url = advisory.get("html_url") or ""
    published = advisory.get("published_at")
    if advisory.get("withdrawn_at") or not is_web_url(url) or not published:
        return None
    cwes = [c["cwe_id"] for c in advisory.get("cwes") or []]
    packages = [
        name
        for v in advisory.get("vulnerabilities") or []
        if (name := (v.get("package") or {}).get("name"))
    ]
    severity = advisory.get("severity")
    tags = [advisory.get("cve_id"), severity, *cwes, *packages]
    # Descriptions are Markdown: drop heading and code-fence markers.
    description = re.sub(r"(?m)^\s*(#{1,6}\s+|```.*$)", "", advisory.get("description") or "")
    return Item(
        title=" ".join((advisory.get("summary") or advisory.get("ghsa_id") or url).split()),
        url=url,
        source="GitHub Advisory",
        published_at=iso_utc(datetime.fromisoformat(published.replace("Z", "+00:00"))),
        text=strip_html(description),
        cwes=cwes,
        tags=list(dict.fromkeys(t for t in tags if t)),
        trusted=True,
    )
