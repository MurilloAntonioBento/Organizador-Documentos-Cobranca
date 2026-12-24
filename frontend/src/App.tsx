import { useEffect, useState } from "react";
import { FileCheck2, Loader2, Upload } from "lucide-react";
import { createBatch, fetchBatch, fetchPresets } from "./api/client";
import type { BatchResponse, PresetChecklist } from "./types/batch";

function defaultCompetencia(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  return `${year}-${month}`;
}

export function App() {
  const [presets, setPresets] = useState<PresetChecklist[]>([]);
  const [presetId, setPresetId] = useState("simples_nacional");
  const [competencia, setCompetencia] = useState(defaultCompetencia);
  const [files, setFiles] = useState<File[]>([]);
  const [batch, setBatch] = useState<BatchResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPresets()
      .then((list) => {
        setPresets(list);
        if (list.length > 0 && !list.some((p) => p.preset_id === presetId)) {
          setPresetId(list[0].preset_id);
        }
      })
      .catch(() => {
        // Fallback silencioso na tela inicial; erro aparece ao processar.
      });
  }, []);

  useEffect(() => {
    if (!batch || batch.status !== "processing") return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await fetchBatch(batch.batch_id);
        setBatch(updated);
      } catch {
        // Mantém estado atual até próxima tentativa.
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [batch]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (files.length === 0 || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const created = await createBatch({
        files,
        presetId,
        competenciaReferencia: competencia,
      });
      setBatch(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao enviar documentos.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <FileCheck2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-slate-900">
                DocFlow Cobrança
              </h1>
              <p className="text-xs text-slate-500">
                Organizador Inteligente de Documentos
              </p>
            </div>
          </div>
          {batch && (
            <button
              type="button"
              onClick={() => {
                setBatch(null);
                setFiles([]);
                setError(null);
              }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Novo Lote
            </button>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {!batch ? (
          <form onSubmit={handleSubmit} className="mx-auto max-w-2xl space-y-6">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <label className="block cursor-pointer rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-10 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
                <Upload className="mx-auto h-8 w-8 text-indigo-600" />
                <p className="mt-3 text-sm font-medium text-slate-800">
                  Selecione PDFs, imagens ou arquivo .zip
                </p>
                <input
                  type="file"
                  multiple
                  accept=".pdf,.png,.jpg,.jpeg,.zip"
                  className="hidden"
                  onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
                />
              </label>
              {files.length > 0 && (
                <p className="mt-3 text-xs text-slate-600">
                  {files.length} arquivo(s) selecionado(s)
                </p>
              )}

              <div className="mt-6 grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Checklist Esperado
                  </label>
                  <select
                    value={presetId}
                    onChange={(e) => setPresetId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {presets.map((p) => (
                      <option key={p.preset_id} value={p.preset_id}>
                        {p.nome}
                      </option>
                    ))}
                    {presets.length === 0 && (
                      <option value="simples_nacional">Simples Nacional</option>
                    )}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Competência de Referência
                  </label>
                  <input
                    type="month"
                    value={competencia}
                    onChange={(e) => setCompetencia(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              {error && (
                <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={files.length === 0 || submitting}
                className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Processando Documentos...
                  </>
                ) : (
                  "Processar Documentos"
                )}
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Total de Arquivos Processados
                </p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {batch.metricas.total_arquivos_processados}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Pendências Encontradas
                </p>
                <p className="mt-2 text-2xl font-bold text-amber-600">
                  {batch.metricas.pendencias_encontradas}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Tempo Manual Economizado
                </p>
                <p className="mt-2 text-2xl font-bold text-emerald-600">
                  ~{batch.metricas.tempo_economizado_minutos} min
                </p>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
