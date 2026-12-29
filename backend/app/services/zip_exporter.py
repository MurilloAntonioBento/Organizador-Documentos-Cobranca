from __future__ import annotations

import io
import zipfile
from pathlib import Path

from app.domain.rules import VALID_STATUSES, group_valid_docs_by_client
from app.domain.sanitizer import sanitize_segment
from app.schemas import BatchRecord


def build_organized_zip(batch: BatchRecord) -> bytes:
    """Gera o arquivo .zip organizado por pasta de cliente com nomes editados/sugeridos.

    Resolve colisões de nome de arquivo com sufixo _dup2, _dup3 etc. antes da extensão.
    """
    valid_docs = [
        d for d in batch.documentos if d.status in VALID_STATUSES and d.stored_path
    ]
    buffer = io.BytesIO()
    used_paths_lower: set[str] = set()
    used_folder_names: dict[str, str] = {}

    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for client_key, display_name, docs in group_valid_docs_by_client(valid_docs):
            base_folder = sanitize_segment(display_name, fallback="ClienteNaoIdentificado")
            folder_name = base_folder
            folder_counter = 2
            while (
                folder_name.lower() in used_folder_names
                and used_folder_names[folder_name.lower()] != client_key
            ):
                folder_suffix = f"_{folder_counter}"
                folder_name = (
                    f"{base_folder[: 120 - len(folder_suffix)].rstrip(' ._')}"
                    f"{folder_suffix}"
                )
                folder_counter += 1
            used_folder_names[folder_name.lower()] = client_key

            for doc in docs:
                src_path = Path(doc.stored_path or "")
                if not src_path.exists():
                    continue

                ext = (doc.extension or src_path.suffix).lower()
                raw_target = doc.nome_sugerido or f"{doc.doc_id}{ext}"
                sanitized_name = sanitize_segment(
                    raw_target,
                    fallback=f"{doc.doc_id}{ext}",
                    max_len=max(len(raw_target), len(doc.doc_id) + len(ext)),
                )
                if not sanitized_name.lower().endswith(ext):
                    sanitized_name = f"{sanitized_name}{ext}"

                stem = sanitized_name[: -len(ext)] if ext else sanitized_name
                stem = stem[:120].rstrip(" ._") or doc.doc_id[:120]
                sanitized_name = f"{stem}{ext}"
                candidate = f"{folder_name}/{sanitized_name}"
                dup_idx = 2
                while candidate.lower() in used_paths_lower:
                    candidate = f"{folder_name}/{stem}_dup{dup_idx}{ext}"
                    dup_idx += 1

                used_paths_lower.add(candidate.lower())
                zf.writestr(candidate, src_path.read_bytes())

    return buffer.getvalue()
