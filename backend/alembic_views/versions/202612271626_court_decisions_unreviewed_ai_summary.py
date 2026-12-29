"""Pass the NocoDB checkbox "Unreviewed AI Summary" of court decisions to the website.

Repeats the view from ``202603081100`` and the function from ``202604261800``
with one more column. No table is changed.
"""

from __future__ import annotations

import importlib

from alembic import op

revision = "202612271626"
down_revision = "202612261514"
branch_labels = None
depends_on = None

VIEW_END = '    cd.updated_by\nFROM p1q5x3pj29vkrdr."Court_Decisions" cd\n'
VIEW_NEW = (
    '    cd.updated_by,\n    cd."Unreviewed_AI_Summary" AS unreviewed_ai_summary\nFROM p1q5x3pj29vkrdr."Court_Decisions" cd\n'
)
DETAIL_END = """                'publication_date_iso', cd."Publication_Date_ISO",
                'jurisdictions_alpha_3_code', jcodes."Alpha_3_Code"
            )"""
DETAIL_NEW = """                'publication_date_iso', cd."Publication_Date_ISO",
                'jurisdictions_alpha_3_code', jcodes."Alpha_3_Code",
                'unreviewed_ai_summary', cd."Unreviewed_AI_Summary"
            )"""


def _previous() -> tuple[str, str]:
    views = importlib.import_module("alembic_views.versions.202603081100_base_views_and_search_v3")
    details = importlib.import_module("alembic_views.versions.202604261800_questions_via_answers")
    return views.BASE_COURT_DECISIONS, details.DETAIL_FUNCTION


def _replace_once(sql: str, old: str, new: str) -> str:
    if sql.count(old) != 1:
        raise RuntimeError(f"Expected this text once in the earlier definition:\n{old}")
    return sql.replace(old, new)


def upgrade() -> None:
    view, detail = _previous()
    op.execute(_replace_once(view, VIEW_END, VIEW_NEW))
    op.execute(_replace_once(detail, DETAIL_END, DETAIL_NEW))


def downgrade() -> None:
    view, detail = _previous()
    op.execute(detail)
    op.execute("DROP VIEW data_views.base_court_decisions")
    op.execute(view)
