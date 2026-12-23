"""Build compliance_assistant/reference/gst_rate_versions.csv from the official release.

Source: Press Information Bureau, "Recommendations of the 56th Meeting of the GST
Council", 3 Sep 2025 (PRID 2163555), Annexure I (goods).

Usage:  python scripts/build_rate_table.py path/to/saved_release.html

Only rows with one unambiguous "From" and "To" rate are kept. Rows that are
starred in the release (pan masala, tobacco) did not change on 22 Sep 2025, so
they are stored as "deferred" and the app refuses to quote a dated rate for them.
"""

from __future__ import annotations

import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / "compliance_assistant" / "reference" / "gst_rate_versions.csv"
RATE = re.compile(r"(\d+(?:\.\d+)?)\s*%|nil", re.IGNORECASE)


class RowParser(HTMLParser):
    """Collect table rows as lists of cell strings."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag in ("p", "br", "li", "div") and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _rate(text: str) -> str | None:
    match = RATE.fullmatch(text.strip())
    if not match:
        return None
    return match.group(1) or "0"


def extract(html: str) -> list[dict[str, str]]:
    parser = RowParser()
    parser.feed(html)
    seen, records = set(), []
    for cells in parser.rows:
        if len(cells) == 4 and "from" in cells[2].lower():
            continue
        if len(cells) < 5:
            continue
        hsn, description, old, new = cells[-4:]
        old_rate, new_rate = _rate(old), _rate(new)
        if old_rate is None or new_rate is None or not re.search(r"\d|any chapter", hsn, re.IGNORECASE):
            continue
        key = (hsn.strip("* "), description.strip("* ").lower())
        if key in seen:
            continue
        seen.add(key)
        records.append({
            "hsn": hsn.strip("* "), "description": description.strip("* "),
            "old_rate": old_rate, "new_rate": new_rate,
            "status": "deferred" if "*" in hsn or "*" in description else "changed",
        })
    return records


def main() -> None:
    records = extract(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"))
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f"{len(records)} rows -> {OUTPUT}")


if __name__ == "__main__":
    main()
