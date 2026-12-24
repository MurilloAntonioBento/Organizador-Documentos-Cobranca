import { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import type { PresetChecklist } from "../types/batch";

function formatTelefoneDigits(digits: string): string {
  if (!digits) return "";
  if (digits.length <= 2) return `(${digits}`;
  if (digits.length <= 7) return `(${digits.slice(0, 2)}) ${digits.slice(2)}`;
  return `(${digits.slice(0, 2)}) ${digits.slice(2, 7)}-${digits.slice(7)}`;
}

function extractLocalDigits(value: string): string {
  const rawDigits = value.replace(/\D/g, "");
  const hasDdi = value.trim().startsWith("+55") || rawDigits.startsWith("55");
  return (hasDdi ? rawDigits.slice(2) : rawDigits).slice(0, 11);
}

interface ConfigPanelProps {
  presets: PresetChecklist[];
  presetId: string;
  onPresetChange: (presetId: string) => void;
  competencia: string;
  onCompetenciaChange: (value: string) => void;
  telefone: string;
  onTelefoneChange: (value: string) => void;
  disabled?: boolean;
}

export function ConfigPanel({
  presets,
  presetId,
  onPresetChange,
  competencia,
  onCompetenciaChange,
  telefone,
  onTelefoneChange,
  disabled = false,
}: ConfigPanelProps) {
  const activePreset = presets.find((p) => p.preset_id === presetId);
  const [localDigits, setLocalDigits] = useState(() => extractLocalDigits(telefone));

  useEffect(() => {
    setLocalDigits(extractLocalDigits(telefone));
  }, [telefone]);

  const handleTelefoneChange = (value: string) => {
    const digits = value.replace(/\D/g, "").slice(0, 11);
    setLocalDigits(digits);
    onTelefoneChange(digits.length > 0 ? `55${digits}` : "");
  };

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <div>
          <label
            htmlFor="preset-select"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            Checklist Esperado
          </label>
          <select
            id="preset-select"
            name="preset"
            disabled={disabled}
            value={presetId}
            onChange={(e) => onPresetChange(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 outline-none transition-[border-color,box-shadow] duration-150 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:opacity-50"
          >
            {presets.map((p) => (
              <option key={p.preset_id} value={p.preset_id}>
                {p.nome}
              </option>
            ))}
            {presets.length === 0 && (
              <>
                <option value="simples_nacional">Simples Nacional</option>
                <option value="lucro_presumido">Lucro Presumido</option>
                <option value="bpo_financeiro">BPO Financeiro</option>
              </>
            )}
          </select>
        </div>

        <div>
          <label
            htmlFor="competencia-input"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            Competência de Referência
          </label>
          <input
            id="competencia-input"
            name="competencia"
            type="month"
            autoComplete="off"
            disabled={disabled}
            value={competencia}
            onChange={(e) => onCompetenciaChange(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 outline-none transition-[border-color,box-shadow] duration-150 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 disabled:opacity-50"
          />
        </div>

        <div>
          <label
            htmlFor="telefone-input"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            WhatsApp (opcional)
          </label>
          <div
            className={`flex overflow-hidden rounded-lg border border-slate-300 bg-white transition-[border-color,box-shadow] duration-150 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-100 ${
              disabled ? "opacity-50" : ""
            }`}
          >
            <span className="inline-flex shrink-0 select-none items-center gap-1.5 border-r border-slate-300 bg-slate-50 px-2.5 text-sm font-medium text-slate-700">
              <svg
                aria-hidden="true"
                viewBox="0 0 24 16"
                className="h-3.5 w-5 shrink-0 rounded-[2px]"
              >
                <rect width="24" height="16" fill="#009C3B" />
                <polygon points="12 2 22 8 12 14 2 8" fill="#FFDF00" />
                <circle cx="12" cy="8" r="4" fill="#002776" />
                <path
                  d="M8.1 7.3c2.1-.8 5.5-.5 7.8.9"
                  fill="none"
                  stroke="#FFFFFF"
                  strokeWidth="0.9"
                />
              </svg>
              <span>+55</span>
            </span>
            <input
              id="telefone-input"
              name="whatsapp"
              type="tel"
              inputMode="tel"
              autoComplete="tel-national"
              spellCheck={false}
              disabled={disabled}
              value={formatTelefoneDigits(localDigits)}
              onChange={(e) => handleTelefoneChange(e.target.value)}
              placeholder="(11) 99999-8888"
              className="min-w-0 flex-1 px-3 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-500 disabled:opacity-50"
            />
          </div>
        </div>
      </div>

      {activePreset && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
          <span className="font-medium">Itens obrigatórios:</span>
          {activePreset.categorias_obrigatorias.map((cat) => (
            <span
              key={cat}
              className="rounded-full bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700"
            >
              {cat}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2.5 text-xs text-amber-900">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <p>
          <strong>Aviso de privacidade (LGPD):</strong> caso este ambiente esteja
          utilizando chave Gemini Free Tier, evite enviar documentos reais com dados
          pessoais ou fiscais sensíveis. Em produção, utilize chave Paid Tier.
        </p>
      </div>
    </div>
  );
}
