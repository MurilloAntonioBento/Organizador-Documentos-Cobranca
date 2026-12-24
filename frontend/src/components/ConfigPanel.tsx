import { ShieldAlert } from "lucide-react";
import type { PresetChecklist } from "../types/batch";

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
  const formatTelefone = (value: string) => {
    let digits = value.replace(/\D/g, "");
    if (digits.startsWith("55") && digits.length > 11) digits = digits.slice(2);
    digits = digits.slice(0, 11);
    if (!digits) return "";

    const ddd = digits.slice(0, 2);
    const numero = digits.slice(2);
    const tamanhoPrefixo = digits.length > 10 ? 5 : 4;
    let formatted = ddd.length === 2 ? `(${ddd})` : `(${ddd}`;
    if (numero) formatted += ` ${numero.slice(0, tamanhoPrefixo)}`;
    if (numero.length > tamanhoPrefixo) formatted += `-${numero.slice(tamanhoPrefixo)}`;
    return formatted;
  };
  const localPhoneDigits = (value: string) => {
    let digits = value.replace(/\D/g, "");
    if (digits.startsWith("55") && digits.length > 11) digits = digits.slice(2);
    return digits.slice(0, 11);
  };
  const telefoneDigits = localPhoneDigits(telefone);
  const handleTelefoneChange = (value: string) => {
    const digits = localPhoneDigits(value);
    onTelefoneChange(digits ? `55${digits}` : "");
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
            disabled={disabled}
            value={presetId}
            onChange={(e) => onPresetChange(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100 disabled:opacity-50"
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
            type="month"
            disabled={disabled}
            value={competencia}
            onChange={(e) => onCompetenciaChange(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100 disabled:opacity-50"
          />
        </div>

        <div>
          <label
            htmlFor="telefone-input"
            className="mb-1 block text-xs font-medium text-slate-700"
          >
            WhatsApp (opcional)
          </label>
          <div className="flex overflow-hidden rounded-lg border border-slate-300 bg-white focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-100">
            <span className="inline-flex shrink-0 items-center border-r border-slate-300 bg-slate-50 px-3 text-sm font-medium text-slate-700">
              <span aria-hidden="true" className="mr-1.5">🇧🇷</span>+55
            </span>
            <input
              id="telefone-input"
              type="tel"
              disabled={disabled}
              value={formatTelefone(telefoneDigits)}
              onChange={(e) => handleTelefoneChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key !== "Backspace") return;
                const input = e.currentTarget;
                const caret = input.selectionStart ?? input.value.length;
                if (caret > 0 && /[()\- ]/.test(input.value[caret - 1] ?? "")) {
                  e.preventDefault();
                  handleTelefoneChange(telefoneDigits.slice(0, -1));
                }
              }}
              placeholder="(11) 99999-8888"
              className="min-w-0 flex-1 px-3 py-2 text-sm text-slate-800 focus:outline-none disabled:opacity-50"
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
