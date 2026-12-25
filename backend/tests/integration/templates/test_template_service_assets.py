"""Ligação de imagens à estrutura do modelo e ciclo de vida na reimportação."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.templates.models import Template, TemplateAsset
from app.modules.templates.models.template_asset import EXTRACTED
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import InvalidTemplateError, TemplateService
from app.shared.crypto import encrypt_bytes
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso
from tests.support.images import gerar_png
from tests.support.pdfs import gerar_pdf

CHAVE = Fernet.generate_key().decode()
CriarDono = Callable[[], uuid.UUID]
Fabrica = Callable[[uuid.UUID], tuple[TemplateService, TemplateAssetService]]


def _estrutura(asset_id: uuid.UUID | None) -> dict[str, Any]:
    imagem: dict[str, Any] = {
        "type": "image",
        "id": "logo",
        "role": "logo",
        "width_mm": 30,
        "height_mm": 15,
    }
    if asset_id is not None:
        imagem["asset_id"] = str(asset_id)
    return {"schema_version": 2, "blocks": [imagem], "fields": []}


@pytest.fixture
def fabrica(sessao_da_aplicacao: Session, relogio: RelogioFalso) -> Fabrica:
    """Monta os services de modelo e de imagens de um dono, com credencial de IA fictícia."""

    def montar(dono: uuid.UUID) -> tuple[TemplateService, TemplateAssetService]:
        bind_current_user(sessao_da_aplicacao, dono)
        credenciais = AICredentialService(sessao_da_aplicacao, dono, CHAVE, allow_fake=True)
        if not credenciais.exists():
            credenciais.save("fake", "m", "chave-ficticia", None)
        return (
            TemplateService(sessao_da_aplicacao, dono, CHAVE, credenciais, relogio),
            TemplateAssetService(sessao_da_aplicacao, dono, CHAVE),
        )

    return montar


def _em_revisao(servico: TemplateService, sessao: Session) -> Template:
    modelo = servico.create(f"Modelo {uuid.uuid4().hex[:6]}", gerar_pdf(), declaration=True)
    modelo.content = _estrutura(None)
    modelo.status = "review"
    sessao.flush()
    return modelo


def test_deveria_aceitar_a_estrutura_que_liga_o_logo_a_uma_imagem_do_modelo(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelos, imagens = fabrica(dono)
    modelo = _em_revisao(modelos, sessao_da_aplicacao)
    logo = imagens.upload(modelo.id, gerar_png(), "logo")

    # Act
    atualizado = modelos.update(modelo.id, content=_estrutura(logo.id))

    # Assert
    assert atualizado.status == "review"
    assert atualizado.content is not None
    assert atualizado.content["blocks"][0]["asset_id"] == str(logo.id)


def test_deveria_dar_o_mesmo_erro_para_imagem_inexistente_de_outro_modelo_ou_de_outro_dono(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    modelos_a, imagens_a = fabrica(a)
    modelo = _em_revisao(modelos_a, sessao_da_aplicacao)
    outro_modelo = _em_revisao(modelos_a, sessao_da_aplicacao)
    de_outro_modelo = imagens_a.upload(outro_modelo.id, gerar_png(), "logo")
    modelos_b, imagens_b = fabrica(b)
    modelo_b = _em_revisao(modelos_b, sessao_da_aplicacao)
    de_outro_dono = imagens_b.upload(modelo_b.id, gerar_png(), "logo")
    modelos_a, _ = fabrica(a)

    # Act
    mensagens = []
    for alheia in (uuid.uuid4(), de_outro_modelo.id, de_outro_dono.id):
        with pytest.raises(InvalidTemplateError) as erro:
            modelos_a.update(modelo.id, content=_estrutura(alheia))
        mensagens.append(str(erro.value))

    # Assert
    assert len(set(mensagens)) == 1
    assert modelo.content == _estrutura(None)
    assert modelo.status == "review"


def test_deveria_apagar_so_as_imagens_extraidas_ao_reimportar(
    sessao_da_aplicacao: Session, fabrica: Fabrica, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelos, imagens = fabrica(dono)
    modelo = _em_revisao(modelos, sessao_da_aplicacao)
    enviada = imagens.upload(modelo.id, gerar_png(), "logo")
    TemplateAssetRepository(sessao_da_aplicacao).add(
        TemplateAsset(
            owner_id=dono,
            template_id=modelo.id,
            role="logo",
            mime="image/png",
            width_px=40,
            height_px=20,
            size_bytes=3,
            source=EXTRACTED,
            content_encrypted=encrypt_bytes(b"x", CHAVE),
        )
    )

    # Act
    modelos.reimport(modelo.id)

    # Assert
    assert [i.id for i in imagens.list_assets(modelo.id)] == [enviada.id]
