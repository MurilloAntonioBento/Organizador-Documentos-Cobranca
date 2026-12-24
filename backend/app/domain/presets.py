from __future__ import annotations

from app.schemas import CategoriaDocumento, PresetChecklist

PRESETS: dict[str, PresetChecklist] = {
    "simples_nacional": PresetChecklist(
        preset_id="simples_nacional",
        nome="Simples Nacional",
        categorias_obrigatorias=[
            CategoriaDocumento.NOTA_FISCAL,
            CategoriaDocumento.EXTRATO,
            CategoriaDocumento.COMPROVANTE,
        ],
    ),
    "lucro_presumido": PresetChecklist(
        preset_id="lucro_presumido",
        nome="Lucro Presumido",
        categorias_obrigatorias=[
            CategoriaDocumento.NOTA_FISCAL,
            CategoriaDocumento.EXTRATO,
            CategoriaDocumento.COMPROVANTE,
            CategoriaDocumento.BOLETO,
        ],
    ),
    "bpo_financeiro": PresetChecklist(
        preset_id="bpo_financeiro",
        nome="BPO Financeiro",
        categorias_obrigatorias=[
            CategoriaDocumento.EXTRATO,
            CategoriaDocumento.COMPROVANTE,
            CategoriaDocumento.BOLETO,
        ],
    ),
}


def list_presets() -> list[PresetChecklist]:
    return list(PRESETS.values())


def get_preset(preset_id: str) -> PresetChecklist | None:
    return PRESETS.get(preset_id)
