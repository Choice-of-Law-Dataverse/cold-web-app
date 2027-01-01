"""The role setup in scripts/db-roles grants access to exactly the tables the application writes to."""

import re
from pathlib import Path

from app.services.moderation import MODERATION_CATEGORIES
from app.services.moderation_writer import MainDBWriter
from app.services.suggestions_schema import SUGGESTIONS_METADATA

ROLE_SQL = Path(__file__).resolve().parents[2] / "scripts" / "db-roles"


def test_moderation_role_can_insert_into_every_table_an_approval_writes_to():
    targets = {category.target_table for category in MODERATION_CATEGORIES if category.target_table}
    links = {
        link["link_table"]
        for links in (MainDBWriter.JURISDICTION_LINKS, MainDBWriter.THEME_LINKS)
        for table, link in links.items()
        if table in targets
    }

    grant = re.search(r"GRANT SELECT, INSERT ON(.*?)TO cold_moderation;", (ROLE_SQL / "main.sql").read_text(), re.DOTALL)

    assert grant is not None
    assert set(re.findall(r'"([^"]+)"', grant[1])) == targets | links


def test_suggestions_role_covers_every_suggestions_table():
    tables = re.search(r"ARRAY\[(.*?)\]", (ROLE_SQL / "suggestions.sql").read_text(), re.DOTALL)

    assert tables is not None
    assert set(re.findall(r"'([^']+)'", tables[1])) == set(SUGGESTIONS_METADATA.tables)
