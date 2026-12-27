"""Entrypoint: python -m cime_feed.cli run"""

import argparse
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import storage
from .classifier import classify
from .collectors import asb, ghsa, iso_utc, kev, mfsa, nvd, rss
from .state import url_hash, write_text

log = logging.getLogger("cime_feed")
API_SOURCES = {"asb": asb, "ghsa": ghsa, "kev": kev, "mfsa": mfsa}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")


def load_domains(root: Path) -> list[dict]:
    configs = []
    for path in sorted((root / "config" / "domains").glob("*.yaml")):
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        config.setdefault("domain", path.stem)
        slugs = [config["domain"], *(c["slug"] for c in config["categories"])]
        for slug in [
            *slugs,
            config["default_category"],
            *(f["category"] for f in config.get("feeds", []) if "category" in f),
        ]:
            if not SLUG.fullmatch(slug):  # slugs become directory and file names
                raise ValueError(f"{path.name}: invalid slug {slug!r}")
        configs.append(config)
    # The first domain to see an item keeps it, so the order is configurable.
    configs.sort(key=lambda c: (c.get("priority", 100), c["domain"]))
    return configs


def run(root: Path, limit: int | None = None) -> int:
    """limit caps the number of new items per source, per domain."""
    data_dir = root / "data"
    # What is already stored is the dedup registry.
    seen = {url_hash(r["url"]) for r in storage.read_all(data_dir)}
    configs = load_domains(root)
    if not configs:
        log.error("no domain configs in %s", root / "config" / "domains")
        return 1

    stored, attempted, broken = 0, 0, []
    now = datetime.now(timezone.utc)
    for config in configs:
        feeds = config.get("feeds", [])
        items, failed = rss.collect(feeds)
        attempted += len(feeds)
        broken += failed
        for key, collector in API_SOURCES.items():
            if key not in config:
                continue
            attempted += 1
            try:
                items += collector.collect(config[key])
            except Exception as error:  # the other sources must still be ingested
                log.warning("%s failed: %s", key, error)
                broken.append(key.upper())
        if "nvd" in config:
            attempted += 1
            found, failed_products = nvd.collect(config["nvd"])
            items += found
            broken += failed_products

        keep = config.get("keep_months")  # unset means keep everything
        oldest = storage.cutoff_month(now.date(), keep) if keep is not None else ""
        records = []
        counts: dict[str, int] = {}
        for item in sorted(items, key=lambda i: i.published_at, reverse=True):
            if item.published_at[:7] < oldest:
                continue
            digest = url_hash(item.url)
            if digest in seen or (limit is not None and counts.get(item.source, 0) >= limit):
                continue
            category = classify(item, config)
            if category is None:
                continue
            seen.add(digest)
            counts[item.source] = counts.get(item.source, 0) + 1
            records.append(
                {
                    "published_at": item.published_at,
                    "category": category,
                    "title": item.title,
                    "source": item.source,
                    "url": item.url,
                    "tags": item.tags,
                    "summary": item.summary,
                }
            )
        log.info("%s: new items per source %s", config["domain"], counts)

        domain_dir = data_dir / config["domain"]
        storage.store(domain_dir, records)
        stored += len(records)
        if removed := storage.prune(domain_dir, oldest):
            log.info("%s: deleted old months %s", config["domain"], ", ".join(removed))

    # Written on every run so the dashboard can show that ingestion is still alive.
    status = {
        "last_run": iso_utc(now),
        "new_items": stored,
        "sources": attempted,
        "failed": sorted(set(broken)),
    }
    write_text(data_dir / "status.json", json.dumps(status, indent=2) + "\n")
    log.info("stored %d new items; %d/%d sources failed", stored, len(broken), attempted)
    return 1 if attempted and len(broken) == attempted else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cime_feed")
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="ingest all configured domains")
    run_parser.add_argument("--limit", type=int, help="max new items per source")
    run_parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return run(args.root, args.limit)


if __name__ == "__main__":
    sys.exit(main())
