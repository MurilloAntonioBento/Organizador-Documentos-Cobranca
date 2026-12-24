import { AlertTriangle, Clock, FileCheck2 } from "lucide-react";
import type { MetricasBatch } from "../types/batch";

interface MetricsBarProps {
  metricas: MetricasBatch;
}

export function MetricsBar({ metricas }: MetricsBarProps) {
  const pending = metricas.pendencias_encontradas;

  return (
    <section
      aria-label="Resumo do lote"
      className="grid grid-cols-1 divide-y divide-slate-100 rounded-2xl border border-slate-200 bg-white sm:grid-cols-3 sm:divide-x sm:divide-y-0"
    >
      <div className="p-5 sm:p-6">
        <div className="flex items-center gap-2 text-slate-500">
          <FileCheck2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <p className="text-xs font-medium">Total de Arquivos Processados</p>
        </div>
        <p className="mt-2 text-2xl font-semibold tabular-nums tracking-tight text-slate-900">
          {metricas.total_arquivos_processados}
        </p>
      </div>

      <div className="p-5 sm:p-6">
        <div className="flex items-center gap-2 text-slate-500">
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <p className="text-xs font-medium">Pendências Encontradas</p>
        </div>
        <p
          className={`mt-2 text-2xl font-semibold tabular-nums tracking-tight ${
            pending > 0 ? "text-amber-700" : "text-emerald-700"
          }`}
        >
          {pending}
        </p>
      </div>

      <div className="p-5 sm:p-6">
        <div className="flex items-center gap-2 text-slate-500">
          <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
          <p className="text-xs font-medium">Tempo Manual Economizado</p>
        </div>
        <p className="mt-2 text-2xl font-semibold tabular-nums tracking-tight text-emerald-700">
          ~{metricas.tempo_economizado_minutos} min
        </p>
      </div>
    </section>
  );
}
