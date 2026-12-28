"""Fixtures shared by the tests of case analyses."""

from collections.abc import Generator, Iterator
from contextlib import contextmanager

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.services.db_manager import suggestions_db_manager


@pytest.fixture
def case_analyzer_table(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[sa.Engine, sa.Table]]:
    """An empty in-memory table of case analyses that the suggestions pool connects to."""
    metadata = sa.MetaData()
    table = sa.Table(
        "suggestions_case_analyzer",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("username", sa.Text),
        sa.Column("model", sa.Text),
        sa.Column("case_citation", sa.Text),
        sa.Column("user_email", sa.Text),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("analyzer", sa.JSON),
        sa.Column("submitted_data", sa.JSON),
        sa.Column("moderation_status", sa.String(32)),
    )
    engine = sa.create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    metadata.create_all(engine)

    @contextmanager
    def get_session() -> Generator[Session]:
        with Session(engine) as session:
            yield session

    monkeypatch.setattr(suggestions_db_manager, "get_session", get_session)
    yield engine, table
    engine.dispose()
