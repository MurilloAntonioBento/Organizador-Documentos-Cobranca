import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { WhatsAppCard } from "../components/WhatsAppCard";

describe("WhatsAppCard", () => {
  it("WA-02 copies selected message and shows Copiado feedback", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    render(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente A",
            mensagem: "Olá, Cliente A! ⏳ Extrato",
            requer_revisao: false,
            motivo_revisao: null,
          },
          {
            cliente_identificado: "Cliente B",
            mensagem: "Olá, Cliente B! Dossiê completo",
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp="5511999998888"
      />
    );

    await user.selectOptions(screen.getByLabelText("Selecionar cliente"), "1");
    await user.click(screen.getByRole("button", { name: /Copiar Mensagem/i }));

    expect(writeText).toHaveBeenCalledWith("Olá, Cliente B! Dossiê completo");
    expect(screen.getByText("Copiado!")).toBeInTheDocument();
  });

  it("WA-03 builds encoded wa.me link with and without phone", () => {
    const { rerender } = render(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente A",
            mensagem: "Olá teste",
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp="+55 (11) 99999-8888"
      />
    );

    const link = screen.getByRole("link", { name: /Abrir no WhatsApp Web/i });
    expect(link).toHaveAttribute(
      "href",
      "https://wa.me/5511999998888?text=Ol%C3%A1%20teste"
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");

    rerender(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente A",
            mensagem: "Olá teste",
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp={null}
      />
    );
    expect(screen.getByRole("link", { name: /Abrir no WhatsApp Web/i })).toHaveAttribute(
      "href",
      "https://wa.me/?text=Ol%C3%A1%20teste"
    );
  });

  it("SEC-02 renders LLM text as text instead of interpreting it as HTML", () => {
    const injectedText = "<img src=x onerror=alert(1)>";
    render(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente A",
            mensagem: injectedText,
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp={null}
      />
    );

    expect(screen.getByText(injectedText)).toBeInTheDocument();
    expect(document.querySelector('img[src="x"]')).toBeNull();
  });

  it("SEC-04 requires a human to open the wa.me link and does not send automatically", () => {
    const fetch = vi.spyOn(globalThis, "fetch");
    render(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente A",
            mensagem: "Olá, Cliente A!",
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp="5511999998888"
      />
    );

    expect(screen.getByRole("link", { name: /Abrir no WhatsApp Web/i })).toHaveAttribute(
      "href",
      "https://wa.me/5511999998888?text=Ol%C3%A1%2C%20Cliente%20A!"
    );
    expect(fetch).not.toHaveBeenCalled();
    fetch.mockRestore();
  });

  it("BUG-02 warns and blocks sending until the user confirms review", async () => {
    const user = userEvent.setup();
    render(
      <WhatsAppCard
        mensagens={[
          {
            cliente_identificado: "Cliente Não Identificado",
            mensagem: "Olá, Cliente Não Identificado!",
            requer_revisao: false,
            motivo_revisao: null,
          },
        ]}
        checklists={[]}
        telefoneWhatsApp={null}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Revise os dados antes de enviar"
    );
    expect(
      screen.getByRole("button", { name: /Confirme a revisão para continuar/i })
    ).toBeDisabled();
    expect(
      screen.queryByRole("link", { name: /Abrir no WhatsApp Web/i })
    ).not.toBeInTheDocument();

    await user.click(
      screen.getByLabelText("Confirmo que revisei os dados e a mensagem.")
    );
    expect(
      screen.getByRole("link", { name: /Abrir no WhatsApp Web/i })
    ).toHaveAttribute(
      "href",
      "https://wa.me/?text=Ol%C3%A1%2C%20Cliente%20N%C3%A3o%20Identificado!"
    );
  });
});
