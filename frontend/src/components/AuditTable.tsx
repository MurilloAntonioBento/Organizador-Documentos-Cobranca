import { useState } from "react";
import {
  AlertCircle,
  Check,
  Download,
  Info,
  Pencil,
  RotateCcw,
  X,
} from "lucide-react";
import type {
  CategoriaDocumento,
  DocumentoItem,
  UpdateDocumentoPayload,
} from "../types/batch";

const CATEGORIAS: CategoriaDocumento[] = [
  "Nota Fiscal",
  "Comprovante",
  "Boleto",
  "Extrato",
  "Outros",
];

interface AuditTableProps {
  documentos: DocumentoItem[];
  downloadUrl: string;
  canDownload: boolean;
  onSaveEdit: (docId: string, payload: UpdateDocumentoPayload) => Promise<void>;
  onRetryDoc: (docId: string) => Promise<void>;
}

export function AuditTable({
  documentos,
  downloadUrl,
  canDownload,
  onSaveEdit,
  onRetryDoc,
}: AuditTableProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<UpdateDocumentoPayload>({});
  const [saving, setSaving] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  function startEdit(doc: DocumentoItem) {
    setEditError(null);
    setEditingId(doc.doc_id);
    setDraft({
      nome_sugerido: doc.nome_sugerido ?? "",
      categoria: doc.categoria ?? "Outros",
      cliente_identificado: doc.cliente_identificado ?? "",
      competencia: doc.competencia ?? "",
    });
  }

  async function saveEdit(docId: string) {
    setSaving(true);
    setEditError(null);
    try {
      await onSaveEdit(docId, draft);
      setEditingId(null);
    } catch (err) {
      setEditError(
        err instanceof Error ? err.message : "Erro ao salvar alteração."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Auditoria & Revisão (Human-in-the-Loop)
          </h2>
          <p className="text-xs text-slate-500">
            Itens com confiança abaixo de 80% são destacados em amarelo para revisão rápida.
          </p>
        </div>

        <a
          href={canDownload ? downloadUrl : undefined}
          aria-disabled={!canDownload}
          onClick={(e) => {
            if (!canDownload) e.preventDefault();
          }}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold shadow-sm transition ${
            canDownload
              ? "bg-indigo-600 text-white hover:bg-indigo-700"
              : "pointer-events-none cursor-not-allowed bg-slate-200 text-slate-500"
          }`}
        >
          <Download className="h-4 w-4" />
          Baixar Tudo Organizado (.zip)
        </a>
      </div>

      {editError && (
        <div className="mx-5 mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          {editError}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Original</th>
              <th className="px-4 py-3">Nome Sugerido / Cliente</th>
              <th className="px-4 py-3">Categoria</th>
              <th className="px-4 py-3">Competência</th>
              <th className="px-4 py-3">Confiança</th>
              <th className="px-4 py-3 text-right">Ações</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {documentos.map((doc) => {
              const isValid =
                doc.status === "classified" || doc.status === "needs_review";
              const isLowConf =
                isValid && doc.confianca !== null && doc.confianca < 80;
              const isEditing = editingId === doc.doc_id;

              return (
                <tr
                  key={doc.doc_id}
                  className={
                    isLowConf
                      ? "bg-amber-50/60"
                      : doc.status === "error"
                        ? "bg-red-50/40"
                        : doc.status === "skipped"
                          ? "bg-slate-50/70"
                          : "bg-white"
                  }
                >
                  <td className="max-w-[180px] px-4 py-3 align-top">
                    <div
                      className="truncate font-medium text-slate-800"
                      title={doc.arquivo_original}
                    >
                      {doc.arquivo_original}
                    </div>
                    {doc.extraction_mode && (
                      <span className="mt-1 inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                        {doc.extraction_mode === "text" ? "texto" : "multimodal"}
                      </span>
                    )}
                    {doc.alerta.ativo && doc.alerta.mensagem && (
                      <div className="mt-1 flex items-start gap-1 text-[11px] text-amber-700">
                        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{doc.alerta.mensagem}</span>
                      </div>
                    )}
                    {doc.erro_motivo && (
                      <div className="mt-1 text-[11px] text-red-700">
                        {doc.erro_motivo}
                      </div>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top">
                    {isEditing ? (
                      <div className="space-y-1.5">
                        <input
                          aria-label="Nome sugerido"
                          value={draft.nome_sugerido ?? ""}
                          onChange={(e) =>
                            setDraft({ ...draft, nome_sugerido: e.target.value })
                          }
                          className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                        />
                        <input
                          aria-label="Cliente identificado"
                          value={draft.cliente_identificado ?? ""}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              cliente_identificado: e.target.value,
                            })
                          }
                          className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                        />
                      </div>
                    ) : isValid ? (
                      <div>
                        <div className="font-medium text-slate-900">
                          {doc.nome_sugerido}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {doc.cliente_identificado}
                        </div>
                      </div>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top">
                    {isEditing ? (
                      <select
                        aria-label="Categoria"
                        value={draft.categoria ?? "Outros"}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            categoria: e.target.value as CategoriaDocumento,
                          })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        {CATEGORIAS.map((cat) => (
                          <option key={cat} value={cat}>
                            {cat}
                          </option>
                        ))}
                      </select>
                    ) : doc.categoria ? (
                      <span className="inline-flex rounded-full bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                        {doc.categoria}
                      </span>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top">
                    {isEditing ? (
                      <input
                        aria-label="Competência"
                        value={draft.competencia ?? ""}
                        placeholder="YYYY-MM"
                        onChange={(e) =>
                          setDraft({ ...draft, competencia: e.target.value })
                        }
                        className="w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                    ) : (
                      <span className="text-slate-700">
                        {doc.competencia ?? "—"}
                      </span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top">
                    {isValid && doc.confianca !== null ? (
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 font-semibold ${
                            isLowConf
                              ? "bg-amber-200 text-amber-900"
                              : "bg-emerald-100 text-emerald-800"
                          }`}
                        >
                          {doc.confianca}%
                        </span>
                        {doc.justificativa && (
                          <span
                            title={doc.justificativa}
                            aria-label={`Justificativa: ${doc.justificativa}`}
                            tabIndex={0}
                            className="cursor-help text-slate-400 hover:text-slate-700"
                          >
                            <Info className="h-3.5 w-3.5" />
                          </span>
                        )}
                      </div>
                    ) : doc.status === "error" ? (
                      <span className="inline-flex rounded-full bg-red-100 px-2 py-0.5 font-semibold text-red-700">
                        Erro
                      </span>
                    ) : doc.status === "skipped" ? (
                      <span className="inline-flex rounded-full bg-slate-200 px-2 py-0.5 font-semibold text-slate-600">
                        Ignorado
                      </span>
                    ) : (
                      <span className="text-slate-400">Processando</span>
                    )}
                  </td>

                  <td className="px-4 py-3 text-right align-top">
                    {isEditing ? (
                      <div className="inline-flex gap-1">
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => saveEdit(doc.doc_id)}
                          aria-label="Salvar edição"
                          className="rounded bg-indigo-600 p-1 text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(null);
                            setEditError(null);
                          }}
                          aria-label="Cancelar edição"
                          className="rounded bg-slate-200 p-1 text-slate-700 hover:bg-slate-300"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : isValid ? (
                      <button
                        type="button"
                        onClick={() => startEdit(doc)}
                        aria-label={`Editar ${doc.arquivo_original}`}
                        className="inline-flex items-center gap-1 rounded px-2 py-1 text-slate-600 hover:bg-slate-100 hover:text-indigo-700"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        Editar
                      </button>
                    ) : doc.status === "error" && doc.retryable ? (
                      <button
                        type="button"
                        onClick={() => onRetryDoc(doc.doc_id)}
                        className="inline-flex items-center gap-1 rounded bg-red-50 px-2 py-1 font-medium text-red-700 hover:bg-red-100"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Tentar novamente
                      </button>
                    ) : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
