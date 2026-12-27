"""Config-driven routing of items to category slugs."""

import re

from .collectors import Item

TITLE_WEIGHT = 3
CWE_WEIGHT = 10
BODY_CHARS = 2000


def _matches(keyword: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text, re.IGNORECASE) is not None


def classify(item: Item, config: dict) -> str | None:
    """Return the best category slug, or None to drop the item."""
    if item.category:
        return item.category
    best, best_score = None, 0
    body = item.text[:BODY_CHARS]
    for category in config["categories"]:
        score = CWE_WEIGHT * len(set(item.cwes) & set(category.get("cwes", [])))
        for keyword in category.get("keywords", []):
            score += TITLE_WEIGHT * _matches(keyword, item.title) + _matches(keyword, body)
        if score > best_score:
            best, best_score = category["slug"], score
    if best is None and item.trusted:
        return config["default_category"]
    return best
