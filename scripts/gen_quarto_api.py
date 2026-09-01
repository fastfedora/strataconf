#!/usr/bin/env python3
"""
Generate Quarto API reference pages using custom `api` fenced blocks that our
reference filter expands into module documentation.

Usage:
  PYTHONPATH=src uv run python scripts/gen_quarto_api.py

The reference documents ONLY strataconf's public API, as exactly two pages: the ``strataconf``
package (its ``__all__`` re-exports) and the ``strataconf.utils`` package (its ``__all__``).
"""
from __future__ import annotations

import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "docs" / "reference"

# The two public-API pages: (output filename, page title, api package).
PAGES = [
    ("strataconf.qmd", "strataconf", "strataconf"),
    ("utils.qmd", "strataconf.utils", "strataconf.utils"),
]

# Descriptions for the reference landing page.
PAGE_DESCRIPTIONS = {
    "strataconf": "The public API: Config, parsers, resolvers, fingerprinting and helpers",
    "strataconf.utils": "Public utility helpers (imports, typing, filesystem resources)",
}

TEMPLATE = """---
title: {title}
---

```api
package: {package}
source: src
members: true
inherited: false
```
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for filename, title, package in PAGES:
        content = TEMPLATE.format(title=title, package=package)
        (OUT_DIR / filename).write_text(content, encoding="utf-8")

    _write_index_page()


def _write_index_page() -> None:
    """Create the reference landing page listing the two public-API pages."""
    index_lines = [
        "---",
        "title: Reference",
        "---",
        "",
        "The reference documents strataconf's public API.",
        "",
        "| Module | Description |",
        "| ------ | ----------- |",
    ]

    for filename, title, _package in PAGES:
        description = PAGE_DESCRIPTIONS.get(title, "")
        index_lines.append(f"| [{title}]({filename}) | {description} |")

    (OUT_DIR / "index.qmd").write_text("\n".join(index_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
