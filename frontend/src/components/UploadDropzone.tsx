import { useRef, useState } from "react";
import { FolderOpen, FileArchive, Trash2, Upload } from "lucide-react";

interface UploadDropzoneProps {
  files: File[];
  onFilesChange: (files: File[]) => void;
  disabled?: boolean;
}

function getFileKey(file: File): string {
  const rel = (file as File & { webkitRelativePath?: string }).webkitRelativePath;
  return `${rel || file.name}:${file.size}:${file.lastModified}`;
}

export function UploadDropzone({
  files,
  onFilesChange,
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
        className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
          dragging
            ? "border-indigo-500 bg-indigo-50"
            : "border-slate-300 bg-slate-50 hover:border-indigo-400 hover:bg-indigo-50/30"
        }`}
      >
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-indigo-100 text-indigo-600">
          <Upload className="h-6 w-6" />
        </div>
        <p className="mt-3 text-sm font-semibold text-slate-800">
          Arraste e solte documentos, comprovantes ou arquivos .zip
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Aceitos: .pdf, .png, .jpg, .jpeg e .zip (até 50 arquivos válidos / 20 MB cada)
        </p>

        <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
          <button
            type="button"
            disabled={disabled}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-50"
          >
            <FileArchive className="h-4 w-4 text-indigo-600" />
            Selecionar Arquivos / .zip
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={() => folderInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-50"
          >
            <FolderOpen className="h-4 w-4 text-indigo-600" />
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
      </div>

      {files.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white">
          <div className="flex items-center justify-between border-b border-slate-100 px-3 py-2">
            <span className="text-xs font-medium text-slate-600">
              {files.length} arquivo(s) selecionado(s)
            </span>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onFilesChange([])}
              className="text-xs font-medium text-red-600 hover:text-red-700 disabled:opacity-50"
            >
              Limpar lista
            </button>
          </div>
          <ul className="max-h-40 divide-y divide-slate-100 overflow-y-auto text-xs">
            {files.map((file, idx) => {
              const display =
                (file as File & { webkitRelativePath?: string }).webkitRelativePath ||
                file.name;
              return (
                <li
                  key={getFileKey(file)}
                  className="flex items-center justify-between gap-2 px-3 py-2"
                >
                  <span className="truncate text-slate-700" title={display}>
                    {display}
                  </span>
                  <button
                    type="button"
                    disabled={disabled}
                    aria-label={`Remover ${display}`}
                    onClick={() => onFilesChange(files.filter((_, i) => i !== idx))}
                    className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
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
