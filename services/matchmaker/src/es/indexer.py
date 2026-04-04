"""Background ES sync worker with asyncio.Queue and exponential backoff retry (per D-08)."""

import asyncio
import logging

from elasticsearch import AsyncElasticsearch

logger = logging.getLogger(__name__)


class ESSyncWorker:
    """Consume an asyncio.Queue and index documents to Elasticsearch.

    Documents are enqueued after PostgreSQL commit (per D-04 -- PG is source of truth).
    Failed indexing is retried with exponential backoff up to max_retries, then dropped.
    """

    def __init__(
        self,
        es: AsyncElasticsearch,
        index: str,
        max_retries: int = 3,
    ) -> None:
        self.es = es
        self.index = index
        self.max_retries = max_retries
        self.queue: asyncio.Queue = asyncio.Queue()
        self._running = False

    async def enqueue(self, doc_id: str, body: dict) -> None:
        """Add a document to the sync queue."""
        await self.queue.put((doc_id, body, 0))

    async def run(self) -> None:
        """Consume queue and index documents to ES with exponential backoff retry."""
        self._running = True
        while self._running:
            try:
                doc_id, body, attempt = await asyncio.wait_for(
                    self.queue.get(), timeout=5.0
                )
            except asyncio.TimeoutError:
                continue

            try:
                await self.es.index(index=self.index, id=doc_id, document=body)
                logger.info("Indexed game %s to ES", doc_id)
            except Exception as exc:
                if attempt < self.max_retries:
                    delay = 2 ** attempt
                    logger.warning(
                        "ES index failed for %s (attempt %d), retrying in %ds: %s",
                        doc_id,
                        attempt + 1,
                        delay,
                        exc,
                    )
                    await asyncio.sleep(delay)
                    await self.queue.put((doc_id, body, attempt + 1))
                else:
                    logger.error(
                        "ES index failed for %s after %d attempts, dropping: %s",
                        doc_id,
                        self.max_retries,
                        exc,
                    )
            finally:
                self.queue.task_done()

    def stop(self) -> None:
        """Signal the worker to stop."""
        self._running = False

    @property
    def pending(self) -> int:
        """Number of documents waiting to be indexed."""
        return self.queue.qsize()
