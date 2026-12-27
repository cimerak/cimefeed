"""URL canonicalisation, the basis of deduplication."""

import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def canonicalize_url(url: str) -> str:
    """Lowercase scheme/host, drop utm_*/ref params, fragment and trailing slashes."""
    parts = urlsplit(url.strip())
    userinfo, at, host = parts.netloc.rpartition("@")
    # Filter the raw query so that the remaining parameters are not re-encoded.
    query = "&".join(
        pair
        for pair in parts.query.split("&")
        if pair
        and not (name := pair.split("=", 1)[0].lower()).startswith("utm_")
        and name != "ref"
    )
    return urlunsplit(
        (parts.scheme.lower(), userinfo + at + host.lower(), parts.path.rstrip("/"), query, "")
    )


def url_hash(url: str) -> str:
    return hashlib.sha256(canonicalize_url(url).encode("utf-8")).hexdigest()


def write_text(path: Path, text: str) -> None:
    """Atomic write, so an interrupted run cannot leave a truncated file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
