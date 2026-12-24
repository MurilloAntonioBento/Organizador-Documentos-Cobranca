import { useEffect, useState } from "react";
import { AlertCircle, FileCheck2, Loader2, RefreshCw } from "lucide-react";
import {
  createBatch,
  fetchBatch,
  fetchPresets,
  getDownloadUrl,
  retryDocumento,
  updateDocumento,
} from "./api/client";
import { AuditTable } from "./components/AuditTable";
import { ConfigPanel } from "./components/ConfigPanel";
import { MetricsBar } from "./components/MetricsBar";
import { UploadDropzone } from "./components/UploadDropzone";
import { WhatsAppCard } from "./components/WhatsAppCard";
import type {
  BatchResponse,
  PresetChecklist,
  UpdateDocumentoPayload,
} from "./types/batch";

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
  const [telefone, setTelefone] = useState("");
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
        // Mantém fallback visual dos presets; erro real é exibido ao submeter.
      });
  }, []);

  useEffect(() => {
    if (!batch || batch.status !== "processing") return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const updated = await fetchBatch(batch.batch_id);
        if (active) setBatch(updated);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Falha ao atualizar status do lote."
          );
        }
      }
    }, 1500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [batch?.batch_id, batch?.status]);

  const isProcessing = submitting || batch?.status === "processing";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (files.length === 0 || isProcessing) return;
    setError(null);
    setSubmitting(true);
    try {
      const created = await createBatch({
        files,
        presetId,
        competenciaReferencia: competencia,
        telefoneWhatsApp: telefone,
      });
      setBatch(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao enviar documentos.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSaveEdit(docId: string, payload: UpdateDocumentoPayload) {
    if (!batch) return;
    setError(null);
    const updated = await updateDocumento(batch.batch_id, docId, payload);
    setBatch(updated);
  }

  async function handleRetryDoc(docId: string) {
    if (!batch) return;
    setError(null);
    try {
      const updated = await retryDocumento(batch.batch_id, docId);
      setBatch(updated);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Não foi possível reprocessar o documento."
      );
    }
  }

  const showDashboard = batch !== null && batch.status !== "processing";
  const hasValidDocs =
    batch?.documentos.some(
      (d) => d.status === "classified" || d.status === "needs_review"
    ) ?? false;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
              <FileCheck2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold leading-tight text-slate-900">
                DocFlow Cobrança
              </h1>
              <p className="text-[11px] text-slate-500">
                Organizador Inteligente de Documentos e Pendências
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
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              Novo Lote
            </button>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {!showDashboard ? (
          <form onSubmit={handleSubmit} className="mx-auto max-w-3xl space-y-6">
            <div className="text-center">
              <h2 className="text-2xl font-bold tracking-tight text-slate-900">
                Organize documentos de clientes em segundos
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Envie PDFs, fotos de comprovantes, pastas ou arquivos .zip. A IA
                classifica, identifica pendências e prepara a cobrança via WhatsApp.
              </p>
            </div>

            <div className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <UploadDropzone
                files={files}
                onFilesChange={setFiles}
                disabled={isProcessing}
              />

              <ConfigPanel
                presets={presets}
                presetId={presetId}
                onPresetChange={setPresetId}
                competencia={competencia}
                onCompetenciaChange={setCompetencia}
                telefone={telefone}
                onTelefoneChange={setTelefone}
                disabled={isProcessing}
              />

              {error && (
                <div
                  role="alert"
                  className="flex items-start justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
                >
                  <div className="flex items-start gap-2">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{error}</span>
                  </div>
                  <button
                    type="submit"
                    className="inline-flex shrink-0 items-center gap-1 font-semibold underline hover:text-red-900"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Tentar novamente
                  </button>
                </div>
              )}

              {batch?.status === "processing" && (
                <div className="rounded-lg border border-indigo-100 bg-indigo-50 px-4 py-3">
                  <div className="flex items-center justify-between text-xs font-medium text-indigo-800">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Analisando documentos com IA...
                    </span>
                    <span>
                      {batch.progresso.concluidos} / {batch.progresso.total}
                    </span>
                  </div>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-indigo-100">
                    <div
                      className="h-full bg-indigo-600 transition-all"
                      style={{
                        width: `${
                          batch.progresso.total > 0
                            ? Math.round(
                                (batch.progresso.concluidos / batch.progresso.total) *
                                  100
                              )
                            : 10
                        }%`,
                      }}
                    />
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={files.length === 0 || isProcessing}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {isProcessing ? (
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
            {error && (
              <div
                role="alert"
                className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700"
              >
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <MetricsBar metricas={batch.metricas} />

            <div className="grid items-start gap-6 lg:grid-cols-12">
              <div className="min-w-0 lg:col-span-8">
                <AuditTable
                  documentos={batch.documentos}
                  downloadUrl={getDownloadUrl(batch.batch_id)}
                  canDownload={hasValidDocs}
                  onSaveEdit={handleSaveEdit}
                  onRetryDoc={handleRetryDoc}
                />
              </div>

              <div className="lg:col-span-4">
                <WhatsAppCard
                  mensagens={batch.mensagens_whatsapp}
                  checklists={batch.checklists}
                  telefoneWhatsApp={batch.telefone_whatsapp}
                />
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
