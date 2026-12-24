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
        fallback_models=["gemini-fallback"], max_retries=0,
    )
    models = UnauthorizedModels()
    classifier._client = SimpleNamespace(models=models)

    try:
        asyncio.run(classifier.classify_text("doc.pdf", "conteudo", "2026-12"))
        assert False, "expected ClassifierError"
    except ClassifierError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    assert models.called == ["gemini-primary"]
