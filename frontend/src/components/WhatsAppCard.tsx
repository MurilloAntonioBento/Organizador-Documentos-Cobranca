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
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
            <MessageCircle className="h-4 w-4" aria-hidden="true" />
          </span>
          <h2 className="text-sm font-semibold text-slate-900">
            Cobrança via WhatsApp
          </h2>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-slate-500">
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
      <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-4">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
          <MessageCircle className="h-4 w-4" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-900">
            Cobrança via WhatsApp
          </h2>
          <p className="truncate text-xs text-slate-500">
            {active.cliente_identificado}
          </p>
        </div>
      </div>

      <div className="space-y-5 p-5">
        {mensagens.length > 1 && (
          <div>
            <label
              htmlFor="cliente-whatsapp"
              className="mb-1.5 block text-[11px] font-medium text-slate-600"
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
              className="min-h-11 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800 outline-none transition-[border-color,box-shadow] duration-150 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 sm:min-h-0"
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
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium ${
                  item.status === "OK"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-amber-50 text-amber-800"
                }`}
              >
                <span aria-hidden="true">{item.status === "OK" ? "✓" : "·"}</span>
                {item.categoria}
              </span>
            ))}
          </div>
        )}

        <div className="rounded-xl bg-[#ECE5DD] p-2.5">
          <div className="whitespace-pre-wrap break-words rounded-lg rounded-tl-none bg-[#DCF8C6] p-3 text-xs leading-relaxed text-slate-900">
            {active.mensagem}
          </div>
        </div>

        {copyError && (
          <p role="alert" className="soft-pop text-[11px] text-red-600">
            {copyError}
          </p>
        )}

        <div className="grid gap-2">
          <button
            type="button"
            onClick={handleCopy}
            aria-live="polite"
            className={`inline-flex min-h-11 items-center justify-center gap-1.5 rounded-lg border px-3 py-2.5 text-xs font-semibold transition duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 sm:min-h-0 ${
              copied
                ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                : "border-slate-300 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50"
            }`}
          >
            {copied ? (
              <span key="copied" className="copy-confirm inline-flex items-center gap-1.5">
                <Check
                  className="h-4 w-4 text-emerald-600"
                  aria-hidden="true"
                />
                Copiado!
              </span>
            ) : (
              <span key="copy" className="inline-flex items-center gap-1.5">
                <Copy className="h-4 w-4" aria-hidden="true" />
                Copiar Mensagem
              </span>
            )}
          </button>

          <a
            href={waUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-lg bg-[#1a7f37] px-3 py-2.5 text-xs font-semibold text-white shadow-sm transition duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] hover:bg-[#156b2f] active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 sm:min-h-0"
          >
            <ExternalLink className="h-4 w-4" aria-hidden="true" />
            Abrir no WhatsApp Web
          </a>
        </div>
      </div>
    </div>
  );
}
