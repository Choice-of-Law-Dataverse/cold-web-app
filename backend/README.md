# Backend — FastAPI Application

FastAPI backend for the [Choice of Law Dataverse](https://cold.global), built with Python 3.14, SQLAlchemy, and Pydantic v2. Serves 17 datasets across 63+ jurisdictions via a public read-only REST API.

> **For AI coding agents**: See [AGENTS.md](AGENTS.md) for agent-specific instructions.

## Package Manager: uv

**This project uses [uv](https://docs.astral.sh/uv/) for Python package and project management.**

uv is a fast Python package installer and resolver, written in Rust. It manages:

- Python version (automatically installs Python 3.14)
- Virtual environment
- Project dependencies
- Script execution

### Installation

```bash
# macOS/Linux
brew install uv

# Or see: https://docs.astral.sh/uv/
```

### Setup

```bash
cd backend

# Install dependencies (creates venv + installs packages)
uv sync --all-extras --all-packages --group dev

# Or use Makefile
make setup
```

## Development

Start the development server:

```bash
make dev
```

All Python commands should use `uv run` to ensure the correct environment:

```bash
uv run pytest              # Run tests
uv run python script.py    # Run a script
uv run ruff check          # Run linting
```

API will be available at:

- **Server**: http://localhost:8000
- **API Docs**: http://localhost:8000/api/v1/docs

Full functionality requires a database connection (see Environment Variables below).

## Database Migrations

Migrations use their own database role, which the application never receives. The `make` targets
read its connection strings only from exported variables, never from `.env`, so keep them out of
that file. [Database roles](../scripts/db-roles/README.md) describes every role and how to set it up.

### Suggestions Schema

Alembic manages the suggestions schema. Export `SUGGESTIONS_MIGRATIONS_SQL_CONN_STRING`, then run:

```bash
make migrate_suggestions
```

To run Alembic directly, export `ALEMBIC_SQL_CONN_STRING` or pass an override:

```bash
ALEMBIC_SQL_CONN_STRING="postgresql://..." uv run alembic upgrade head
uv run alembic upgrade head -x sql-url="postgresql://..."
```

### SQL Views (alembic_views)

A separate Alembic environment in `alembic_views/` manages SQL views and functions used for search, full-table listings, and detail endpoints. These views flatten and join NocoDB tables into query-friendly structures. Export `MIGRATIONS_SQL_CONN_STRING`, then run:

```bash
make migrate-views
```

View types:

- **Base views** (`vw_*`): flatten NocoDB tables into query-friendly columns
- **Relation views** (`vw_*_relations`): pre-compute entity relationships as JSONB arrays
- **Search views** (`search_documents`, `search_words`): the weighted text that search ranks, and its words for correcting typos
- **Listing function** (`search_all_v2`): lists the searchable records, and feeds `search_documents`
- **Detail function** (`get_entity_detail`): single-entity lookup returning base + relation data

### SQL Style

`scripts/format_migration_sql.py` runs SQLFluff over the SQL strings inside migrations, as part of
the `pre-commit` hook, `make format` and `make check-ci`. It fixes whitespace and letter case, and
reports anything else for you to resolve. The rules are under `[tool.sqlfluff]` in `pyproject.toml`.

- Write each statement as one string literal. Use a raw string when the SQL contains a backslash, and
  assign f-string expressions to a variable first (`{SCHEMA}`, not `{get_schema()}`).
- To accept a finding, end that SQL line with `-- noqa: <rule code>`.
- Function bodies between `$$` are neither formatted nor linted, because SQLFluff does not parse them.
- Migrations written before the check was added are exempt, so they keep matching what was run.

## Before Committing

The root `pre-commit` hook runs `ruff format`, `ruff check --fix` and the migration SQL formatter on
your staged files, so you do not need to. Type check and test before every commit:

```bash
make type-check test   # pyright, then pytest
```

Before pushing, run `make check-ci`, the read-only suite CI enforces. `make check` runs the same
checks but rewrites files with ruff and SQLFluff; use it when you mean to reformat.

## Code Style

- **Type hints**: Always annotate functions and variables (use `list[str]` not `List[str]`)
- **Pydantic models**: Use for all request/response validation in `app/schemas/`
- **Import organization**: Group stdlib → third-party → local (with blank lines)
- **No barrel files**: Avoid `__init__.py` re-exports
- **Conventional commits**: `type(scope): description`

See [AGENTS.md](AGENTS.md) for detailed coding conventions.

## Available Commands

See [Makefile](Makefile) for complete documentation. Common commands:

```bash
make setup        # First-time setup
make dev          # Start development server
make check        # Run all quality checks (rewrites files)
make check-ci     # Same checks, read-only
make test         # Run tests
make coverage     # Run tests with coverage (95% threshold)
```

## Environment Variables

Create a `.env` file with required variables (see `.env.blueprint` for the full list):

```bash
# Main database: the read-only role for queries, and the role that adds approved suggestions
SQL_CONN_STRING="postgresql://cold_read:pass@host:5432/main"
MODERATION_SQL_CONN_STRING="postgresql://cold_moderation:pass@host:5432/main"

OPENAI_API_KEY="your-openai-key"

# Authentication (Auth0)
AUTH0_DOMAIN="your-auth0-domain"
AUTH0_AUDIENCE="your-auth0-audience"

# API validation
API_KEY="your-frontend-api-key"

# Suggestions database
SUGGESTIONS_SQL_CONN_STRING="postgresql://cold_suggestions:pass@host:5432/suggestions"
```

## API Documentation

- **Production**: [api.cold.global/api/v1/docs](https://api.cold.global/api/v1/docs)
- **Local**: [localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)

## Docker (Production Only)

**Docker is only used for production deployment. Local development should use uv directly.**

For production deployment, see [Dockerfile](Dockerfile) and [Makefile](Makefile) for Docker commands.
