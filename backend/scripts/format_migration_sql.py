"""Format and lint the SQL strings inside Alembic migrations with SQLFluff.

SQLFluff only reads SQL files, so this script finds the SQL string literals in each migration, hands
them to SQLFluff and writes the fixes back in place. The rules live under ``tool.sqlfluff`` in
``pyproject.toml``. Fixes only change whitespace and letter case; SQLFluff's other rules are reported
but never applied, so formatting cannot change what a migration does. SQLFluff treats function bodies
between ``$$`` as opaque text, so those are neither formatted nor linted. The script only reads and
writes files; it never connects to a database.

Migrations up to ``LAST_EXEMPT_REVISION`` predate the check and are left as written, so that they
keep matching what was run against the database.
"""

import argparse
import ast
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from sqlfluff.core import FluffConfig, Linter
from sqlfluff.core.types import ConfigMappingType

BACKEND_DIR = Path(__file__).resolve().parent.parent
MIGRATION_DIRS = (
    BACKEND_DIR / "alembic_suggestions" / "versions",
    BACKEND_DIR / "alembic_views" / "versions",
)
LAST_EXEMPT_REVISION = "202604262200"
FIXED_RULES = "layout,capitalisation"
UNREADABLE_CODES = frozenset({"LXR", "PRS", "TMP"})

SQL_KEYWORDS = (
    "ALTER",
    "ANALYZE",
    "COMMENT",
    "CREATE",
    "DELETE",
    "DO",
    "DROP",
    "GRANT",
    "INSERT",
    "MERGE",
    "REFRESH",
    "REINDEX",
    "REVOKE",
    "SELECT",
    "SET",
    "TRUNCATE",
    "UPDATE",
    "WITH",
)
SQL_START = re.compile(
    r"(?:\s|--[^\n]*\n|/\*.*?\*/)*"
    rf"(?:{'|'.join([*SQL_KEYWORDS, *(keyword.lower() for keyword in SQL_KEYWORDS)])})\s",
    re.DOTALL,
)
LITERAL = re.compile(
    r"(?P<prefix>[a-zA-Z]*)(?P<quote>\"\"\"|'''|\"|')(?P<lead>(?:[ \t]*\n)*)(?P<sql>.*?)(?P<trail>\s*)(?P=quote)",
    re.DOTALL,
)


@dataclass(frozen=True)
class Problem:
    line: int
    message: str


@dataclass(frozen=True)
class SqlLiteral:
    """A SQL string literal and its byte range in the migration source."""

    start: int
    end: int
    line: int
    source: str
    names: tuple[str, ...]
    is_template: bool
    has_expression: bool


def find_sql_literals(source: str) -> Iterator[SqlLiteral]:
    """Yield the SQL string literals in a module, skipping docstrings and other prose."""
    encoded = source.encode()
    line_starts = [0]
    for line in encoded.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(line))

    pending: list[ast.AST] = [ast.parse(source)]
    while pending:
        node = pending.pop()
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.JoinedStr):
            fields = [part.value for part in node.values if isinstance(part, ast.FormattedValue)]
            text = "".join(str(part.value) if isinstance(part, ast.Constant) else "x" for part in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            fields = []
            text = node.value
        else:
            pending.extend(ast.iter_child_nodes(node))
            continue
        if not SQL_START.match(text) or node.end_lineno is None or node.end_col_offset is None:
            continue
        start = line_starts[node.lineno - 1] + node.col_offset
        end = line_starts[node.end_lineno - 1] + node.end_col_offset
        yield SqlLiteral(
            start=start,
            end=end,
            line=node.lineno,
            source=encoded[start:end].decode(),
            names=tuple(field.id for field in fields if isinstance(field, ast.Name)),
            is_template=isinstance(node, ast.JoinedStr),
            has_expression=any(not isinstance(field, ast.Name) for field in fields),
        )


def build_linter(literal: SqlLiteral, *, rules: str | None = None) -> Linter:
    """Configure SQLFluff, replacing each f-string variable with an identifier it can parse."""
    overrides: ConfigMappingType = {"templater": "python" if literal.is_template else "raw"}
    if rules is not None:
        overrides["rules"] = rules
    config = FluffConfig.from_path(str(BACKEND_DIR / "pyproject.toml"), overrides=overrides)
    for name in literal.names:
        config.set_value(["templater", "python", "context", name], f"{name.lower()}_")
    return Linter(config=config)


def check_literal(literal: SqlLiteral, *, fix: bool) -> tuple[str, list[Problem]]:
    """Return the literal, formatted when ``fix`` is set, with the problems that remain in it."""
    match = LITERAL.fullmatch(literal.source)
    if match is None or match["quote"] in match["sql"]:
        return literal.source, [Problem(literal.line, "write the SQL as one string literal, not adjacent ones")]
    if "\\" in match["sql"] and "r" not in match["prefix"].lower():
        return literal.source, [Problem(literal.line, 'SQL with a backslash needs a raw string (r""" or rf""")')]
    if literal.has_expression:
        return literal.source, [Problem(literal.line, "assign f-string expressions to a variable before using them in SQL")]

    linter = build_linter(literal)
    sql = match["sql"] + "\n"
    result = linter.lint_string(sql)
    if fix and all(violation.rule_code() not in UNREADABLE_CODES for violation in result.get_violations()):
        fixed, _ = build_linter(literal, rules=FIXED_RULES).lint_string(sql, fix=True).fix_string()
        if len(match["quote"]) == 3 or "\n" not in fixed.rstrip("\n"):
            sql = fixed
            result = linter.lint_string(sql)

    first_line = literal.line + match["lead"].count("\n")
    problems = [
        Problem(first_line + violation.line_no - 1, f"{violation.rule_code()} {violation.desc()}")
        for violation in result.get_violations()
    ]
    body = sql.removesuffix("\n")
    return f"{match['prefix']}{match['quote']}{match['lead']}{body}{match['trail']}{match['quote']}", problems


def process_source(source: str, *, fix: bool) -> tuple[str, list[Problem]]:
    """Check every SQL literal in a migration and return its source with the remaining problems."""
    literals = sorted(find_sql_literals(source), key=lambda literal: literal.start)
    output = bytearray()
    encoded = source.encode()
    position = 0
    line_shift = 0
    problems: list[Problem] = []
    for literal in literals:
        replacement, found = check_literal(literal, fix=fix)
        problems.extend(Problem(problem.line + line_shift, problem.message) for problem in found)
        output += encoded[position : literal.start] + replacement.encode()
        position = literal.end
        line_shift += replacement.count("\n") - literal.source.count("\n")
    output += encoded[position:]
    return output.decode(), problems


def is_checked_migration(path: Path) -> bool:
    """Tell whether a file is a migration written after the check was introduced."""
    if path.suffix != ".py" or path.resolve().parent not in MIGRATION_DIRS:
        return False
    revision = path.name.split("_", maxsplit=1)[0]
    return not (re.fullmatch(r"\d{12}", revision) and revision <= LAST_EXEMPT_REVISION)


def main() -> int:
    parser = argparse.ArgumentParser(description="Format and lint the SQL strings inside Alembic migrations.")
    parser.add_argument("paths", nargs="*", type=Path, help="files to process; defaults to every migration")
    parser.add_argument("--check", action="store_true", help="report problems without writing changes")
    args = parser.parse_args()

    candidates: list[Path] = args.paths or [path for folder in MIGRATION_DIRS for path in sorted(folder.glob("*.py"))]
    failed = False
    for path in filter(is_checked_migration, candidates):
        source = path.read_text(encoding="utf-8")
        output, problems = process_source(source, fix=not args.check)
        if output != source:
            path.write_text(output, encoding="utf-8")
            print(f"Formatted {path}")
        for problem in problems:
            failed = True
            print(f"{path}:{problem.line}: {problem.message}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
