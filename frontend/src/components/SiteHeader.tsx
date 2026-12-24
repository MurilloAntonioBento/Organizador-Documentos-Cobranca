import { useEffect, useRef, useState } from "react";
import { FileCheck2, Plus } from "lucide-react";
import { scrollToTop } from "../lib/scrollToTop";

interface SiteHeaderProps {
  hasBatch: boolean;
  onNewBatch: () => void;
}

export function SiteHeader({ hasBatch, onNewBatch }: SiteHeaderProps) {
  const [hidden, setHidden] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const headerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    let lastY = window.scrollY;
    let ticking = false;

    function update() {
      ticking = false;
      const y = window.scrollY;
      setScrolled(y > 8);

      const delta = y - lastY;
      if (Math.abs(delta) < 6) return;

      const focusedInside =
        headerRef.current?.contains(document.activeElement) ?? false;

      if (y <= 48) {
        setHidden(false);
      } else if (delta > 0 && !focusedInside) {
        setHidden(true);
      } else if (delta < 0) {
        setHidden(false);
      }

      lastY = y;
    }

    function onScroll() {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  function handleBrandClick(e: React.MouseEvent<HTMLAnchorElement>) {
    e.preventDefault();
    scrollToTop();
  }

  return (
    <header
      ref={headerRef}
      onFocusCapture={() => setHidden(false)}
      className={`site-header sticky top-0 z-40 border-b bg-white/80 backdrop-blur-xl transition-[transform,box-shadow,border-color] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] supports-[backdrop-filter]:bg-white/70 ${
        hidden ? "-translate-y-full" : "translate-y-0"
      } ${
        scrolled
          ? "border-slate-200/90 shadow-[0_1px_0_0_rgba(15,23,42,0.04),0_12px_32px_-24px_rgba(15,23,42,0.35)]"
          : "border-slate-200/60 shadow-none"
      }`}
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <a
          href="#top"
          onClick={handleBrandClick}
          aria-label="DocFlow Cobrança — ir para o topo"
          className="group -m-1.5 flex min-w-0 items-center gap-2.5 rounded-xl p-1.5 transition-[background-color,color] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:bg-slate-100/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2"
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm transition-[transform,box-shadow,background-color] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.03] group-hover:bg-indigo-500 group-hover:shadow-md group-active:scale-[0.97]">
            <FileCheck2 className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="min-w-0 text-left">
            <span
              translate="no"
              className="block truncate text-base font-semibold leading-tight text-slate-900"
            >
              DocFlow Cobrança
            </span>
            <span className="hidden text-[11px] leading-tight text-slate-500 sm:block">
              Organizador Inteligente de Documentos e Pendências
            </span>
          </span>
        </a>

        {hasBatch && (
          <button
            type="button"
            onClick={onNewBatch}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm transition duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-px hover:border-slate-400 hover:bg-slate-50 hover:shadow-md active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Novo Lote
          </button>
        )}
      </div>
    </header>
  );
}
