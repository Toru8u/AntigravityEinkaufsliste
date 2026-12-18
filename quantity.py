from __future__ import annotations

import re

_LEADING_MULTIPLIER_RE = re.compile(
    r"^((?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55][\uFE0F\u200D]*\s+)*)(\d+)\s*[xX×]\s+(.+)$"
)


def increment_item_quantity(content: str) -> str:
    """Increment a leading 'Nx ' multiplier on a shopping item (or start at '2x ')."""
    stripped = content.strip()
    if not stripped:
        return ""

    match = _LEADING_MULTIPLIER_RE.match(stripped)
    if match:
        prefix, count_str, rest = match.groups()
        next_count = max(int(count_str) + 1, 2)
        return f"{prefix}{next_count}x {rest.strip()}"

    return f"2x {stripped}"
