from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas import CategoriaDocumento, DocumentoClassificado
from app.services.gemini_classifier import ClassifierError
from tests.conftest import make_digital_pdf_bytes, make_settings


class MultiStepClassifier:
    def __init__(self) -> None:
        self.fail_once = True

    async def classify_text(self, filename: str, text: str, competencia_referencia: str) -> DocumentoClassificado:
        if "retry_me" in filename and self.fail_once:
            self.fail_once = False
            raise ClassifierError("Timeout temporário.", retryable=True)
        cat = CategoriaDocumento.EXTRATO if "extrato" in filename else CategoriaDocumento.NOTA_FISCAL
        return DocumentoClassificado(
            cliente_identificado="Padaria Sol LTDA",
            categoria=cat,
            competencia=competencia_referencia,
            nome_sugerido=f"{competencia_referencia}_PadariaSol_{cat.value.replace(' ', '')}.pdf",
            confianca=91,
            justificativa="Classificação de teste S4.",
        )

    async def classify_bytes(
        self, filename: str, data: bytes, mime_type: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        return await self.classify_text(filename, "", competencia_referencia)


class LongNameClassifier:
    async def classify_text(
        self, filename: str, text: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        return DocumentoClassificado(
            cliente_identificado="C" * 160,
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia=competencia_referencia,
            nome_sugerido=("N" * 175) + ".pdf",
            confianca=95,
            justificativa="Documento sintético para testar limites do ZIP.",
        )

    async def classify_bytes(
        self, filename: str, data: bytes, mime_type: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        return await self.classify_text(filename, "", competencia_referencia)


def test_CHK_02_CHK_03_CHK_04_AUD_02_AUD_03_EXP_01_EXP_02_edit_and_export_zip(
    tmp_path: Path,
) -> None:
    app = create_app(settings=make_settings(tmp_path), classifier=MultiStepClassifier())
    pdf1 = make_digital_pdf_bytes("Nota Fiscal 1 emitida para Padaria Sol LTDA em dezembro 2026.")
    pdf2 = make_digital_pdf_bytes("Extrato bancario de dezembro 2026 Padaria Sol LTDA saldo final.")

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[
                ("files", ("nf1.pdf", pdf1, "application/pdf")),
                ("files", ("extrato.pdf", pdf2, "application/pdf")),
                ("files", ("nf1_dup.pdf", pdf1, "application/pdf")),
            ],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 202
        batch_id = resp.json()["batch_id"]

        batch = client.get(f"/api/batches/{batch_id}").json()
        assert batch["metricas"] == {
            "total_arquivos_processados": 3,
            "pendencias_encontradas": 1,
            "tempo_economizado_minutos": 6,
        }
        assert batch["checklists"][0]["pendencias"] == ["Comprovante"]

        nf_doc = next(d for d in batch["documentos"] if d["arquivo_original"] == "nf1.pdf")
        bad_patch = client.patch(
            f"/api/batches/{batch_id}/documents/{nf_doc['doc_id']}",
            json={"nome_sugerido": "../hack.exe", "competencia": "2026-99"},
        )
        assert bad_patch.status_code == 422

        good_patch = client.patch(
            f"/api/batches/{batch_id}/documents/{nf_doc['doc_id']}",
            json={
                "nome_sugerido": "2026-12_PadariaSol_ComprovanteManual.pdf",
                "categoria": "Comprovante",
            },
        )
        assert good_patch.status_code == 200
        updated = good_patch.json()
        assert updated["metricas"]["pendencias_encontradas"] == 0
        assert updated["checklists"][0]["pendencias"] == []

        zip_resp = client.get(f"/api/batches/{batch_id}/download")
        assert zip_resp.status_code == 200
        assert zip_resp.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
            names = sorted(zf.namelist())
            assert "Padaria Sol LTDA/2026-12_PadariaSol_ComprovanteManual.pdf" in names
            assert "Padaria Sol LTDA/2026-12_PadariaSol_Extrato.pdf" in names
            assert "Padaria Sol LTDA/2026-12_PadariaSol_NotaFiscal.pdf" in names


def test_AUD_04_EXP_03_retry_and_empty_zip_guard(tmp_path: Path) -> None:
    classifier = MultiStepClassifier()
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    pdf = make_digital_pdf_bytes("Documento fiscal para teste de retry Padaria Sol LTDA dezembro 2026.")

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("retry_me.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        batch_id = resp.json()["batch_id"]
        batch = client.get(f"/api/batches/{batch_id}").json()
        assert batch["status"] == "failed"
        assert batch["checklists"] == []
        assert batch["mensagens_whatsapp"] == []
        assert batch["metricas"]["pendencias_encontradas"] == 3

        # Nenhum documento válido -> download retorna 409.
        assert client.get(f"/api/batches/{batch_id}/download").status_code == 409

        doc_id = batch["documentos"][0]["doc_id"]
        assert client.patch(
            f"/api/batches/{batch_id}/documents/{doc_id}",
            json={"cliente_identificado": "Outro"},
        ).status_code == 409

        retry_resp = client.post(f"/api/batches/{batch_id}/documents/{doc_id}/retry")
        assert retry_resp.status_code == 202

        after = client.get(f"/api/batches/{batch_id}").json()
        assert after["status"] == "completed"
        assert after["documentos"][0]["status"] == "classified"


def test_LIFE_01_delete_and_orphan_ttl_purge_remove_temp_dirs(tmp_path: Path) -> None:
    import os
    import time
    import asyncio

    settings = make_settings(tmp_path)
    settings.batch_ttl_seconds = 60
    app = create_app(settings=settings, classifier=MultiStepClassifier())
    pdf = make_digital_pdf_bytes("Documento para testar ciclo de vida TTL e DELETE Padaria Sol.")

    # Cria diretório órfão antigo simulando crash anterior.
    orphan_dir = settings.temp_storage_dir / "orphan-batch-123"
    orphan_dir.mkdir(parents=True, exist_ok=True)
    (orphan_dir / "stale.pdf").write_bytes(pdf)
    old_ts = time.time() - 3600
    os.utime(orphan_dir, (old_ts, old_ts))

    with TestClient(app) as client:
        # Startup lifespan deve ter removido o diretório órfão.
        assert not orphan_dir.exists()

        resp = client.post(
            "/api/batches",
            files=[("files", ("life.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        batch_id = resp.json()["batch_id"]
        batch_dir = settings.temp_storage_dir / batch_id
        assert batch_dir.exists()

        del_resp = client.delete(f"/api/batches/{batch_id}")
        assert del_resp.status_code == 204
        assert not batch_dir.exists()
        assert client.get(f"/api/batches/{batch_id}").status_code == 404
        assert client.delete(f"/api/batches/{batch_id}").status_code == 404

    # Verifica purge direto em store.
    assert asyncio.run(app.state.store.purge_expired()) == 0


def test_SEC_02_zip_caps_stem_and_client_folder_preserving_extension_and_collisions(
    tmp_path: Path,
) -> None:
    app = create_app(settings=make_settings(tmp_path), classifier=LongNameClassifier())
    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files=[
                (
                    "files",
                    (
                        "one.pdf",
                        make_digital_pdf_bytes("Synthetic document one, Company C."),
                        "application/pdf",
                    ),
                ),
                (
                    "files",
                    (
                        "two.pdf",
                        make_digital_pdf_bytes("Synthetic document two, Company C."),
                        "application/pdf",
                    ),
                ),
            ],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        batch_id = response.json()["batch_id"]
        archive_response = client.get(f"/api/batches/{batch_id}/download")

    assert response.status_code == 202
    assert archive_response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
        names = sorted(archive.namelist())

    folder_name, first_filename = names[0].split("/", maxsplit=1)
    _, second_filename = names[1].split("/", maxsplit=1)
    assert len(folder_name) == 120
    assert len(first_filename.removesuffix(".pdf")) == 120
    assert len(second_filename.removesuffix(".pdf")) == 125
    assert second_filename.endswith("_dup2.pdf")
    assert all(name.endswith(".pdf") for name in names)
