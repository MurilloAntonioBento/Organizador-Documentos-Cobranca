from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf


class PDFReadError(Exception):
    """Erro seguro e estático ao abrir/ler um PDF."""

    def __init__(self, user_message: str, retryable: bool = False) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.retryable = retryable


@dataclass(frozen=True)
class PDFExtractionResult:
    mode: str  # "text" | "multimodal"
    text: str | None
    text_hash: str | None


def _count_alnum(text: str) -> int:
    return sum(1 for ch in text if ch.isalnum())


def normalize_text_for_hash(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def extract_pdf_content(
    pdf_path: Path,
    min_chars: int = 50,
    max_chars: int = 25000,
    max_pages: int = 20,
) -> PDFExtractionResult:
    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        raise PDFReadError(
            "PDF corrompido ou ilegível; envie uma cópia válida.",
            retryable=False,
        ) from exc

    try:
        if doc.is_encrypted:
            raise PDFReadError(
                "PDF protegido por senha; envie uma versão desbloqueada.",
                retryable=False,
            )

        if doc.page_count > max_pages:
            raise PDFReadError(
                "PDF excede o limite máximo de 20 páginas.",
                retryable=False,
            )

        parts: list[str] = []
        total_len = 0
        for page_number in range(doc.page_count):
            page = doc.load_page(page_number)
            page_text = page.get_text("text") or ""
            if page_text:
                parts.append(page_text)
                total_len += len(page_text)
                if total_len >= max_chars:
                    break

        combined = "\n".join(parts).strip()
        if _count_alnum(combined) >= min_chars:
            truncated = combined[:max_chars]
            norm = normalize_text_for_hash(truncated)
            text_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            return PDFExtractionResult(mode="text", text=truncated, text_hash=text_hash)

        return PDFExtractionResult(mode="multimodal", text=None, text_hash=None)
    finally:
        doc.close()
