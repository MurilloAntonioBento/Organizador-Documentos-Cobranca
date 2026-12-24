import { ArrowUp, FileCheck2 } from "lucide-react";
import { scrollToTop } from "../lib/scrollToTop";

const STACK = ["React", "TypeScript", "Tailwind CSS", "FastAPI", "Google Gemini"];

export function SiteFooter() {
  return (
    <footer className="relative mt-16 overflow-hidden bg-slate-950 text-slate-300">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(79,70,229,0.32),transparent_55%),radial-gradient(ellipse_at_bottom_left,rgba(30,41,59,0.9),transparent_60%)]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 top-1/2 h-72 w-72 -translate-y-1/2 rounded-full border border-indigo-400/15"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-10 top-1/2 h-48 w-48 -translate-y-1/2 rounded-full border border-indigo-400/15"
      />

      <div className="relative mx-auto max-w-7xl px-4 py-14 sm:px-6 sm:py-16">
        <div className="flex flex-col gap-10 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl">
            <div className="flex items-center gap-3 text-indigo-300">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/15 ring-1 ring-inset ring-indigo-400/30">
                <FileCheck2 className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="text-[11px] font-semibold uppercase tracking-[0.22em] text-indigo-300">
                Portfólio técnico
              </span>
            </div>

            <p
              translate="no"
              className="mt-6 text-4xl font-bold leading-[0.95] tracking-tight text-white sm:text-5xl lg:text-6xl"
            >
              DocFlow{" "}
              <span className="text-indigo-400">Cobrança</span>
            </p>
            <p className="mt-5 max-w-xl text-sm leading-relaxed text-slate-400">
              Documentos organizados, pendências auditadas por gente e cobrança
              pronta no WhatsApp — em um fluxo só.
            </p>
          </div>

          <div className="flex flex-col items-start gap-5 lg:items-end">
            <ul className="flex flex-wrap gap-2" aria-label="Tecnologias do projeto">
              {STACK.map((item) => (
                <li
                  key={item}
                  className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-slate-300"
                >
                  {item}
                </li>
              ))}
            </ul>

            <button
              type="button"
              onClick={scrollToTop}
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/[0.06] px-3.5 py-2 text-xs font-semibold text-white transition duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5 hover:border-indigo-400/50 hover:bg-indigo-500/20 hover:shadow-lg hover:shadow-indigo-950/40 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-950"
            >
              <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
              Voltar ao topo
            </button>
          </div>
        </div>

        <div className="mt-12 flex flex-col gap-2 border-t border-white/10 pt-6 text-[11px] text-slate-400 sm:flex-row sm:items-center sm:justify-between">
          <span>
            © {new Date().getFullYear()} DocFlow Cobrança. Projeto de portfólio
            full-stack.
          </span>
          <span>
            Processamento de PDFs, classificação com IA e cobrança via WhatsApp.
          </span>
        </div>
      </div>
    </footer>
  );
}
