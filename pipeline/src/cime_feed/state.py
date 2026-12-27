"""URL canonicalisation and the global dedup registry."""

import hashlib
import json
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


def write_json(path: Path, value) -> None:
    """Atomic write, so an interrupted run cannot leave a truncated file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default):
    """A missing file yields the default. A corrupt one raises: never silently reset data."""
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


class SeenStore:
    def __init__(self, path: Path):
        self.path = path
        self.hashes: set[str] = set(read_json(path, []))

    def __contains__(self, digest: str) -> bool:
        return digest in self.hashes

    def add(self, digest: str) -> None:
        self.hashes.add(digest)

    def save(self) -> None:
        write_json(self.path, sorted(self.hashes))
