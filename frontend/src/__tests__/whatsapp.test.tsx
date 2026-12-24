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
          { cliente_identificado: "Cliente A", mensagem: "Olá, Cliente A! ⏳ Extrato" },
          { cliente_identificado: "Cliente B", mensagem: "Olá, Cliente B! Dossiê completo" },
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
        mensagens={[{ cliente_identificado: "Cliente A", mensagem: "Olá teste" }]}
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
        mensagens={[{ cliente_identificado: "Cliente A", mensagem: "Olá teste" }]}
        checklists={[]}
        telefoneWhatsApp={null}
      />
    );
    expect(screen.getByRole("link", { name: /Abrir no WhatsApp Web/i })).toHaveAttribute(
      "href",
      "https://wa.me/?text=Ol%C3%A1%20teste"
    );
  });
});
