import { useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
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

function JustificationTooltip({ text }: { text: string }) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [position, setPosition] = useState<{ top: number; left: number } | null>(
    null
  );

  function open() {
    const rect = triggerRef.current?.getBoundingClientRect();
    if (!rect) return;
    const width = 256;
    const left = Math.min(
      Math.max(rect.left + rect.width / 2 - width / 2, 12),
      Math.max(12, window.innerWidth - width - 12)
    );
    setPosition({ top: rect.bottom + 8, left });
  }

  function close() {
    setPosition(null);
  }

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        aria-label={`Justificativa: ${text}`}
        aria-describedby={position ? tooltipId : undefined}
        onMouseEnter={open}
        onMouseLeave={close}
        onFocus={open}
        onBlur={close}
        onClick={open}
        onKeyDown={(e) => {
          if (e.key === "Escape") close();
        }}
        className="inline-flex h-6 w-6 items-center justify-center rounded-md text-slate-500 transition-colors duration-150 hover:bg-slate-100 hover:text-indigo-600 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-1"
      >
        <Info className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      {position &&
        createPortal(
          <div
            id={tooltipId}
            role="tooltip"
            style={{ top: position.top, left: position.left }}
            className="tooltip-reveal pointer-events-none fixed z-50 w-64 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-[11px] leading-relaxed text-slate-100 shadow-xl"
          >
            {text}
          </div>,
          document.body
        )}
    </>
  );
}

const CATEGORIAS: CategoriaDocumento[] = [
  "Nota Fiscal",
  "Comprovante",
  "Boleto",
  "Extrato",
  "Outros",
];

const INPUT_CLASS =
  "w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs text-slate-800 outline-none transition-[border-color,box-shadow] duration-150 placeholder:text-slate-500 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20";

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
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-900">
            Auditoria e revisão
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Itens com confiança abaixo de 80% ficam destacados para revisão.
          </p>
        </div>

        <a
          href={canDownload ? downloadUrl : undefined}
          aria-disabled={!canDownload}
          onClick={(e) => {
            if (!canDownload) e.preventDefault();
          }}
          className={`inline-flex min-h-11 items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 sm:min-h-0 ${
            canDownload
              ? "bg-indigo-600 text-white shadow-sm hover:bg-indigo-500"
              : "pointer-events-none cursor-not-allowed bg-slate-100 text-slate-600"
          }`}
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          Baixar Tudo Organizado (.zip)
        </a>
      </div>

      {editError && (
        <div
          role="alert"
          className="soft-pop mx-5 mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          {editError}
        </div>
      )}

      {documentos.length === 0 ? (
        <div
          role="status"
          className="px-5 py-8 text-center text-sm text-slate-700"
        >
          Nenhum documento para exibir neste lote.
        </div>
      ) : (
      <div className="overflow-x-visible overscroll-x-contain sm:overflow-x-auto">
        <table className="audit-table w-full min-w-full table-fixed text-left text-xs sm:min-w-[760px]">
          <colgroup>
            <col className="w-[16%]" />
            <col className="w-[24%]" />
            <col className="w-[16%]" />
            <col className="w-[12%]" />
            <col className="w-[12%]" />
            <col className="w-[20%]" />
          </colgroup>
          <thead className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-3 py-3">Original</th>
              <th className="px-3 py-3">Nome Sugerido / Cliente</th>
              <th className="px-3 py-3">Categoria</th>
              <th className="px-3 py-3">Competência</th>
              <th className="px-3 py-3">Confiança</th>
              <th className="px-3 py-3 text-right">Ações</th>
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
                  className={`transition-colors duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                    isLowConf
                      ? "bg-amber-50/40"
                      : doc.status === "error"
                        ? "bg-red-50/30"
                        : doc.status === "skipped"
                          ? "bg-slate-50/60"
                          : "bg-white"
                  }`}
                >
                  <td data-label="ORIGINAL" className="px-3 py-3.5 align-top">
                    <div
                      className="truncate font-medium text-slate-800"
                      title={doc.arquivo_original}
                    >
                      {doc.arquivo_original}
                    </div>
                    {doc.alerta.ativo && doc.alerta.mensagem && (
                      <details className="mt-1 max-w-full text-[11px] text-amber-950">
                        <summary className="inline-flex min-h-7 cursor-pointer list-none items-center gap-1 rounded-md bg-amber-100 px-2 py-1 font-semibold text-amber-950 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-amber-900">
                          <AlertCircle
                            className="h-3.5 w-3.5 shrink-0"
                            aria-hidden="true"
                          />
                          {doc.alerta.tipos.includes("duplicidade")
                            ? "Duplicado"
                            : "Alerta"}
                        </summary>
                        <p className="soft-pop mt-1 max-w-full break-words leading-relaxed">
                          {doc.alerta.mensagem}
                        </p>
                      </details>
                    )}
                    {doc.erro_motivo && (
                      <div className="mt-1 text-[11px] text-red-700">
                        {doc.erro_motivo}
                      </div>
                    )}
                  </td>

                  <td data-label="NOME / CLIENTE" className="px-3 py-3.5 align-top">
                    {isEditing ? (
                      <div className="edit-reveal space-y-1.5">
                        <input
                          name="nome_sugerido"
                          autoComplete="off"
                          autoFocus
                          aria-label="Nome sugerido"
                          value={draft.nome_sugerido ?? ""}
                          onChange={(e) =>
                            setDraft({ ...draft, nome_sugerido: e.target.value })
                          }
                          className={INPUT_CLASS}
                        />
                        <input
                          name="cliente_identificado"
                          autoComplete="off"
                          aria-label="Cliente identificado"
                          value={draft.cliente_identificado ?? ""}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              cliente_identificado: e.target.value,
                            })
                          }
                          className={INPUT_CLASS}
                        />
                      </div>
                    ) : isValid ? (
                      <div className="min-w-0">
                        <div
                          className="truncate font-medium text-slate-900"
                          title={doc.nome_sugerido ?? undefined}
                        >
                          {doc.nome_sugerido}
                        </div>
                        <div
                          className="mt-0.5 truncate text-[11px] text-slate-500"
                          title={doc.cliente_identificado ?? undefined}
                        >
                          {doc.cliente_identificado}
                        </div>
                      </div>
                    ) : (
                      <span className="text-slate-500">—</span>
                    )}
                  </td>

                  <td data-label="CATEGORIA" className="px-3 py-3.5 align-top">
                    {isEditing ? (
                      <select
                        name="categoria"
                        aria-label="Categoria"
                        value={draft.categoria ?? "Outros"}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            categoria: e.target.value as CategoriaDocumento,
                          })
                        }
                        className={`edit-reveal ${INPUT_CLASS} bg-white`}
                      >
                        {CATEGORIAS.map((cat) => (
                          <option key={cat} value={cat}>
                            {cat}
                          </option>
                        ))}
                      </select>
                    ) : doc.categoria ? (
                      <span className="inline-flex rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600">
                        {doc.categoria}
                      </span>
                    ) : (
                      <span className="text-slate-500">—</span>
                    )}
                  </td>

                  <td data-label="COMPETÊNCIA" className="px-3 py-3.5 align-top">
                    {isEditing ? (
                      <input
                        name="competencia"
                        autoComplete="off"
                        aria-label="Competência"
                        value={draft.competencia ?? ""}
                        placeholder="YYYY-MM"
                        onChange={(e) =>
                          setDraft({ ...draft, competencia: e.target.value })
                        }
                        className={`edit-reveal ${INPUT_CLASS}`}
                      />
                    ) : (
                      <span className="text-slate-700">
                        {doc.competencia ?? "—"}
                      </span>
                    )}
                  </td>

                  <td data-label="CONFIANÇA" className="px-3 py-3.5 align-top">
                    {isValid && doc.confianca !== null ? (
                      <div className="flex items-center gap-1">
                        <span
                          className={`inline-flex rounded-md px-2 py-0.5 font-semibold tabular-nums ${
                            isLowConf
                              ? "bg-amber-100 text-amber-950"
                              : "bg-emerald-50 text-emerald-700"
                          }`}
                        >
                          {doc.confianca}%
                        </span>
                        {doc.justificativa && (
                          <JustificationTooltip text={doc.justificativa} />
                        )}
                      </div>
                    ) : doc.status === "error" ? (
                      <span className="inline-flex rounded-md bg-red-50 px-2 py-0.5 font-semibold text-red-800">
                        Erro
                      </span>
                    ) : doc.status === "skipped" ? (
                      <span className="inline-flex rounded-md bg-slate-100 px-2 py-0.5 font-semibold text-slate-600">
                        Ignorado
                      </span>
                    ) : (
                      <span className="text-slate-500">Processando</span>
                    )}
                  </td>

                  <td data-label="AÇÕES" className="px-3 py-3.5 text-right align-top">
                    {isEditing ? (
                      <div className="inline-flex gap-1">
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => saveEdit(doc.doc_id)}
                          aria-label="Salvar edição"
                          className="edit-reveal inline-flex h-8 w-8 items-center justify-center rounded-md bg-indigo-600 text-white transition duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] hover:bg-indigo-500 active:scale-[0.95] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-1 disabled:opacity-50"
                        >
                          <Check className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(null);
                            setEditError(null);
                          }}
                          aria-label="Cancelar edição"
                          className="edit-reveal inline-flex h-8 w-8 items-center justify-center rounded-md bg-slate-100 text-slate-700 transition duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] hover:bg-slate-200 active:scale-[0.95] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 focus-visible:ring-offset-1"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    ) : isValid ? (
                      <button
                        type="button"
                        onClick={() => startEdit(doc)}
                        aria-label={`Editar ${doc.arquivo_original}`}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-slate-600 transition-colors duration-150 hover:bg-slate-100 hover:text-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-1"
                      >
                        <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        Editar
                      </button>
                    ) : doc.status === "error" && doc.retryable ? (
                      <button
                        type="button"
                        onClick={() => onRetryDoc(doc.doc_id)}
                        className="inline-flex items-center gap-1 rounded-md bg-red-50 px-2 py-1.5 font-medium text-red-700 transition-colors duration-150 hover:bg-red-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-1"
                      >
                        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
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
      )}
    </div>
  );
}
