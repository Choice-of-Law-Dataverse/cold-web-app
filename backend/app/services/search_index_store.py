from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable

from app.services.search_index import SearchIndex, SearchRecord

REFRESH_INTERVAL_SECONDS = 15 * 60
"""How often the search views are refreshed, see `app/sql/cron_job.sql`."""

logger = logging.getLogger(__name__)


class SearchIndexStore:
    """Holds the search index that requests use and replaces it as the published records change.

    `current` is `None` until the first load succeeds. A failed load keeps the previous index.
    """

    def __init__(self) -> None:
        self.current: SearchIndex | None = None

    def refresh(self, load: Callable[[], Iterable[SearchRecord]]) -> None:
        try:
            index = SearchIndex(load())
        except Exception:
            logger.exception("Could not load the search index")
            return
        if not len(index):
            logger.warning("Kept the previous search index because no records were loaded")
            return
        self.current = index
        logger.info("Loaded %d records into the search index", len(index))

    async def keep_fresh(self, load: Callable[[], Iterable[SearchRecord]]) -> None:
        """Load the index now and again after every interval, until cancelled."""
        while True:
            await asyncio.to_thread(self.refresh, load)
            await asyncio.sleep(REFRESH_INTERVAL_SECONDS)


search_index_store = SearchIndexStore()
