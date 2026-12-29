from __future__ import annotations

from app.domain.sanitizer import (
    is_os_junk_entry,
    is_unsafe_archive_path,
    sanitize_client_name,
    sanitize_filename_preserving_ext,
    sanitize_segment,
    slug_key,
)


def test_ING_02_is_os_junk_entry_detects_macos_and_windows_metadata() -> None:
    assert is_os_junk_entry("__MACOSX/docs/._nota.pdf") is True
    assert is_os_junk_entry("docs/.DS_Store") is True
    assert is_os_junk_entry("Thumbs.db") is True
    assert is_os_junk_entry("docs/nota_fiscal.pdf") is False


def test_ING_04_is_unsafe_archive_path_blocks_traversal_windows_and_null() -> None:
    assert is_unsafe_archive_path("../evil.pdf") is True
    assert is_unsafe_archive_path("docs/../../evil.pdf") is True
    assert is_unsafe_archive_path("/etc/passwd") is True
    assert is_unsafe_archive_path("C:\\Windows\\win.ini") is True
    assert is_unsafe_archive_path("\\\\server\\share\\file.pdf") is True
    assert is_unsafe_archive_path("docs/file\x00.pdf") is True
    assert is_unsafe_archive_path("docs/cliente/nota.pdf") is False


def test_EXP_02_sanitize_helpers_clean_reserved_chars_and_preserve_ext() -> None:
    assert sanitize_segment('Cliente: A/B* "LTDA"?') == "Cliente A_B LTDA"
    assert sanitize_segment("../..", fallback="cliente") == "cliente"
    assert sanitize_filename_preserving_ext("2026-12_ClienteA_NF.pdf", ".pdf") == "2026-12_ClienteA_NF.pdf"
    assert sanitize_filename_preserving_ext("../hack.pdf", ".pdf") is None
    assert sanitize_filename_preserving_ext("nota.exe", ".pdf") is None
    assert sanitize_filename_preserving_ext("", ".pdf") is None
    assert sanitize_client_name("Padaria Sol LTDA") == "Padaria Sol LTDA"
    assert sanitize_client_name("Cliente/Ruim") is None
    assert slug_key("Padaria São Sol — LTDA.") == "padaria-sao-sol-ltda"


def test_SEC_02_sanitize_segment_removes_controls_and_caps_length() -> None:
    sanitized = sanitize_segment("\x01" + ("Cliente " * 30), max_len=120)

    assert len(sanitized) <= 120
    assert all(ord(character) >= 32 for character in sanitized)
