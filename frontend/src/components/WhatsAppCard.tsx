import { useState } from "react";
import { Check, Copy, ExternalLink, MessageCircle } from "lucide-react";
import type { ChecklistCliente, MensagemWhatsApp } from "../types/batch";

interface WhatsAppCardProps {
  mensagens: MensagemWhatsApp[];
  checklists: ChecklistCliente[];
  telefoneWhatsApp: string | null;
}

function buildWhatsAppUrl(phone: string | null, text: string): string {
  const digits = phone ? phone.replace(/\D+/g, "") : "";
  const encoded = encodeURIComponent(text);
  return digits
    ? `https://wa.me/${digits}?text=${encoded}`
    : `https://wa.me/?text=${encoded}`;
}

export function WhatsAppCard({
  mensagens,
  checklists,
  telefoneWhatsApp,
}: WhatsAppCardProps) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);

  if (mensagens.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2 text-slate-700">
          <MessageCircle className="h-5 w-5 text-emerald-600" />
          <h2 className="text-sm font-semibold">Cobrança via WhatsApp</h2>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Nenhum documento válido classificado para gerar mensagem de cobrança.
        </p>
      </div>
    );
  }

  const safeIdx = selectedIdx < mensagens.length ? selectedIdx : 0;
  const active = mensagens[safeIdx];
  const activeChecklist = checklists.find(
    (c) => c.cliente_identificado === active.cliente_identificado
  );
  const waUrl = buildWhatsAppUrl(telefoneWhatsApp, active.mensagem);

  async function handleCopy() {
    setCopyError(null);
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(active.mensagem);
      } else {
        throw new Error("clipboard indisponível");
      }
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      try {
        const textarea = document.createElement("textarea");
        textarea.value = active.mensagem;
        textarea.style.position = "fixed";
        textarea.style.opacity = "0";
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        const ok = document.execCommand("copy");
        document.body.removeChild(textarea);
        if (!ok) throw new Error("fallback falhou");
        setCopied(true);
        window.setTimeout(() => setCopied(false), 2000);
      } catch {
        setCopyError("Não foi possível copiar automaticamente. Selecione o texto manualmente.");
      }
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      {/* Cabeçalho estilo WhatsApp */}
      <div className="flex items-center justify-between gap-2 bg-[#075E54] px-4 py-3 text-white">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/20">
            <MessageCircle className="h-4 w-4" />
          </div>
          <div>
            <p className="text-xs font-semibold">Cobrança Rápida • WhatsApp</p>
            <p className="text-[11px] text-emerald-100">
              {active.cliente_identificado}
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-4 p-4">
        {mensagens.length > 1 && (
          <div>
            <label
              htmlFor="cliente-whatsapp"
              className="mb-1 block text-[11px] font-medium text-slate-600"
            >
              Selecionar cliente
            </label>
            <select
              id="cliente-whatsapp"
              value={safeIdx}
              onChange={(e) => {
                setSelectedIdx(Number(e.target.value));
                setCopied(false);
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              {mensagens.map((m, idx) => (
                <option key={m.cliente_identificado} value={idx}>
                  {m.cliente_identificado}
                </option>
              ))}
            </select>
          </div>
        )}

        {activeChecklist && (
          <div className="flex flex-wrap gap-1.5">
            {activeChecklist.itens.map((item) => (
              <span
                key={item.categoria}
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  item.status === "OK"
                    ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                    : "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                }`}
              >
                {item.status === "OK" ? "✓" : "⏳"} {item.categoria}
              </span>
            ))}
          </div>
        )}

        {/* Balão de mensagem */}
        <div className="rounded-xl bg-[#ECE5DD] p-3">
          <div className="rounded-lg rounded-tl-none bg-[#DCF8C6] p-3 text-xs leading-relaxed text-slate-900 shadow-sm whitespace-pre-wrap">
            {active.mensagem}
          </div>
        </div>

        {copyError && (
          <p className="text-[11px] text-red-600">{copyError}</p>
        )}

        <div className="grid gap-2 sm:grid-cols-2">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            {copied ? (
              <>
                <Check className="h-4 w-4 text-emerald-600" />
                Copiado!
              </>
            ) : (
              <>
                <Copy className="h-4 w-4" />
                Copiar Mensagem
              </>
            )}
          </button>

          <a
            href={waUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#25D366] px-3 py-2 text-xs font-semibold text-white transition hover:bg-[#1fb858]"
          >
            <ExternalLink className="h-4 w-4" />
            Abrir no WhatsApp Web
          </a>
        </div>
      </div>
    </div>
  );
}
