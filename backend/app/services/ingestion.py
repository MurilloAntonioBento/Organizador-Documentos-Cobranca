from __future__ import annotations

import hashlib
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.config import Settings
from app.schemas import DocumentStatus, DocumentoRecord

SUPPORTED_EXTENSIONS = {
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


async def ingest_uploads_basic(
    files: list[UploadFile],
    base_dir: Path,
    settings: Settings,
) -> IngestionResult:
    """Ingestão base para S1 (ING-01); S2 adiciona .zip, pastas, Zip-Slip, magic bytes e limites completos."""
    batch_id = str(uuid.uuid4())
    batch_dir = base_dir / batch_id
    batch_dir.mkdir(parents=True, exist_ok=True)
    documentos: list[DocumentoRecord] = []

    try:
        for upload in files:
            original_name = (upload.filename or "arquivo").strip()
            ext = Path(original_name).suffix.lower()
            doc_id = f"d{len(documentos) + 1}"

            if ext not in SUPPORTED_EXTENSIONS:
                documentos.append(
                    DocumentoRecord(
                        doc_id=doc_id,
                        arquivo_original=original_name,
                        status=DocumentStatus.SKIPPED,
                        erro_motivo=f"Formato não suportado ({ext or 'sem extensão'}). Aceitos: .pdf, .png, .jpg, .jpeg, .zip.",
                    )
                )
                continue

            data = await upload.read()
            if len(data) > settings.max_file_bytes:
                raise IngestionError(413, "Arquivo excede o limite de 20 MB.")

            target_path = batch_dir / f"{doc_id}{ext}"
            target_path.write_bytes(data)
            sha256 = hashlib.sha256(data).hexdigest()

            documentos.append(
                DocumentoRecord(
                    doc_id=doc_id,
                    arquivo_original=original_name,
                    sha256=sha256,
                    status=DocumentStatus.PENDING,
                    stored_path=str(target_path),
                    mime_type=SUPPORTED_EXTENSIONS[ext],
                    extension=ext,
                )
            )

        valid_count = sum(1 for d in documentos if d.status == DocumentStatus.PENDING)
        if valid_count == 0:
            raise IngestionError(400, "Nenhum arquivo válido suportado foi encontrado no envio.")

        documentos.sort(key=lambda item: item.arquivo_original.lower())
        return IngestionResult(batch_id=batch_id, batch_dir=batch_dir, documentos=documentos)
    except Exception:
        shutil.rmtree(batch_dir, ignore_errors=True)
        raise
