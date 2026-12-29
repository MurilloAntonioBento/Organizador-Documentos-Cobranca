from __future__ import annotations

import re
import unicodedata
from pathlib import Path, PurePosixPath, PureWindowsPath

INVALID_CHARS_RE = re.compile(r'[<>:"|?*\x00-\x1f]')
MULTI_SPACE_RE = re.compile(r"\s+")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def is_os_junk_entry(raw_path: str) -> bool:
    normalized = raw_path.replace("\\", "/")
    parts = [p for p in normalized.split("/") if p]
    if not parts:
        return True
    name = parts[-1].lower()
    if name in (".ds_store", "thumbs.db", "desktop.ini"):
        return True
    if any(p.lower() == "__macosx" for p in parts):
        return True
    return False


def is_unsafe_archive_path(raw_path: str) -> bool:
    if not raw_path or "\x00" in raw_path:
        return True
    win = PureWindowsPath(raw_path)
    if win.is_absolute() or win.drive or raw_path.startswith("\\\\"):
        return True
    posix_str = raw_path.replace("\\", "/")
    posix = PurePosixPath(posix_str)
    if posix.is_absolute():
        return True
    parts = posix_str.split("/")
    if any(part == ".." for part in parts):
        return True
    return False


def sanitize_segment(value: str, fallback: str = "item", max_len: int = 120) -> str:
    cleaned = INVALID_CHARS_RE.sub("", value)
    cleaned = cleaned.replace("..", "")
    cleaned = cleaned.replace("/", "_").replace("\\", "_")
    cleaned = MULTI_SPACE_RE.sub(" ", cleaned).strip(" ._")
    cleaned = cleaned[:max_len].rstrip(" ._")
    return cleaned or fallback[:max_len]


def slug_key(value: str) -> str:
    nfkd = unicodedata.normalize("NFKD", value or "")
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    slug = NON_ALNUM_RE.sub("-", ascii_str.lower()).strip("-")
    return slug or "cliente-nao-identificado"


def sanitize_filename_preserving_ext(filename: str, expected_ext: str) -> str | None:
    """Valida nome_sugerido editado pelo usuário mantendo extensão original.

    Retorna None se o valor for inválido (vazio, separadores, travessia ou extensão divergente).
    """
    if not filename or "\x00" in filename:
        return None
    if "/" in filename or "\\" in filename or ".." in filename:
        return None
    if INVALID_CHARS_RE.search(filename):
        return None
    stripped = filename.strip()
    if not stripped:
        return None
    expected = expected_ext.lower()
    if not stripped.lower().endswith(expected):
        return None
    stem = stripped[: -len(expected)].strip(" .")
    if not stem:
        return None
    return f"{stem}{expected}"


def sanitize_client_name(name: str) -> str | None:
    if not name or "\x00" in name:
        return None
    if "/" in name or "\\" in name or ".." in name:
        return None
    if INVALID_CHARS_RE.search(name):
        return None
    cleaned = MULTI_SPACE_RE.sub(" ", name).strip()
    return cleaned or None


def sanitize_phone(raw: str | None) -> str | None:
    if raw is None:
        return None
    digits = re.sub(r"\D+", "", raw)
    return digits or None


def normalize_relative_display_path(raw_path: str) -> str:
    return raw_path.replace("\\", "/").lstrip("/") or Path(raw_path).name or "arquivo"
