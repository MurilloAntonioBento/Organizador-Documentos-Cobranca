import { useRef, useState } from "react";
import { FolderOpen, FileArchive, Trash2, Upload } from "lucide-react";

interface UploadDropzoneProps {
  files: File[];
  onFilesChange: (files: File[]) => void;
  onLoadDemo: () => void;
  disabled?: boolean;
}

function getFileKey(file: File): string {
  const rel = (file as File & { webkitRelativePath?: string }).webkitRelativePath;
  return `${rel || file.name}:${file.size}:${file.lastModified}`;
}

export function UploadDropzone({
  files,
  onFilesChange,
  onLoadDemo,
  disabled = false,
}: UploadDropzoneProps) {
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);

  function addFiles(incoming: File[]) {
    if (incoming.length === 0) return;
    const seen = new Set(files.map(getFileKey));
    const merged = [...files];
    for (const f of incoming) {
      const key = getFileKey(f);
      if (!seen.has(key)) {
        seen.add(key);
        merged.push(f);
      }
    }
    onFilesChange(merged);
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    if (disabled) return;
    addFiles(Array.from(e.dataTransfer.files));
  }

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`group rounded-2xl border border-dashed px-6 py-9 text-center transition-[border-color,background-color] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] sm:py-10 ${
          dragging
            ? "border-indigo-500 bg-indigo-50/70"
            : "border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-slate-50"
        }`}
      >
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-white text-indigo-600 ring-1 ring-slate-200/80 transition-colors duration-200 group-hover:text-indigo-500">
          <Upload className="h-5 w-5" aria-hidden="true" />
        </div>
        <p className="mt-4 text-sm font-medium text-slate-800">
          Arraste e solte seus documentos
        </p>
        <p className="mt-1 text-xs text-slate-500">
          PDF, imagem ou .zip &bull; até 50 arquivos &bull; 20 MB por arquivo
        </p>

        <div className="mt-6 flex flex-col items-center justify-center gap-2 sm:flex-row sm:gap-3">
          <button
            type="button"
            disabled={disabled}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex min-h-11 w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition duration-150 hover:border-slate-400 hover:bg-slate-50 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 sm:min-h-0 sm:w-auto"
          >
            <FileArchive className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            Selecionar Arquivos / .zip
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={() => folderInputRef.current?.click()}
            className="inline-flex min-h-11 w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition duration-150 hover:border-slate-400 hover:bg-slate-50 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 sm:min-h-0 sm:w-auto"
          >
            <FolderOpen className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            Selecionar Pasta
          </button>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.png,.jpg,.jpeg,.zip"
          className="hidden"
          onChange={(e) => {
            addFiles(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
        <input
          ref={folderInputRef}
          type="file"
          multiple
          className="hidden"
          {...({ webkitdirectory: "", directory: "" } as Record<string, string>)}
          onChange={(e) => {
            addFiles(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />

        <button
          type="button"
          disabled={disabled}
          onClick={onLoadDemo}
          className="mt-4 inline-flex min-h-11 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-semibold text-indigo-800 transition duration-150 hover:border-indigo-300 hover:bg-indigo-100 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50"
        >
          Testar com lote de exemplo (dados fictícios)
        </button>
      </div>

      <p
        role="note"
        className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-900"
      >
        <strong className="font-semibold">Aviso de privacidade:</strong> não envie
        documentos com dados pessoais ou sensíveis reais usando o Gemini Free
        Tier. Para uso com clientes reais, use um tier pago sem retenção dos dados
        para treinamento; essa decisão depende de validação jurídica/operacional
        (C7). O lote de exemplo usa apenas dados fictícios.
      </p>

      {files.length > 0 && (
        <div className="soft-pop rounded-xl border border-slate-200 bg-white">
          <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-2.5">
            <span className="text-xs font-medium text-slate-600">
              {files.length} arquivo(s) selecionado(s)
            </span>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onFilesChange([])}
              className="rounded px-1 py-0.5 text-xs font-medium text-slate-500 transition-colors duration-150 hover:text-red-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2 disabled:opacity-50"
            >
              Limpar lista
            </button>
          </div>
          <ul className="max-h-44 divide-y divide-slate-100 overflow-y-auto text-xs">
            {files.map((file, idx) => {
              const display =
                (file as File & { webkitRelativePath?: string }).webkitRelativePath ||
                file.name;
              return (
                <li
                  key={getFileKey(file)}
                  className="flex items-center justify-between gap-3 px-4 py-2"
                >
                  <span className="truncate text-slate-700" title={display}>
                    {display}
                  </span>
                  <button
                    type="button"
                    disabled={disabled}
                    aria-label={`Remover ${display}`}
                    onClick={() => onFilesChange(files.filter((_, i) => i !== idx))}
                    className="rounded-md p-1.5 text-slate-500 transition duration-150 hover:bg-slate-100 hover:text-red-600 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-1"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
