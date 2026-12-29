from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.domain.rules import recompute_batch, should_require_review
from app.schemas import (
    BatchRecord,
    BatchStatus,
    CategoriaDocumento,
    DocumentoRecord,
    DocumentStatus,
    MetricasBatchResponse,
    ProgressoBatchResponse,
)


def _make_batch(docs: list[DocumentoRecord], preset_id: str = "simples_nacional") -> BatchRecord:
    now = datetime.now(timezone.utc)
    return BatchRecord(
        batch_id="b1",
        status=BatchStatus.PROCESSING,
        preset_id=preset_id,
        competencia_referencia="2026-12",
        progresso=ProgressoBatchResponse(total=len(docs), concluidos=len(docs)),
        metricas=MetricasBatchResponse(),
        documentos=docs,
        created_at=now,
        expires_at=now + timedelta(hours=24),
        batch_dir="/tmp/b1",
    )


def test_PROC_06_detects_exact_sha256_duplicate_and_allows_distinct_invoices() -> None:
    docs = [
        DocumentoRecord(
            doc_id="d1",
            arquivo_original="nf1.pdf",
            sha256="same-hash",
            extraction_mode="text",
            status=DocumentStatus.CLASSIFIED,
            cliente_identificado="Padaria Sol LTDA",
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia="2026-12",
            nome_sugerido="2026-12_PadariaSol_NF1.pdf",
            confianca=95,
            justificativa="NF 1",
            extension=".pdf",
        ),
        DocumentoRecord(
            doc_id="d2",
            arquivo_original="nf1_copia.pdf",
            sha256="same-hash",
            extraction_mode="text",
            status=DocumentStatus.CLASSIFIED,
            cliente_identificado="Padaria Sol LTDA",
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia="2026-12",
            nome_sugerido="2026-12_PadariaSol_NF1.pdf",
            confianca=95,
            justificativa="NF 1 copia",
            extension=".pdf",
        ),
        DocumentoRecord(
            doc_id="d3",
            arquivo_original="nf2.pdf",
            sha256="other-hash",
            text_hash="other-text",
            extraction_mode="text",
            status=DocumentStatus.CLASSIFIED,
            cliente_identificado="Padaria Sol LTDA",
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia="2026-12",
            nome_sugerido="2026-12_PadariaSol_NF2.pdf",
            confianca=95,
            justificativa="NF 2 legitima",
            extension=".pdf",
        ),
    ]
    result = recompute_batch(_make_batch(docs))
    by_id = {d.doc_id: d for d in result.documentos}

    assert by_id["d1"].alerta.ativo is True
    assert "duplicidade" in by_id["d1"].alerta.tipos
    assert "nf1_copia.pdf" in (by_id["d1"].alerta.mensagem or "")
    assert by_id["d2"].alerta.ativo is True
    assert "duplicidade" in by_id["d2"].alerta.tipos
    # Segunda nota distinta do mesmo cliente e competência não gera falso positivo.
    assert by_id["d3"].alerta.ativo is False


def test_PROC_06_PROC_07_combines_extrato_duplicate_and_competencia_divergente() -> None:
    docs = [
        DocumentoRecord(
            doc_id="d1",
            arquivo_original="ext_nov_a.pdf",
            sha256="h1",
            extraction_mode="multimodal",
            status=DocumentStatus.CLASSIFIED,
            cliente_identificado="Padaria Sol LTDA",
            categoria=CategoriaDocumento.EXTRATO,
            competencia="2026-11",
            nome_sugerido="2026-11_PadariaSol_Extrato.pdf",
            confianca=90,
            justificativa="Extrato nov",
            extension=".pdf",
        ),
        DocumentoRecord(
            doc_id="d2",
            arquivo_original="ext_nov_b.pdf",
            sha256="h2",
            extraction_mode="multimodal",
            status=DocumentStatus.NEEDS_REVIEW,
            cliente_identificado="padaria sol ltda",
            categoria=CategoriaDocumento.EXTRATO,
            competencia="2026-11",
            nome_sugerido="2026-11_PadariaSol_Extrato2.pdf",
            confianca=75,
            justificativa="Extrato nov 2",
            extension=".pdf",
        ),
    ]
    result = recompute_batch(_make_batch(docs))
    assert len(result.checklists) == 1
    for doc in result.documentos:
        assert doc.alerta.ativo is True
        assert set(doc.alerta.tipos) == {"duplicidade", "competencia_divergente"}
        assert "mês anterior" in (doc.alerta.mensagem or "")


def test_BUG_01_requires_review_for_unknown_client_even_with_high_confidence() -> None:
    doc = DocumentoRecord(
        doc_id="d1",
        arquivo_original="nota.pdf",
        status=DocumentStatus.CLASSIFIED,
        cliente_identificado="Cliente Não Identificado",
        categoria=CategoriaDocumento.NOTA_FISCAL,
        competencia="2026-12",
        nome_sugerido="2026-12_Cliente_NotaFiscal.pdf",
        confianca=99,
        extension=".pdf",
    )

    assert should_require_review(doc) is True


def test_BUG_01_requires_review_for_missing_or_invalid_essential_fields() -> None:
    base = DocumentoRecord(
        doc_id="d1",
        arquivo_original="nota.pdf",
        status=DocumentStatus.CLASSIFIED,
        cliente_identificado="Empresa Alfa",
        categoria=CategoriaDocumento.NOTA_FISCAL,
        competencia="2026-12",
        nome_sugerido="2026-12_EmpresaAlfa_NotaFiscal.pdf",
        confianca=99,
        extension=".pdf",
    )

    invalid_docs = [
        base.model_copy(update={"cliente_identificado": ""}),
        base.model_copy(update={"categoria": None}),
        base.model_copy(update={"competencia": "2026-13"}),
        base.model_copy(update={"nome_sugerido": "../nota.pdf"}),
        base.model_copy(update={"extension": ""}),
    ]

    assert all(should_require_review(doc) for doc in invalid_docs)
