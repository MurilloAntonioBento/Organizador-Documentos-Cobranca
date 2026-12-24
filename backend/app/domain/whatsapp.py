from __future__ import annotations

from app.schemas import ChecklistClienteResponse, DocumentoRecord


def _format_competencia_br(competencia: str) -> str:
    parts = competencia.split("-")
    if len(parts) == 2:
        return f"{parts[1]}/{parts[0]}"
    return competencia


def build_whatsapp_message(
    cliente_identificado: str,
    competencia_referencia: str,
    checklist: ChecklistClienteResponse,
    documentos: list[DocumentoRecord],
) -> str:
    comp_br = _format_competencia_br(competencia_referencia)
    lines: list[str] = [
        f"Olá, {cliente_identificado}! 👋",
        "",
        f"Conferimos os documentos da competência *{comp_br}*:",
        "",
    ]

    ok_items = [item for item in checklist.itens if item.status == "OK"]
    if ok_items:
        for item in ok_items:
            lines.append(f"✅ {item.categoria.value} ({item.quantidade})")
    else:
        lines.append("Nenhum item obrigatório do checklist recebido ainda.")

    lines.append("")
    if checklist.pendencias:
        lines.append("Pendências para fechamento:")
        for cat in checklist.pendencias:
            lines.append(f"⏳ {cat.value}")
    else:
        lines.append("✅ Dossiê completo para esta competência!")

    alert_docs = [doc for doc in documentos if doc.alerta.ativo and doc.alerta.mensagem]
    if alert_docs:
        lines.append("")
        lines.append("⚠️ Atenção:")
        for doc in alert_docs:
            lines.append(f"- {doc.arquivo_original}: {doc.alerta.mensagem}")

    if checklist.pendencias:
        lines.append("")
        lines.append("Pode nos enviar o(s) item(ns) pendente(s) assim que possível? Obrigado!")
    else:
        lines.append("")
        lines.append("Obrigado pelo envio organizado!")

    return "\n".join(lines)
