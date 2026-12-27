"""One JSON Lines file per domain and month: data/<domain>/YYYY-MM.jsonl."""

import json
from datetime import date
from pathlib import Path

from .state import write_text


def cutoff_month(today: date, keep_months: int) -> str:
    """Oldest month still kept, as YYYY-MM."""
    year, month = divmod(today.year * 12 + today.month - 1 - keep_months, 12)
    return f"{year:04d}-{month + 1:02d}"


def read_month(path: Path) -> list[dict]:
    """A missing file is empty. A corrupt one raises: never silently lose data."""
    if not path.exists():
        return []
    # Split on newlines only: titles may contain other Unicode line separators.
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


def read_all(data_dir: Path) -> list[dict]:
    return [r for path in sorted(data_dir.glob("*/*.jsonl")) for r in read_month(path)]


def store(domain_dir: Path, records: list[dict]) -> None:
    months: dict[str, list[dict]] = {}
    for record in records:
        months.setdefault(record["published_at"][:7], []).append(record)
    for month, added in months.items():
        path = domain_dir / f"{month}.jsonl"
        merged = sorted(
            read_month(path) + added,
            key=lambda r: (r["published_at"], r["url"]),
            reverse=True,
        )
        write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in merged))


def prune(domain_dir: Path, oldest: str) -> list[str]:
    """Delete month files older than `oldest`; return their names."""
    removed = [p for p in sorted(domain_dir.glob("*.jsonl")) if p.stem < oldest]
    for path in removed:
        path.unlink()
    return [p.name for p in removed]
