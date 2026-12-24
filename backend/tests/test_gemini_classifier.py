from types import SimpleNamespace

import asyncio

from app.services.gemini_classifier import ClassifierError, GeminiClassifier


class ApiError(Exception):
    code = 404


class Models:
    def __init__(self):
        self.called = []

    def generate_content(self, *, model, **kwargs):
        self.called.append(model)
        if model == "gemini-primary":
            raise ApiError("model not found")
        return SimpleNamespace(text=(
            '{"cliente_identificado":"Cliente X","categoria":"Outros",'
            '"competencia":"2026-12","nome_sugerido":"2026-12_ClienteX_Outros.pdf",'
            '"confianca":90,"justificativa":"Documento identificado."}'
        ))


def test_uses_fallback_model_when_primary_is_unavailable():
    classifier = GeminiClassifier(
        "test-key", model="gemini-primary",
        fallback_models=["gemini-fallback"], max_retries=0,
    )
    models = Models()
    classifier._client = SimpleNamespace(models=models)

    result = asyncio.run(classifier.classify_text("doc.pdf", "conteudo", "2026-12"))

    assert result.cliente_identificado == "Cliente X"
    assert models.called == ["gemini-primary", "gemini-fallback"]


def test_reports_invalid_api_key_without_retrying_other_models():
    class UnauthorizedError(Exception):
        code = 401

    class UnauthorizedModels:
        def __init__(self):
            self.called = []

        def generate_content(self, *, model, **kwargs):
            self.called.append(model)
            raise UnauthorizedError("API key not valid")

    classifier = GeminiClassifier(
        "test-key", model="gemini-primary",
        fallback_models=["gemini-fallback"], max_retries=2,
    )
    models = UnauthorizedModels()
    classifier._client = SimpleNamespace(models=models)

    try:
        asyncio.run(classifier.classify_text("doc.pdf", "conteudo", "2026-12"))
        assert False, "expected ClassifierError"
    except ClassifierError as exc:
        assert "GEMINI_API_KEY" in exc.user_message
        assert exc.retryable is False
    assert models.called == ["gemini-primary"]


def test_classify_bytes_sends_inline_pdf_part_and_parses_json():
    from google.genai import types

    class Models:
        def __init__(self):
            self.contents = None

        def generate_content(self, *, model, contents, config):
            self.contents = contents
            assert config.response_mime_type == "application/json"
            return SimpleNamespace(text=(
                '{"cliente_identificado":"Padaria Sol LTDA","categoria":"Nota Fiscal",'
                '"competencia":"2026-12","nome_sugerido":"2026-12_PadariaSol_NotaFiscal.pdf",'
                '"confianca":95,"justificativa":"DANFE identificada."}'
            ))

    classifier = GeminiClassifier("test-key", model="gemini-primary", max_retries=0)
    models = Models()
    classifier._client = SimpleNamespace(models=models)

    pdf_bytes = b"%PDF-1.4\n%teste"
    result = asyncio.run(
        classifier.classify_bytes("scan_01.pdf", pdf_bytes, "application/pdf", "2026-12")
    )

    assert result.cliente_identificado == "Padaria Sol LTDA"
    assert result.categoria.value == "Nota Fiscal"
    assert len(models.contents) == 2
    part = models.contents[1]
    assert isinstance(part, types.Part)
    assert part.inline_data is not None
    assert part.inline_data.mime_type == "application/pdf"
    assert part.inline_data.data == pdf_bytes
