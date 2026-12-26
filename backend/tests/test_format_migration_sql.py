from pathlib import Path

import pytest

from scripts import format_migration_sql
from scripts.format_migration_sql import MIGRATION_DIRS, is_checked_migration, process_source

VIEWS_DIR = MIGRATION_DIRS[1]


class TestFormatting:
    def test_fixes_whitespace_and_case_but_not_quoted_text(self):
        source = (
            'VIEW = """\n'
            "create view data_views.x as\n"
            "select\n"
            '  a."Mixed_Case",\n'
            "  coalesce(a.\"Name\",'keep  me')::text as name\n"
            'from data_views.answers a;\n"""\n'
        )
        output, problems = process_source(source, fix=True)
        assert problems == []
        assert output == (
            'VIEW = """\n'
            "CREATE VIEW data_views.x AS\n"
            "SELECT\n"
            '    a."Mixed_Case",\n'
            "    coalesce(a.\"Name\", 'keep  me')::TEXT AS name\n"
            'FROM data_views.answers a;\n"""\n'
        )

    def test_keeps_f_string_placeholders_and_escaped_braces(self):
        source = 'VIEW = f"""\nselect a.id from {S}."Answers" a where a.year ~ \'^[0-9]{{4}}$\';\n"""\n'
        output, problems = process_source(source, fix=True)
        assert problems == []
        assert 'FROM {S}."Answers" a' in output
        assert "'^[0-9]{{4}}$'" in output

    def test_leaves_function_bodies_untouched(self):
        body = "$$\nbegin\n  return   d;\nend;\n$$"
        source = f'FN = """\ncreate function data_views.f(d date) returns date as {body} language plpgsql;\n"""\n'
        output, _ = process_source(source, fix=True)
        assert body in output
        assert "CREATE FUNCTION data_views.f" in output

    def test_is_idempotent(self):
        source = 'op.execute("""\n        update t\n        set a=1\n        where b is null\n        """)\n'
        once, _ = process_source(source, fix=True)
        assert once != source
        assert process_source(once, fix=True) == (once, [])

    def test_formats_every_literal_when_offsets_shift(self):
        source = 'NOTE = "é"\nA = "drop view a.b"\nB = """\nselect 1,2;\n"""\nC = "drop view c.d"\n'
        output, problems = process_source(source, fix=True)
        assert problems == []
        assert output.startswith('NOTE = "é"\nA = "DROP VIEW a.b"\n')
        assert output.endswith('C = "DROP VIEW c.d"\n')

    def test_reports_logic_rules_without_applying_them(self):
        source = 'Q = """\nSELECT a.id FROM t a\nWHERE a.name = NULL;\n"""\n'
        output, problems = process_source(source, fix=True)
        assert output == source
        assert [problem.message.split()[0] for problem in problems] == ["CV05"]


class TestReporting:
    def test_noqa_accepts_a_finding(self):
        source = 'Q = """\nSELECT a.id FROM t a\nWHERE a.name = NULL; -- noqa: CV05\n"""\n'
        assert process_source(source, fix=True) == (source, [])

    def test_check_reports_the_line_without_changing_the_source(self):
        source = '"""Docstring."""\n\nQ = """\nSELECT a.id\nfrom t a;\n"""\n'
        output, problems = process_source(source, fix=False)
        assert output == source
        assert {problem.line for problem in problems} == {5}

    def test_reports_invalid_sql_and_leaves_it_alone(self):
        source = 'Q = """\nselect from where )(;\n"""\n'
        output, problems = process_source(source, fix=True)
        assert output == source
        assert any(problem.message.startswith("PRS") for problem in problems)

    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            ('Q = "SELECT a " "FROM t"\n', "one string literal"),
            ('Q = """SELECT E\'\\\\d\'"""\n', "raw string"),
            ('Q = f"SELECT a FROM {schema()}.t"\n', "assign f-string expressions"),
        ],
    )
    def test_reports_literals_it_cannot_format(self, source: str, expected: str):
        output, problems = process_source(source, fix=True)
        assert output == source
        assert expected in problems[0].message

    @pytest.mark.parametrize("source", ['"""CREATE a table."""\n', 'X = "Create suggestion tables"\n', 'X = "created_at"\n'])
    def test_ignores_strings_that_are_not_sql(self, source: str):
        assert process_source(source, fix=True) == (source, [])


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (VIEWS_DIR / "202604262200_dedupe_answers_questions_agg.py", False),
        (VIEWS_DIR / "202701010000_new_view.py", True),
        (VIEWS_DIR / "0a1b2c3d4e5f_new_view.py", True),
        (VIEWS_DIR / "notes.sql", False),
        (Path("app/main.py"), False),
    ],
)
def test_only_new_migrations_are_checked(path: Path, expected: bool):
    assert is_checked_migration(path) is expected


class TestCommand:
    @pytest.fixture
    def migration(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        monkeypatch.setattr(format_migration_sql, "MIGRATION_DIRS", (tmp_path,))
        path = tmp_path / "202701010000_new_view.py"
        path.write_text('Q = """\nselect 1;\n"""\n')
        return path

    def test_check_fails_without_writing(
        self, migration: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ):
        before = migration.read_text()
        monkeypatch.setattr("sys.argv", ["format_migration_sql.py", "--check"])
        assert format_migration_sql.main() == 1
        assert migration.read_text() == before
        assert f"{migration}:2: CP01" in capsys.readouterr().err

    def test_format_writes_and_then_check_passes(self, migration: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr("sys.argv", ["format_migration_sql.py", str(migration)])
        assert format_migration_sql.main() == 0
        assert migration.read_text() == 'Q = """\nSELECT 1;\n"""\n'
        monkeypatch.setattr("sys.argv", ["format_migration_sql.py", "--check", str(migration)])
        assert format_migration_sql.main() == 0
