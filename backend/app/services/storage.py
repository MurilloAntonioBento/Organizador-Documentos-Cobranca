from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import shutil
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from app.domain.presets import list_presets
from app.schemas import BatchRecord

logger = logging.getLogger(__name__)
PROMPT_VERSION = "v2"


def classification_cache_key(
    file_sha256: str,
    competencia_referencia: str,
    extension: str,
    model_id: str,
    prompt_version: str = PROMPT_VERSION,
) -> str:
    value = (
        f"{file_sha256}|{competencia_referencia}|{extension.lower()}|"
        f"{model_id}|{prompt_version}"
    )
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class BatchStore:
    def __init__(
        self,
        base_dir: Path,
        ttl_seconds: int = 86400,
        sqlite_db_path: Path | None = None,
        model_id: str = "unknown",
    ) -> None:
        self._base_dir = base_dir
        self._ttl_seconds = ttl_seconds
        self._sqlite_db_path = sqlite_db_path or base_dir / "docflow.db"
        self._model_id = model_id
        self._lock = asyncio.Lock()
        self._init_lock = asyncio.Lock()
        self._initialized = False

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    async def create_batch(self, batch: BatchRecord) -> None:
        await self._ensure_initialized()
        async with self._lock:
            await asyncio.to_thread(self._write_batch, batch)

    async def get_batch(self, batch_id: str) -> BatchRecord | None:
        await self._ensure_initialized()
        batch, expired = await asyncio.to_thread(self._read_batch, batch_id)
        if expired:
            await self.delete_batch(batch_id)
            return None
        return batch

    async def get_classification_cache(
        self, cache_key: str
    ) -> dict[str, Any] | None:
        await self._ensure_initialized()
        return await asyncio.to_thread(self._read_classification_cache, cache_key)

    async def save_classification_cache(
        self,
        *,
        cache_key: str,
        sha256: str,
        competencia_referencia: str,
        extension: str,
        model_id: str,
        result: dict[str, Any],
    ) -> None:
        await self._ensure_initialized()
        async with self._lock:
            await asyncio.to_thread(
                self._write_classification_cache,
                cache_key,
                sha256,
                competencia_referencia,
                extension,
                model_id,
                result,
            )

    async def update_batch(
        self,
        batch_id: str,
        updater: Callable[[BatchRecord], BatchRecord],
    ) -> BatchRecord | None:
        await self._ensure_initialized()
        async with self._lock:
            batch, expired = await asyncio.to_thread(
                self._update_batch, batch_id, updater
            )
        if expired:
            await self.delete_batch(batch_id)
            return None
        return batch

    async def delete_batch(self, batch_id: str, purge_cache: bool = True) -> bool:
        await self._ensure_initialized()
        async with self._lock:
            return await asyncio.to_thread(
                self._delete_batch, batch_id, purge_cache
            )

    async def consume_daily_upload(
        self,
        client_ip: str,
        secret: bytes,
        daily_limit: int,
        day_utc: str,
    ) -> bool:
        if daily_limit == 0:
            return True
        await self._ensure_initialized()
        ip_hash = hmac.new(
            secret,
            f"{day_utc}:{client_ip}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        async with self._lock:
            return await asyncio.to_thread(
                self._consume_daily_upload, ip_hash, day_utc, daily_limit
            )

    async def purge_expired(self) -> int:
        await self._ensure_initialized()
        async with self._lock:
            await asyncio.to_thread(self._purge_stale_rate_limits)
        batch_ids = await asyncio.to_thread(self._batches_to_reconcile)
        removed = 0
        for batch_id in batch_ids:
            async with self._lock:
                try:
                    was_removed = await asyncio.to_thread(
                        self._delete_batch, batch_id, True
                    )
                except OSError:
                    continue
            removed += int(was_removed)
        return removed + await asyncio.to_thread(self._purge_orphan_dirs)

    async def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        async with self._init_lock:
            if not self._initialized:
                await asyncio.to_thread(self._initialize)
                self._initialized = True

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._sqlite_db_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON;")
        connection.execute("PRAGMA busy_timeout=5000;")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL;")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS batches (
                    batch_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    preset_id TEXT NOT NULL,
                    competencia_referencia TEXT NOT NULL,
                    telefone_whatsapp TEXT,
                    payload_json TEXT NOT NULL,
                    batch_dir TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL REFERENCES batches(batch_id) ON DELETE CASCADE,
                    sha256 TEXT,
                    cache_key TEXT,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_documents_batch_id
                    ON documents(batch_id);
                CREATE INDEX IF NOT EXISTS idx_documents_cache_key
                    ON documents(cache_key);
                CREATE TABLE IF NOT EXISTS presets (
                    preset_id TEXT PRIMARY KEY,
                    nome TEXT NOT NULL,
                    categorias_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS classification_cache (
                    cache_key TEXT PRIMARY KEY,
                    sha256 TEXT NOT NULL,
                    competencia_referencia TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    prompt_version TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rate_limits (
                    ip_hash TEXT NOT NULL,
                    day_utc TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    PRIMARY KEY (ip_hash, day_utc)
                );
                """
            )
            for preset in list_presets():
                connection.execute(
                    """
                    INSERT INTO presets (preset_id, nome, categorias_json)
                    VALUES (?, ?, ?)
                    ON CONFLICT(preset_id) DO UPDATE SET
                        nome=excluded.nome,
                        categorias_json=excluded.categorias_json
                    """,
                    (
                        preset.preset_id,
                        preset.nome,
                        json.dumps(
                            [category.value for category in preset.categorias_obrigatorias]
                        ),
                    ),
                )

    def _consume_daily_upload(
        self, ip_hash: str, day_utc: str, daily_limit: int
    ) -> bool:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT count FROM rate_limits WHERE ip_hash = ? AND day_utc = ?",
                (ip_hash, day_utc),
            ).fetchone()
            if row is not None and row["count"] >= daily_limit:
                return False
            connection.execute(
                """
                INSERT INTO rate_limits (ip_hash, day_utc, count)
                VALUES (?, ?, 1)
                ON CONFLICT(ip_hash, day_utc) DO UPDATE SET count = count + 1
                """,
                (ip_hash, day_utc),
            )
        return True

    def _read_classification_cache(
        self, cache_key: str
    ) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT result_json FROM classification_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        return json.loads(row["result_json"]) if row is not None else None

    def _write_classification_cache(
        self,
        cache_key: str,
        sha256: str,
        competencia_referencia: str,
        extension: str,
        model_id: str,
        result: dict[str, Any],
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO classification_cache (
                    cache_key, sha256, competencia_referencia, extension,
                    model_id, prompt_version, result_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    result_json=excluded.result_json,
                    created_at=excluded.created_at
                """,
                (
                    cache_key,
                    sha256,
                    competencia_referencia,
                    extension.lower(),
                    model_id,
                    PROMPT_VERSION,
                    json.dumps(result, ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def _purge_stale_rate_limits(self) -> None:
        day_utc = datetime.now(timezone.utc).date().isoformat()
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM rate_limits WHERE day_utc < ?", (day_utc,)
            )

    def _write_batch(self, batch: BatchRecord) -> None:
        stored = batch.model_copy(deep=True)
        self._set_document_cache_keys(stored)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO batches (
                    batch_id, status, preset_id, competencia_referencia,
                    telefone_whatsapp, payload_json, batch_dir, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(batch_id) DO UPDATE SET
                    status=excluded.status,
                    preset_id=excluded.preset_id,
                    competencia_referencia=excluded.competencia_referencia,
                    telefone_whatsapp=excluded.telefone_whatsapp,
                    payload_json=excluded.payload_json,
                    batch_dir=excluded.batch_dir,
                    created_at=excluded.created_at,
                    expires_at=excluded.expires_at
                """,
                (
                    stored.batch_id,
                    stored.status.value,
                    stored.preset_id,
                    stored.competencia_referencia,
                    stored.telefone_whatsapp,
                    stored.model_dump_json(),
                    stored.batch_dir,
                    stored.created_at.isoformat(),
                    stored.expires_at.isoformat(),
                ),
            )
            connection.execute(
                "DELETE FROM documents WHERE batch_id = ?", (stored.batch_id,)
            )
            connection.executemany(
                """
                INSERT INTO documents (
                    doc_id, batch_id, sha256, cache_key, status, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        f"{stored.batch_id}:{document.doc_id}",
                        stored.batch_id,
                        document.sha256,
                        document.cache_key,
                        document.status.value,
                        document.model_dump_json(),
                    )
                    for document in stored.documentos
                ],
            )

    def _set_document_cache_keys(self, batch: BatchRecord) -> None:
        for document in batch.documentos:
            if document.sha256:
                document.cache_key = classification_cache_key(
                    file_sha256=document.sha256,
                    competencia_referencia=batch.competencia_referencia,
                    extension=document.extension,
                    model_id=self._model_id,
                )

    def _read_batch(self, batch_id: str) -> tuple[BatchRecord | None, bool]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT status, payload_json, expires_at FROM batches WHERE batch_id = ?",
                (batch_id,),
            ).fetchone()
        if row is None or row["status"] == "deleting":
            return None, False
        if datetime.now(timezone.utc) >= datetime.fromisoformat(row["expires_at"]):
            return None, True
        return BatchRecord.model_validate_json(row["payload_json"]), False

    def _update_batch(
        self,
        batch_id: str,
        updater: Callable[[BatchRecord], BatchRecord],
    ) -> tuple[BatchRecord | None, bool]:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT status, payload_json, expires_at FROM batches WHERE batch_id = ?",
                (batch_id,),
            ).fetchone()
            if row is None or row["status"] == "deleting":
                return None, False
            if datetime.now(timezone.utc) >= datetime.fromisoformat(row["expires_at"]):
                return None, True
            batch = BatchRecord.model_validate_json(row["payload_json"])
            updated = updater(batch.model_copy(deep=True))
            self._set_document_cache_keys(updated)
            connection.execute(
                """
                UPDATE batches SET status=?, preset_id=?, competencia_referencia=?,
                    telefone_whatsapp=?, payload_json=?, batch_dir=?, created_at=?,
                    expires_at=?
                WHERE batch_id=?
                """,
                (
                    updated.status.value,
                    updated.preset_id,
                    updated.competencia_referencia,
                    updated.telefone_whatsapp,
                    updated.model_dump_json(),
                    updated.batch_dir,
                    updated.created_at.isoformat(),
                    updated.expires_at.isoformat(),
                    updated.batch_id,
                ),
            )
            connection.execute(
                "DELETE FROM documents WHERE batch_id = ?", (batch_id,)
            )
            connection.executemany(
                """
                INSERT INTO documents (
                    doc_id, batch_id, sha256, cache_key, status, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        f"{batch_id}:{document.doc_id}",
                        batch_id,
                        document.sha256,
                        document.cache_key,
                        document.status.value,
                        document.model_dump_json(),
                    )
                    for document in updated.documentos
                ],
            )
            return updated.model_copy(deep=True), False

    def _delete_batch(self, batch_id: str, purge_cache: bool) -> bool:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT batch_dir FROM batches WHERE batch_id = ?", (batch_id,)
            ).fetchone()
            if row is None:
                return False
            connection.execute(
                "UPDATE batches SET status = 'deleting' WHERE batch_id = ?",
                (batch_id,),
            )
            cache_keys = [
                item["cache_key"]
                for item in connection.execute(
                    "SELECT cache_key FROM documents WHERE batch_id = ?", (batch_id,)
                )
                if item["cache_key"]
            ]
            batch_dir = row["batch_dir"]

        try:
            shutil.rmtree(batch_dir)
        except FileNotFoundError:
            pass
        except OSError as exc:
            logger.error(
                json.dumps(
                    {
                        "event": "batch_delete_disk_failed",
                        "error_type": type(exc).__name__,
                    }
                )
            )
            raise

        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM documents WHERE batch_id = ?", (batch_id,))
            connection.execute("DELETE FROM batches WHERE batch_id = ?", (batch_id,))
            if purge_cache:
                for cache_key in cache_keys:
                    connection.execute(
                        """
                        DELETE FROM classification_cache
                        WHERE cache_key = ?
                          AND NOT EXISTS (
                              SELECT 1 FROM documents WHERE cache_key = ?
                          )
                        """,
                        (cache_key, cache_key),
                    )
        return True

    def _batches_to_reconcile(self) -> list[str]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT batch_id FROM batches
                WHERE status = 'deleting' OR expires_at <= ?
                """,
                (now,),
            ).fetchall()
        return [row["batch_id"] for row in rows]

    def _purge_orphan_dirs(self) -> int:
        now = time.time()
        with self._connect() as connection:
            rows = connection.execute("SELECT batch_dir FROM batches").fetchall()
        known_dirs = {Path(row["batch_dir"]).resolve() for row in rows}
        removed = 0
        for child in self._base_dir.iterdir():
            if not child.is_dir() or child.resolve() in known_dirs:
                continue
            try:
                if now - child.stat().st_mtime < self._ttl_seconds:
                    continue
                shutil.rmtree(child)
            except FileNotFoundError:
                pass
            except OSError as exc:
                logger.error(
                    json.dumps(
                        {
                            "event": "orphan_batch_disk_cleanup_failed",
                            "error_type": type(exc).__name__,
                        }
                    )
                )
            else:
                removed += 1
        return removed
