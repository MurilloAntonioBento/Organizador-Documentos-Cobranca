import { useState } from "react";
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
    expect(screen.getByRole("note")).toHaveTextContent(
      "não envie documentos com dados pessoais ou sensíveis reais usando o Gemini Free Tier"
    );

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

  it("INFRA-03 removes the active batch through the Apagar lote agora action", async () => {
    const user = userEvent.setup();
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/presets")) {
        return new Response(JSON.stringify(PRESETS), { status: 200 });
      }
      if (url.endsWith("/api/batches/b-1") && init?.method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      if (url === "/api/batches" && init?.method === "POST") {
        return new Response(JSON.stringify(COMPLETED_BATCH), { status: 202 });
      }
      return new Response("not found", { status: 404 });
    });

    const { container } = render(<App />);
    const fileInput = container.querySelector('input[type="file"][accept]') as HTMLInputElement;
    await user.upload(fileInput, new File(["%PDF-1.4 test"], "nf.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: /Processar Documentos/i }));
    await screen.findByText("Total de Arquivos Processados");
    await user.click(screen.getByRole("button", { name: "Apagar lote agora" }));

    await waitFor(() => {
      expect(screen.getByText(/Organize documentos de clientes/i)).toBeInTheDocument();
    });
    expect(confirm).toHaveBeenCalledOnce();
    expect(fetch).toHaveBeenCalledWith(
      "/api/batches/b-1",
      expect.objectContaining({ method: "DELETE" })
    );
  });

  it("INFRA-05 loads the synthetic demo without selecting or uploading files", async () => {
    const user = userEvent.setup();
    const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/presets")) {
        return new Response(JSON.stringify(PRESETS), { status: 200 });
      }
      if (url === "/api/batches/demo" && init?.method === "POST") {
        return new Response(JSON.stringify(COMPLETED_BATCH), { status: 200 });
      }
      return new Response("not found", { status: 404 });
    });

    render(<App />);
    expect(screen.getByRole("note")).toHaveTextContent(
      "não envie documentos com dados pessoais ou sensíveis reais usando o Gemini Free Tier"
    );
    await user.click(
      screen.getByRole("button", {
        name: "Testar com lote de exemplo (dados fictícios)",
      })
    );

    expect(await screen.findByText("Total de Arquivos Processados")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(
      "/api/batches/demo",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("SEC-05 warns against Free Tier personal data and explains TTL and immediate deletion", () => {
    render(<App />);

    expect(screen.getByRole("note")).toHaveTextContent(
      "não envie documentos com dados pessoais ou sensíveis reais usando o Gemini Free Tier"
    );
    expect(screen.getByRole("note")).toHaveTextContent(
      "tier pago sem retenção dos dados para treinamento"
    );
    expect(screen.getByText(/expiram automaticamente após 24 horas/i)).toBeInTheDocument();
    expect(screen.getByText(/Apagar lote agora/)).toBeInTheDocument();
  });
});

it("mostra o prefixo +55 com bandeira fora do input de WhatsApp", () => {
  render(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="" onTelefoneChange={vi.fn()} />
  );

  const input = screen.getByLabelText("WhatsApp (opcional)") as HTMLInputElement;
  expect(input).toHaveValue("");
  expect(input).toHaveAttribute("placeholder", "(11) 99999-8888");

  const prefixLabel = screen.getByText("+55");
  const prefix = prefixLabel.parentElement;
  expect(prefix).not.toBeNull();
  expect(prefix).not.toBe(input);
  expect(prefix).toHaveClass("select-none");
  expect(prefix?.querySelector("svg")).not.toBeNull();
  expect(prefix?.textContent).toBe("+55");
});

it("formata DDD e numero local e envia apenas DDI + digitos no callback", () => {
  const onTelefoneChange = vi.fn();
  const { rerender } = render(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="" onTelefoneChange={onTelefoneChange} />
  );

  const input = screen.getByLabelText("WhatsApp (opcional)") as HTMLInputElement;

  fireEvent.change(input, { target: { value: "47" } });
  expect(input).toHaveValue("(47");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5547");

  fireEvent.change(input, { target: { value: "4799201" } });
  expect(input).toHaveValue("(47) 99201");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("554799201");

  fireEvent.change(input, { target: { value: "47992012" } });
  expect(input).toHaveValue("(47) 99201-2");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5547992012");

  fireEvent.change(input, { target: { value: "47992012345" } });
  expect(input).toHaveValue("(47) 99201-2345");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5547992012345");

  fireEvent.change(input, { target: { value: "479920123459999" } });
  expect(input).toHaveValue("(47) 99201-2345");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("5547992012345");

  fireEvent.change(input, { target: { value: "" } });
  expect(input).toHaveValue("");
  expect(onTelefoneChange).toHaveBeenLastCalledWith("");

  rerender(
    <ConfigPanel presets={[]} presetId="" onPresetChange={vi.fn()} competencia="" onCompetenciaChange={vi.fn()} telefone="5511999998888" onTelefoneChange={onTelefoneChange} />
  );
  expect(input).toHaveValue("(11) 99999-8888");
});

it("permite apagar com Backspace sem reinserir o prefixo 55 no input", async () => {
  function ControlledConfigPanel() {
    const [telefone, setTelefone] = useState("");
    return (
      <ConfigPanel
        presets={[]}
        presetId=""
        onPresetChange={vi.fn()}
        competencia=""
        onCompetenciaChange={vi.fn()}
        telefone={telefone}
        onTelefoneChange={setTelefone}
      />
    );
  }

  const user = userEvent.setup();
  render(<ControlledConfigPanel />);
  const input = screen.getByLabelText("WhatsApp (opcional)") as HTMLInputElement;

  await user.type(input, "47992012345");
  expect(input).toHaveValue("(47) 99201-2345");

  await user.keyboard("{Backspace}");
  expect(input).toHaveValue("(47) 99201-234");

  await user.clear(input);
  await user.type(input, "47");
  expect(input).toHaveValue("(47");

  await user.keyboard("{Backspace}");
  expect(input).toHaveValue("(4");

  await user.keyboard("{Backspace}");
  expect(input).toHaveValue("");
});
