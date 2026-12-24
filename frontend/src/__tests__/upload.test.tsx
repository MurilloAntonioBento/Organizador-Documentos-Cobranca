import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { ConfigPanel } from "../components/ConfigPanel";

const PRESETS = [
  {
    preset_id: "simples_nacional",
    nome: "Simples Nacional",
    categorias_obrigatorias: ["Nota Fiscal", "Extrato", "Comprovante"],
  },
];

const COMPLETED_BATCH = {
  batch_id: "b-1",
  status: "completed",
  preset_id: "simples_nacional",
  competencia_referencia: "2026-12",
  telefone_whatsapp: "5511999998888",
  progresso: { total: 1, concluidos: 1 },
  metricas: {
    total_arquivos_processados: 1,
    pendencias_encontradas: 2,
    tempo_economizado_minutos: 2,
  },
  documentos: [
    {
      doc_id: "d1",
      arquivo_original: "nf.pdf",
      sha256: "abc",
      extraction_mode: "text",
      status: "classified",
      cliente_identificado: "Padaria Sol LTDA",
      categoria: "Nota Fiscal",
      competencia: "2026-12",
      nome_sugerido: "2026-12_PadariaSol_NotaFiscal.pdf",
      confianca: 95,
      justificativa: "DANFE identificada.",
      alerta: { ativo: false, tipos: [], mensagem: null },
      retryable: false,
      erro_motivo: null,
    },
  ],
  checklists: [
    {
      cliente_identificado: "Padaria Sol LTDA",
      itens: [
        { categoria: "Nota Fiscal", status: "OK", quantidade: 1 },
        { categoria: "Extrato", status: "Pendente", quantidade: 0 },
        { categoria: "Comprovante", status: "Pendente", quantidade: 0 },
      ],
      pendencias: ["Extrato", "Comprovante"],
    },
  ],
  mensagens_whatsapp: [
    {
      cliente_identificado: "Padaria Sol LTDA",
      mensagem: "Olá, Padaria Sol LTDA! ⏳ Extrato, Comprovante",
    },
  ],
  created_at: "2026-12-24T18:00:00Z",
  expires_at: "2026-12-25T18:00:00Z",
};

describe("App 2-screen flow", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("UI-01 UI-02 UI-03 shows LGPD notice, disables submit without files, transitions to dashboard and resets", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/presets")) {
        return new Response(JSON.stringify(PRESETS), { status: 200 });
      }
      if (url.includes("/api/batches")) {
        return new Response(JSON.stringify(COMPLETED_BATCH), { status: 202 });
      }
      return new Response("not found", { status: 404 });
    });

    const { container } = render(<App />);
    expect(screen.getByText(/Aviso de privacidade \(LGPD\)/i)).toBeInTheDocument();

    const submitBtn = screen.getByRole("button", { name: /Processar Documentos/i });
    expect(submitBtn).toBeDisabled();

    const fileInput = container.querySelector('input[type="file"][accept]') as HTMLInputElement;
    const pdf = new File(["%PDF-1.4 test"], "nf.pdf", { type: "application/pdf" });
    await user.upload(fileInput, pdf);
    expect(submitBtn).toBeEnabled();

    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText("Total de Arquivos Processados")).toBeInTheDocument();
    });
    expect(screen.getByText("Pendências Encontradas")).toBeInTheDocument();
    expect(screen.getByText("Tempo Manual Economizado")).toBeInTheDocument();
    expect(screen.getByText("Baixar Tudo Organizado (.zip)")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Novo Lote/i }));
    expect(screen.getByText(/Organize documentos de clientes/i)).toBeInTheDocument();
  });

  it("UI-04 preserves selected files and displays error alert on failed upload", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/presets")) {
        return new Response(JSON.stringify(PRESETS), { status: 200 });
      }
      return new Response(
        JSON.stringify({ detail: "Chave GEMINI_API_KEY não configurada no servidor." }),
        { status: 503 }
      );
    });

    const { container } = render(<App />);
    const fileInput = container.querySelector('input[type="file"][accept]') as HTMLInputElement;
    await user.upload(fileInput, new File(["%PDF-1.4 test"], "nf.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: /Processar Documentos/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/GEMINI_API_KEY/i);
    });
    expect(screen.getByText("nf.pdf")).toBeInTheDocument();
  });
});

it("formata o WhatsApp com DDI e limita a entrada a 13 dígitos", () => {
  const onTelefoneChange = vi.fn((value: string) => {
  });
  const { rerender } = render(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="" onTelefoneChange={onTelefoneChange} />
  );

  const input = screen.getByLabelText("WhatsApp (opcional)");
  fireEvent.change(input, { target: { value: "551199999888877" } });
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5511999998888");
  rerender(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="5511999998888" onTelefoneChange={onTelefoneChange} />
  );
  expect(input).toHaveValue("(11) 99999-8888");
  fireEvent.change(input, { target: { value: "" } });
  expect(onTelefoneChange).toHaveBeenLastCalledWith("");
});


it("aceita 11 digitos locais e mostra o prefixo visual separado", () => {
  const onTelefoneChange = vi.fn();
  const { rerender } = render(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="" onTelefoneChange={onTelefoneChange} />
  );
  const input = screen.getByLabelText("WhatsApp (opcional)") as HTMLInputElement;
  expect(input).toHaveAttribute("placeholder", "(11) 99999-8888");
  fireEvent.change(input, { target: { value: "47992012345" } });
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5547992012345");
  rerender(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="5547992012345" onTelefoneChange={onTelefoneChange} />
  );
  expect(input).toHaveValue("(47) 99201-2345");
});

it("apaga o ultimo digito ao pressionar Backspace junto a pontuacao", () => {
  const onTelefoneChange = vi.fn();
  render(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="4799" onTelefoneChange={onTelefoneChange} />
  );
  const input = screen.getByLabelText("WhatsApp (opcional)") as HTMLInputElement;
  input.setSelectionRange(5, 5);
  fireEvent.keyDown(input, { key: "Backspace" });
  expect(onTelefoneChange).toHaveBeenLastCalledWith("55479");
});
