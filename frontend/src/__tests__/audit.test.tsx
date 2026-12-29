import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AuditTable } from "../components/AuditTable";
import type { DocumentoItem } from "../types/batch";

const SAMPLE_DOCS: DocumentoItem[] = [
  {
    doc_id: "d1",
    arquivo_original: "recibo_borrado.jpg",
    sha256: "abc",
    extraction_mode: "multimodal",
    status: "needs_review",
    cliente_identificado: "Padaria Sol LTDA",
    categoria: "Comprovante",
    competencia: "2026-12",
    nome_sugerido: "2026-12_PadariaSol_Comprovante.jpg",
    confianca: 72,
    justificativa: "Imagem pouco nítida; data parcialmente legível.",
    alerta: { ativo: false, tipos: [], mensagem: null },
    retryable: false,
    erro_motivo: null,
  },
  {
    doc_id: "d2",
    arquivo_original: "timeout.pdf",
    sha256: "def",
    extraction_mode: "text",
    status: "error",
    cliente_identificado: null,
    categoria: null,
    competencia: null,
    nome_sugerido: null,
    confianca: null,
    justificativa: null,
    alerta: { ativo: false, tipos: [], mensagem: null },
    retryable: true,
    erro_motivo: "Tempo limite excedido ao consultar a API Gemini.",
  },
];

describe("AuditTable", () => {
  it("AUD-01 highlights low confidence badge in yellow and submits inline edit", async () => {
    const user = userEvent.setup();
    const onSaveEdit = vi.fn().mockResolvedValue(undefined);
    const onRetryDoc = vi.fn().mockResolvedValue(undefined);

    render(
      <AuditTable
        documentos={SAMPLE_DOCS}
        downloadUrl="/api/batches/b1/download"
        canDownload={true}
        onSaveEdit={onSaveEdit}
        onRetryDoc={onRetryDoc}
      />
    );

    const badge = screen.getByText("72%");
    expect(badge.className).toContain("amber");
    expect(
      screen.getByLabelText("Justificativa: Imagem pouco nítida; data parcialmente legível.")
    ).toBeInTheDocument();

    await user.click(screen.getByLabelText("Editar recibo_borrado.jpg"));
    const nameInput = screen.getByLabelText("Nome sugerido");
    await user.clear(nameInput);
    await user.type(nameInput, "2026-12_PadariaSol_Editado.jpg");
    await user.click(screen.getByLabelText("Salvar edição"));

    expect(onSaveEdit).toHaveBeenCalledWith(
      "d1",
      expect.objectContaining({ nome_sugerido: "2026-12_PadariaSol_Editado.jpg" })
    );
  });

  it("AUD-04 renders error reason and triggers retry only for retryable error", async () => {
    const user = userEvent.setup();
    const onRetryDoc = vi.fn().mockResolvedValue(undefined);

    render(
      <AuditTable
        documentos={SAMPLE_DOCS}
        downloadUrl="/api/batches/b1/download"
        canDownload={true}
        onSaveEdit={vi.fn()}
        onRetryDoc={onRetryDoc}
      />
    );

    expect(
      screen.getByText("Tempo limite excedido ao consultar a API Gemini.")
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Tentar novamente/i }));
    expect(onRetryDoc).toHaveBeenCalledWith("d2");
  });

  it("UI-01 keeps duplicate details behind a compact expandable badge", async () => {
    const user = userEvent.setup();
    const duplicateDoc = {
      ...SAMPLE_DOCS[0],
      alerta: {
        ativo: true,
        tipos: ["duplicidade" as const],
        mensagem: "Possível duplicidade com: " + "documento_repetido_".repeat(12) + ".",
      },
    };

    render(
      <AuditTable
        documentos={[duplicateDoc]}
        downloadUrl="/api/batches/b1/download"
        canDownload={true}
        onSaveEdit={vi.fn()}
        onRetryDoc={vi.fn()}
      />
    );

    const badge = screen.getByText("Duplicado");
    const details = badge.closest("details");
    expect(details).toBeInTheDocument();
    await user.click(badge);
    expect(details).toHaveAttribute("open");
  });

  it("UI-02 exposes mobile card labels and edit action without a wide table", () => {
    render(
      <AuditTable
        documentos={SAMPLE_DOCS.slice(0, 1)}
        downloadUrl="/api/batches/b1/download"
        canDownload={true}
        onSaveEdit={vi.fn()}
        onRetryDoc={vi.fn()}
      />
    );

    expect(document.querySelector(".audit-table")).toBeInTheDocument();
    expect(
      document.querySelector('td[data-label="COMPETÊNCIA"]')
    ).toBeInTheDocument();
    expect(
      document.querySelector('td[data-label="CONFIANÇA"]')
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Editar recibo_borrado.jpg" })
    ).toHaveClass("focus-visible:ring-2");
  });

  it("XCT-04 gives an accessible empty state and high-contrast alert badge", () => {
    const { rerender } = render(
      <AuditTable
        documentos={[]}
        downloadUrl="/api/batches/b1/download"
        canDownload={false}
        onSaveEdit={vi.fn()}
        onRetryDoc={vi.fn()}
      />
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      "Nenhum documento para exibir neste lote."
    );

    rerender(
      <AuditTable
        documentos={[
          {
            ...SAMPLE_DOCS[0],
            alerta: {
              ativo: true,
              tipos: ["duplicidade"],
              mensagem: "Possível duplicidade com recibo.",
            },
          },
        ]}
        downloadUrl="/api/batches/b1/download"
        canDownload={true}
        onSaveEdit={vi.fn()}
        onRetryDoc={vi.fn()}
      />
    );
    expect(screen.getByText("Duplicado")).toHaveClass("bg-amber-100", "text-amber-950");
  });
});
