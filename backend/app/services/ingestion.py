from __future__ import annotations

import hashlib
import io
import json
import logging
import shutil
import stat
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.config import Settings
from app.domain.sanitizer import (
    is_os_junk_entry,
    is_unsafe_archive_path,
    normalize_relative_display_path,
)
from app.schemas import DocumentStatus, DocumentoRecord

logger = logging.getLogger("organizador.ingestion")

CHUNK_SIZE = 64 * 1024

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


class IngestionError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@dataclass
class IngestionResult:
    batch_id: str
    batch_dir: Path
    documentos: list[DocumentoRecord]


def detect_magic_mime(header: bytes) -> str | None:
    if header.startswith(b"%PDF-"):
        return "application/pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def _ext_matches_mime(ext: str, mime: str | None) -> bool:
    if mime is None:
        return False
    expected = SUPPORTED_EXTENSIONS.get(ext)
    return expected == mime


def _log_security_event(batch_id: str, reason: str) -> None:
    logger.warning(json.dumps({"batch_id": batch_id, "event": "unsafe_entry_blocked", "reason": reason}))


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise IngestionError(413, "Arquivo excede o limite de 20 MB por arquivo.")
        chunks.append(chunk)
    return b"".join(chunks)


def _write_validated_file(
    batch_dir: Path,
    doc_id: str,
    original_name: str,
    ext: str,
    data: bytes,
) -> DocumentoRecord:
    target_path = batch_dir / f"{doc_id}{ext}"
    target_path.write_bytes(data)
    sha256 = hashlib.sha256(data).hexdigest()
    return DocumentoRecord(
        doc_id=doc_id,
        arquivo_original=normalize_relative_display_path(original_name),
        sha256=sha256,
        status=DocumentStatus.PENDING,
        stored_path=str(target_path),
        mime_type=SUPPORTED_EXTENSIONS[ext],
        extension=ext,
    )


async def ingest_uploads(
    files: list[UploadFile],
    base_dir: Path,
    settings: Settings,
) -> IngestionResult:
    batch_id = str(uuid.uuid4())
    batch_dir = base_dir / batch_id
    batch_dir.mkdir(parents=True, exist_ok=True)
    documentos: list[DocumentoRecord] = []
    total_uncompressed = 0
    total_raw_request = 0
    valid_count = 0

    def next_doc_id() -> str:
        return f"d{len(documentos) + 1}"

    def add_skipped(display_name: str, reason: str) -> None:
        documentos.append(
            DocumentoRecord(
                doc_id=next_doc_id(),
                arquivo_original=normalize_relative_display_path(display_name),
                status=DocumentStatus.SKIPPED,
                erro_motivo=reason,
            )
        )

    try:
        for upload in files:
            raw_filename = (upload.filename or "arquivo").strip()
            ext = Path(raw_filename).suffix.lower()

            if is_os_junk_entry(raw_filename):
                await upload.read()
                continue

            data = await _read_upload_bounded(upload, settings.max_file_bytes)
            total_raw_request += len(data)
            if total_raw_request > settings.max_request_bytes:
                raise IngestionError(413, "Envio excede o limite total de 120 MB brutos.")

            if is_unsafe_archive_path(raw_filename):
                _log_security_event(batch_id, "unsafe_upload_filename")
                add_skipped(raw_filename, "Caminho de arquivo inseguro bloqueado.")
                continue

            if ext == ".zip":
                _ingest_zip_bytes(
                    batch_id=batch_id,
                    zip_bytes=data,
                    batch_dir=batch_dir,
                    settings=settings,
                    documentos=documentos,
                    state={
                        "total_uncompressed": total_uncompressed,
                        "valid_count": valid_count,
                    },
                    add_skipped=add_skipped,
                    next_doc_id=next_doc_id,
                )
                # Sincroniza contadores após processar o arquivo .zip.
                valid_count = sum(1 for d in documentos if d.status == DocumentStatus.PENDING)
                total_uncompressed = sum(
                    Path(d.stored_path).stat().st_size
                    for d in documentos
                    if d.status == DocumentStatus.PENDING and d.stored_path
                )
                continue

            if ext not in SUPPORTED_EXTENSIONS:
                add_skipped(
                    raw_filename,
                    f"Formato não suportado ({ext or 'sem extensão'}). Aceitos: .pdf, .png, .jpg, .jpeg, .zip.",
                )
                continue

            detected_mime = detect_magic_mime(data[:16])
            if not _ext_matches_mime(ext, detected_mime):
                add_skipped(
                    raw_filename,
                    f"Assinatura do arquivo não corresponde ao formato ({ext}).",
                )
                continue

            total_uncompressed += len(data)
            if total_uncompressed > settings.max_batch_uncompressed_bytes:
                raise IngestionError(413, "Lote excede o limite de 100 MB descompactados.")

            valid_count += 1
            if valid_count > settings.max_files_per_batch:
                raise IngestionError(413, "Lote excede o limite de 50 arquivos válidos.")

            documentos.append(
                _write_validated_file(batch_dir, next_doc_id(), raw_filename, ext, data)
            )

        if valid_count == 0:
            raise IngestionError(400, "Nenhum arquivo válido suportado foi encontrado no envio.")

        documentos.sort(key=lambda item: item.arquivo_original.lower())
        return IngestionResult(batch_id=batch_id, batch_dir=batch_dir, documentos=documentos)
    except Exception:
        shutil.rmtree(batch_dir, ignore_errors=True)
        raise


def _ingest_zip_bytes(
    *,
    batch_id: str,
    zip_bytes: bytes,
    batch_dir: Path,
    settings: Settings,
    documentos: list[DocumentoRecord],
    state: dict[str, int],
    add_skipped,
    next_doc_id,
) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r")
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError):
        raise IngestionError(400, "Arquivo .zip corrompido ou inválido.")

    with zf:
        infos = zf.infolist()
        if len(infos) > settings.max_zip_raw_entries:
            raise IngestionError(
                413,
                "Arquivo .zip excede o limite de 200 entradas brutas.",
            )

        for info in infos:
            entry_name = info.filename
            if info.is_dir():
                continue

            if is_os_junk_entry(entry_name):
                continue

            if info.flag_bits & 0x1:
                raise IngestionError(
                    400,
                    "Arquivo .zip protegido por senha não é suportado.",
                )

            if is_unsafe_archive_path(entry_name) or _is_symlink(info):
                _log_security_event(batch_id, "zip_slip_or_symlink")
                add_skipped(entry_name, "Entrada insegura bloqueada no .zip.")
                continue

            entry_ext = Path(entry_name).suffix.lower()
            if entry_ext == ".zip":
                add_skipped(entry_name, "Arquivos .zip aninhados não são suportados.")
                continue

            if entry_ext not in SUPPORTED_EXTENSIONS:
                add_skipped(
                    entry_name,
                    f"Formato não suportado ({entry_ext or 'sem extensão'}). Aceitos: .pdf, .png, .jpg, .jpeg.",
                )
                continue

            try:
                with zf.open(info, mode="r") as member:
                    chunks: list[bytes] = []
                    entry_size = 0
                    while True:
                        chunk = member.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        entry_size += len(chunk)
                        if entry_size > settings.max_file_bytes:
                            raise IngestionError(
                                413,
                                "Arquivo dentro do .zip excede o limite de 20 MB.",
                            )
                        state["total_uncompressed"] += len(chunk)
                        if state["total_uncompressed"] > settings.max_batch_uncompressed_bytes:
                            raise IngestionError(
                                413,
                                "Lote excede o limite de 100 MB descompactados.",
                            )
                        chunks.append(chunk)
                    data = b"".join(chunks)
            except RuntimeError:
                raise IngestionError(
                    400,
                    "Arquivo .zip protegido por senha não é suportado.",
                )
            except zipfile.BadZipFile:
                raise IngestionError(400, "Arquivo .zip corrompido ou ilegível.")

            detected_mime = detect_magic_mime(data[:16])
            if not _ext_matches_mime(entry_ext, detected_mime):
                state["total_uncompressed"] -= len(data)
                add_skipped(
                    entry_name,
                    f"Assinatura do arquivo não corresponde ao formato ({entry_ext}).",
                )
                continue

            state["valid_count"] += 1
            if state["valid_count"] > settings.max_files_per_batch:
                raise IngestionError(413, "Lote excede o limite de 50 arquivos válidos.")

            documentos.append(
                _write_validated_file(batch_dir, next_doc_id(), entry_name, entry_ext, data)
            )
