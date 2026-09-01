#!/usr/bin/env python3
"""
Generate Quarto API reference pages using custom `api` fenced blocks that our
reference filter expands into module documentation.

Usage:
  PYTHONPATH=src uv run python scripts/gen_quarto_api.py

The reference documents ONLY strataconf's public API, as exactly two pages: the ``strataconf``
package (its ``__all__`` re-exports) and the ``strataconf.utils`` package (its ``__all__``). The
reference landing page (``docs/reference/index.qmd``) is maintained by hand, not generated here.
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


if __name__ == "__main__":
    main()
