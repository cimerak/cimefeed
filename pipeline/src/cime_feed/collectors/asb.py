"""Android Security Bulletin entries, from OSV's download of the Android ecosystem."""

import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import httpx

from . import USER_AGENT, Item, iso_utc

URL = "https://osv-vulnerabilities.storage.googleapis.com/Android/all.zip"

# Worst first: an entry with several types is filed under the first one listed here.
TYPES = {
    "RCE": ("rce", "remote code execution"),
    "EoP": ("privilege-escalation", "privilege escalation"),
    "ID": ("info-leak", "information disclosure"),
    "DoS": ("denial-of-service", "denial of service"),
}
SEVERITIES = ("Critical", "High", "Moderate", "Low")


def collect(config: dict) -> list[Item]:
    # The file is about 10 MB, so it gets a longer timeout than the feeds.
    response = httpx.get(URL, headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    since = iso_utc(datetime.now(timezone.utc) - timedelta(days=config.get("max_age_days", 220)))
    items = []
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        for name in archive.namelist():
            entry = json.loads(archive.read(name))
            if entry.get("published", "") >= since and not entry.get("withdrawn"):
                items.append(_item(entry))
    return items


def _item(entry: dict) -> Item:
    affected = entry.get("affected", [])
    specifics = [a.get("ecosystem_specific") or {} for a in affected]
    types = {t for s in specifics for t in s.get("types") or []}
    category, kind = next((v for t, v in TYPES.items() if t in types), ("android-other", "issue"))
    found = {s.get("severity") for s in specifics}
    severity = next((s for s in SEVERITIES if s in found), "")
    packages = sorted({a["package"]["name"] for a in affected} - {":unknown:"})
    cves = [a for a in entry.get("aliases", []) if a.startswith("CVE-")]
    where = f" in {packages[0]}" if packages else ""
    label = f"{severity} {kind}".strip()
    return Item(
        title=f"{cves[0] if cves else entry['id']}: {label[0].upper()}{label[1:]}{where}",
        url=f"https://osv.dev/vulnerability/{entry['id']}",
        source="Android Bulletin",
        published_at=entry["published"],
        text=" ".join(entry.get("details", "").split()),
        tags=[*cves, *([severity.lower()] if severity else []), *packages][:8],
        trusted=True,
        category=category,
    )
