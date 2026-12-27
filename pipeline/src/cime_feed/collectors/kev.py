"""CISA Known Exploited Vulnerabilities, filtered to the domain's products."""

import re

import httpx

from . import TIMEOUT, USER_AGENT, Item

URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
FIELDS = ("vendorProject", "product", "vulnerabilityName")


def collect(config: dict) -> list[Item]:
    response = httpx.get(URL, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    response.raise_for_status()
    words = "|".join(re.escape(w) for w in config["match"])
    pattern = re.compile(rf"(?<!\w)({words})(?!\w)", re.IGNORECASE)
    return [
        Item(
            title=f"{v['cveID']}: {v['vulnerabilityName']}",
            url=f"https://nvd.nist.gov/vuln/detail/{v['cveID']}",
            source="CISA KEV",
            published_at=f"{v['dateAdded']}T00:00:00Z",
            text=" ".join(v.get("shortDescription", "").split()),
            cwes=v.get("cwes", []),
            tags=["actively-exploited", v["cveID"], *v.get("cwes", [])],
            trusted=True,
        )
        for v in response.json()["vulnerabilities"]
        if pattern.search(" ".join(v.get(f, "") for f in FIELDS))
    ]
