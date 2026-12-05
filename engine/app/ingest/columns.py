"""Safe, unique column names for ds_{id} tables (MySQL limit 64 chars)."""

import re
import unicodedata

MAX_NAME = 60
RESERVED = {"index", "order", "group", "select", "from", "where", "table", "key", "desc", "asc"}


def clean_name(original: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", original).encode("ascii", "ignore").decode()
    name = re.sub(r"[^0-9a-zA-Z]+", "_", ascii_text).strip("_").lower()
    if not name:
        name = "column"
    if name[0].isdigit():
        name = f"c_{name}"
    if name in RESERVED:
        name = f"{name}_col"
    return name[:MAX_NAME]


def clean_names(originals: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for original in originals:
        base = clean_name(original)
        name = base
        while name in seen:
            seen[base] += 1
            name = f"{base[: MAX_NAME - 4]}_{seen[base]}"
        seen.setdefault(name, 1)
        result.append(name)
    return result
