"""Cópia das imagens do modelo para o laudo na criação."""

import copy
import logging
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.reports.models import Report
from app.modules.reports.repositories.report_asset_repository import ReportAssetRepository
from app.shared.crypto import decrypt_bytes
from tests.integration.reports.cenario import CHAVE, ESTRUTURA, Cenario
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png

CriarDono = Any
ASSINATURA_PNG = b"\x89PNG"


@pytest.fixture
def cenario(sessao_da_aplicacao: Session, relogio: RelogioFalso, criar_dono: CriarDono) -> Cenario:
    return Cenario(sessao_da_aplicacao, relogio, criar_dono()).com_credencial()


def _com_logo(cenario: Cenario, png: bytes | None = None) -> uuid.UUID:
    """Envia um logo ao modelo e o liga ao bloco de imagem da estrutura. Retorna o id."""
    imagem = cenario.imagens.upload(cenario.modelo.id, png or gerar_png(40, 20), "logo")
    estrutura = copy.deepcopy(ESTRUTURA)
    estrutura["schema_version"] = 2
    estrutura["blocks"].insert(
        0,
        {
            "type": "image",
            "id": "logo",
            "role": "logo",
            "width_mm": 30,
            "height_mm": 15,
            "asset_id": str(imagem.id),
        },
    )
    cenario.modelo.content = estrutura
    cenario.sessao.flush()
    return imagem.id


def _copias(cenario: Cenario, laudo: Report) -> list[Any]:
    return ReportAssetRepository(cenario.sessao).list_by_report(cenario.dono, laudo.id)


def test_deveria_copiar_para_o_laudo_a_imagem_usada_pela_estrutura_do_modelo(
    cenario: Cenario,
) -> None:
    # Arrange
    png = gerar_png(40, 20)
    asset_id = _com_logo(cenario, png)

    # Act
    laudo = cenario.criar()

    # Assert
    copias = _copias(cenario, laudo)
    assert [(c.asset_id, c.role, c.mime, c.width_px, c.height_px) for c in copias] == [
        (asset_id, "logo", "image/png", 40, 20)
    ]
    guardada = ReportAssetRepository(cenario.sessao).get(cenario.dono, laudo.id, asset_id)
    assert guardada is not None
    assert decrypt_bytes(guardada.content_encrypted, CHAVE).startswith(ASSINATURA_PNG)


def test_deveria_guardar_a_copia_cifrada_sem_bytes_da_imagem_em_claro(cenario: Cenario) -> None:
    # Arrange
    _com_logo(cenario)

    # Act
    laudo = cenario.criar()

    # Assert
    bruto = cenario.sessao.execute(
        text("SELECT content_encrypted FROM report_assets WHERE report_id = :r"), {"r": laudo.id}
    ).scalar_one()
    assert ASSINATURA_PNG not in bytes(bruto)


def test_deveria_nao_copiar_nada_quando_o_modelo_nao_usa_imagens(cenario: Cenario) -> None:
    # Arrange e Act
    laudo = cenario.criar()

    # Assert
    assert _copias(cenario, laudo) == []


def test_deveria_copiar_so_as_imagens_que_a_estrutura_usa(cenario: Cenario) -> None:
    # Arrange
    usada = _com_logo(cenario)
    cenario.imagens.upload(cenario.modelo.id, gerar_png(10, 10), "image")  # sobra, sem uso

    # Act
    laudo = cenario.criar()

    # Assert
    assert [c.asset_id for c in _copias(cenario, laudo)] == [usada]


def test_deveria_manter_a_copia_no_laudo_depois_de_excluir_o_modelo(cenario: Cenario) -> None:
    # Arrange
    _com_logo(cenario)
    laudo = cenario.criar()

    # Act
    cenario.modelos.delete(cenario.modelo.id)

    # Assert
    assert len(_copias(cenario, laudo)) == 1


def test_deveria_remover_as_copias_ao_excluir_o_laudo(cenario: Cenario) -> None:
    # Arrange
    _com_logo(cenario)
    laudo = cenario.criar()
    laudo_id = laudo.id

    # Act
    cenario.servico.delete(laudo_id)

    # Assert
    restantes = cenario.sessao.execute(
        text("SELECT count(*) FROM report_assets WHERE report_id = :r"), {"r": laudo_id}
    ).scalar_one()
    assert restantes == 0


def test_deveria_remover_as_copias_ao_excluir_o_paciente(cenario: Cenario) -> None:
    # Arrange
    _com_logo(cenario)
    laudo = cenario.criar()
    laudo_id = laudo.id

    # Act
    cenario.pacientes.archive(cenario.paciente.id)
    cenario.pacientes.delete(cenario.paciente.id)

    # Assert
    restantes = cenario.sessao.execute(
        text("SELECT count(*) FROM report_assets WHERE report_id = :r"), {"r": laudo_id}
    ).scalar_one()
    assert restantes == 0


def test_deveria_registrar_na_copia_so_o_id_do_laudo_e_a_contagem(
    cenario: Cenario, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    _com_logo(cenario)
    caplog.set_level(logging.DEBUG)

    # Act
    laudo = cenario.criar()

    # Assert
    mensagens = [r.getMessage() for r in caplog.records if "report_assets_copied" in r.getMessage()]
    assert mensagens == [f"event=report_assets_copied report={laudo.id} count=1"]
