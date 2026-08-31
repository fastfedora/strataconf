import os
import sys

# Put `tests/` on the import path so the `fixtures/` package is importable as `fixtures`-—both for
# `from fixtures... import ...` in the tests and for `package://fixtures/...` resource lookups. The
# fixtures live under tests/, not in the installed strataconf package, so are not on sys.path
# by default.
sys.path.insert(0, os.path.dirname(__file__))
