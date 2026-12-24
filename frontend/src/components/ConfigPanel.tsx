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

const FIELD_CLASS =
  "min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none transition-[border-color,box-shadow] duration-150 placeholder:text-slate-500 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500 sm:min-h-0";

const LABEL_CLASS = "mb-1.5 block text-xs font-medium text-slate-600";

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
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 sm:gap-5 lg:grid-cols-3">
        <div>
          <label htmlFor="preset-select" className={LABEL_CLASS}>
            Checklist Esperado
          </label>
          <select
            id="preset-select"
            name="preset"
            disabled={disabled}
            value={presetId}
            onChange={(e) => onPresetChange(e.target.value)}
            className={FIELD_CLASS}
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
          <label htmlFor="competencia-input" className={LABEL_CLASS}>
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
            className={FIELD_CLASS}
          />
        </div>

        <div className="sm:col-span-2 lg:col-span-1">
          <label htmlFor="telefone-input" className={LABEL_CLASS}>
            WhatsApp (opcional)
          </label>
          <div
            className={`flex overflow-hidden rounded-xl border border-slate-200 transition-[border-color,box-shadow] duration-150 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/20 ${
              disabled ? "bg-slate-50" : "bg-white"
            }`}
          >
            <span className="inline-flex shrink-0 select-none items-center gap-1.5 border-r border-slate-200 bg-slate-50 px-2.5 text-sm font-medium text-slate-700">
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
              className="min-h-11 min-w-0 flex-1 bg-transparent px-3 py-2.5 text-sm text-slate-800 outline-none placeholder:text-slate-500 disabled:cursor-not-allowed disabled:text-slate-500 sm:min-h-0"
            />
          </div>
        </div>
      </div>

      {activePreset && (
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[11px] text-slate-500">
          <span className="font-medium text-slate-600">Checklist obrigatório</span>
          {activePreset.categorias_obrigatorias.map((cat) => (
            <span
              key={cat}
              className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600"
            >
              {cat}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-start gap-2.5 rounded-xl bg-slate-50 px-4 py-3 text-[11px] leading-relaxed text-slate-600">
        <ShieldAlert
          className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400"
          aria-hidden="true"
        />
        <p>
          <strong className="font-semibold text-slate-700">
            Aviso de privacidade (LGPD):
          </strong>{" "}
          em ambiente com chave Gemini Free Tier, evite documentos reais com dados
          sensíveis. Em produção, use chave Paid Tier.
        </p>
      </div>
    </div>
  );
}
