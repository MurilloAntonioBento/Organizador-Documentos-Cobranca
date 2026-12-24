import { useEffect, useState } from "react";
import { AlertCircle, Loader2, RefreshCw } from "lucide-react";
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
import { SiteFooter } from "./components/SiteFooter";
import { SiteHeader } from "./components/SiteHeader";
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
    <div id="top" className="flex min-h-screen flex-col bg-slate-50">
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-indigo-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg focus:outline-none focus:ring-2 focus:ring-indigo-300 focus:ring-offset-2"
      >
        Pular para o conteúdo
      </a>

      <SiteHeader
        hasBatch={batch !== null}
        onNewBatch={() => {
          setBatch(null);
          setFiles([]);
          setError(null);
        }}
      />

      <main
        id="conteudo"
        className="mx-auto w-full max-w-7xl flex-1 scroll-mt-24 px-4 py-8 sm:px-6"
      >
        <div key={showDashboard ? "dashboard" : "upload"} className="screen-enter">
        {!showDashboard ? (
          <form onSubmit={handleSubmit} className="mx-auto max-w-3xl space-y-6">
            <div className="text-center">
              <h1 className="text-balance text-2xl font-bold tracking-tight text-slate-900">
                Organize documentos de clientes em segundos
              </h1>
              <p className="mx-auto mt-1.5 max-w-2xl text-pretty text-sm text-slate-600">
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
                  className="soft-pop flex items-start justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
                >
                  <div className="flex items-start gap-2">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{error}</span>
                  </div>
                  <button
                    type="submit"
                    className="inline-flex shrink-0 items-center gap-1 rounded font-semibold underline underline-offset-2 transition-colors duration-150 hover:text-red-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2"
                  >
                    <RefreshCw className="h-3 w-3" aria-hidden="true" />
                    Tentar novamente
                  </button>
                </div>
              )}

              {batch?.status === "processing" && (
                <div
                  role="status"
                  aria-live="polite"
                  className="soft-pop rounded-lg border border-indigo-100 bg-indigo-50 px-4 py-3"
                >
                  <div className="flex items-center justify-between text-xs font-medium text-indigo-800">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Analisando documentos com IA...
                    </span>
                    <span className="tabular-nums">
                      {batch.progresso.concluidos} / {batch.progresso.total}
                    </span>
                  </div>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-indigo-100">
                    <div
                      className="h-full rounded-full bg-indigo-600 transition-[width] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]"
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
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-12px_rgba(79,70,229,0.65)] transition duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5 hover:bg-indigo-500 hover:shadow-[0_16px_34px_-14px_rgba(79,70,229,0.75)] active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:translate-y-0 disabled:bg-slate-300 disabled:shadow-none"
              >
                {isProcessing ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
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
                className="soft-pop flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700"
              >
                <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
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
        </div>
      </main>

      <SiteFooter />
    </div>
  );
}
