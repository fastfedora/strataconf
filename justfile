# Display all recipes
[default]
_list:
    @ {{just_executable()}} --list --justfile {{justfile()}} --unsorted

# Run tests
test *args:
    uv run pytest {{args}}

# Lint and type-check code
lint:
    uv run ruff check
    uv run pyright

# Format code
format:
    uv run ruff format .

# Build the documentation site (pdoc)
docs-build:
    uv run --group doc pdoc strataconf -o site

# Preview the documentation locally
docs:
    uv run --group doc pdoc strataconf
