import { AlertTriangle, Clock, FileCheck2 } from "lucide-react";
import type { MetricasBatch } from "../types/batch";

interface MetricsBarProps {
  metricas: MetricasBatch;
}

export function MetricsBar({ metricas }: MetricsBarProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium text-slate-500">
            Total de Arquivos Processados
          </p>
          <FileCheck2 className="h-4 w-4 text-indigo-600" />
        </div>
        <p className="mt-2 text-2xl font-bold text-slate-900">
          {metricas.total_arquivos_processados}
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium text-slate-500">
            Pendências Encontradas
          </p>
          <AlertTriangle className="h-4 w-4 text-amber-500" />
        </div>
        <p
          className={`mt-2 text-2xl font-bold ${
            metricas.pendencias_encontradas > 0
              ? "text-amber-600"
              : "text-emerald-600"
          }`}
        >
          {metricas.pendencias_encontradas}
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium text-slate-500">
            Tempo Manual Economizado
          </p>
          <Clock className="h-4 w-4 text-emerald-600" />
        </div>
        <p className="mt-2 text-2xl font-bold text-emerald-600">
          ~{metricas.tempo_economizado_minutos} min
        </p>
        <p className="mt-0.5 text-[11px] text-slate-400">
          Estimativa de ~2 min por arquivo válido
        </p>
      </div>
    </div>
  );
}
