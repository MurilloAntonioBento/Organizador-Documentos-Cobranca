from __future__ import annotations

from app.domain.whatsapp import build_whatsapp_message
from app.schemas import (
    AlertaDocumentoAPI,
    CategoriaDocumento,
    ChecklistClienteResponse,
    ChecklistItemResponse,
    DocumentoRecord,
    DocumentStatus,
)


def test_WA_01_builds_whatsapp_message_with_received_pending_and_alerts() -> None:
    checklist = ChecklistClienteResponse(
        cliente_identificado="Padaria Sol LTDA",
        itens=[
            ChecklistItemResponse(categoria=CategoriaDocumento.NOTA_FISCAL, status="OK", quantidade=2),
            ChecklistItemResponse(categoria=CategoriaDocumento.EXTRATO, status="Pendente", quantidade=0),
            ChecklistItemResponse(categoria=CategoriaDocumento.COMPROVANTE, status="OK", quantidade=1),
        ],
        pendencias=[CategoriaDocumento.EXTRATO],
    )
    docs = [
        DocumentoRecord(
            doc_id="d1",
            arquivo_original="recibo_nov.jpg",
            status=DocumentStatus.NEEDS_REVIEW,
            alerta=AlertaDocumentoAPI(
                ativo=True,
                tipos=["competencia_divergente"],
                mensagem="Competência 2026-11 diverge da referência 2026-12 (mês anterior).",
            ),
        )
    ]

    msg = build_whatsapp_message("Padaria Sol LTDA", "2026-12", checklist, docs)
    assert "Padaria Sol LTDA" in msg
    assert "12/2026" in msg
    assert "✅ Nota Fiscal (2)" in msg
    assert "✅ Comprovante (1)" in msg
    assert "⏳ Extrato" in msg
    assert "⚠️ Atenção:" in msg
    assert "recibo_nov.jpg" in msg


def test_WA_01_builds_whatsapp_message_when_checklist_complete() -> None:
    checklist = ChecklistClienteResponse(
        cliente_identificado="Mercado Luz",
        itens=[
            ChecklistItemResponse(categoria=CategoriaDocumento.NOTA_FISCAL, status="OK", quantidade=1),
        ],
        pendencias=[],
    )
    msg = build_whatsapp_message("Mercado Luz", "2026-12", checklist, [])
    assert "Dossiê completo" in msg
    assert "⏳" not in msg
