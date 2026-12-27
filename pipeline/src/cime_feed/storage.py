"""Partition files under data/<domain>/YYYY-MM-DD/ and the master index."""

from pathlib import Path

from .state import read_json, write_json


def _newest_first(records):
    return sorted(records, key=lambda r: (r["published_at"], r["hash"]), reverse=True)


def _merge(path: Path, records: list[dict]) -> None:
    merged = {r["hash"]: r for r in read_json(path, [])}
    merged.update({r["hash"]: r for r in records})
    write_json(path, _newest_first(merged.values()))


def store(data_dir: Path, records: list[dict]) -> None:
    partitions: dict[Path, list[dict]] = {}
    for record in records:
        path = data_dir / record["domain"] / record["date"] / f"{record['category']}.json"
        partitions.setdefault(path, []).append(record)
    for path, group in partitions.items():
        _merge(path, group)
    _merge(data_dir / "index.json", records)
