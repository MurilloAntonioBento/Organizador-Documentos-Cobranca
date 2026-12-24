from __future__ import annotations

import asyncio
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from app.schemas import BatchRecord


class BatchStore:
    def __init__(self, base_dir: Path, ttl_seconds: int = 86400) -> None:
        self._base_dir = base_dir
        self._ttl_seconds = ttl_seconds
        self._batches: dict[str, BatchRecord] = {}
        self._lock = asyncio.Lock()
        self._base_dir.mkdir(parents=True, exist_ok=True)

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    async def create_batch(self, batch: BatchRecord) -> None:
        async with self._lock:
            self._batches[batch.batch_id] = batch

    async def get_batch(self, batch_id: str) -> BatchRecord | None:
        async with self._lock:
            batch = self._batches.get(batch_id)
            if batch is None:
                return None
            if datetime.now(timezone.utc) >= batch.expires_at:
                self._remove_locked(batch_id)
                return None
            return batch.model_copy(deep=True)

    async def update_batch(
        self,
        batch_id: str,
        updater: Callable[[BatchRecord], BatchRecord],
    ) -> BatchRecord | None:
        async with self._lock:
            batch = self._batches.get(batch_id)
            if batch is None:
                return None
            if datetime.now(timezone.utc) >= batch.expires_at:
                self._remove_locked(batch_id)
                return None
            updated = updater(batch.model_copy(deep=True))
            self._batches[batch_id] = updated
            return updated.model_copy(deep=True)

    async def delete_batch(self, batch_id: str) -> bool:
        async with self._lock:
            return self._remove_locked(batch_id)

    async def purge_expired(self) -> int:
        removed = 0
        now_utc = datetime.now(timezone.utc)
        now_ts = time.time()

        async with self._lock:
            expired_ids = [
                bid for bid, rec in self._batches.items() if now_utc >= rec.expires_at
            ]
            for bid in expired_ids:
                if self._remove_locked(bid):
                    removed += 1

            # Remove diretórios órfãos deixados após reinício/queda do processo.
            if self._base_dir.exists():
                for child in self._base_dir.iterdir():
                    if not child.is_dir():
                        continue
                    if child.name in self._batches:
                        continue
                    try:
                        age = now_ts - child.stat().st_mtime
                    except OSError:
                        continue
                    if age >= self._ttl_seconds:
                        shutil.rmtree(child, ignore_errors=True)
                        removed += 1
        return removed

    def _remove_locked(self, batch_id: str) -> bool:
        record = self._batches.pop(batch_id, None)
        if record is None:
            return False
        shutil.rmtree(record.batch_dir, ignore_errors=True)
        return True
