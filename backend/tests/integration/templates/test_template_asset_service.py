import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.templates.models import Template
from app.modules.templates.repositories.template_repository import TemplateRepository
from app.modules.templates.services.asset_service import (
    MAX_ASSETS_PER_TEMPLATE,
    AssetInUseError,
    AssetLimitError,
    AssetNotFoundError,
    TemplateAssetService,
)
from app.modules.templates.services.images import InvalidImageError, normalize_image
from app.modules.templates.services.template_service import InvalidStateError, TemplateNotFoundError
from app.shared.crypto import decrypt_bytes
from app.shared.rls import bind_current_user
from tests.support.images import gerar_jpeg, gerar_png

CHAVE = Fernet.generate_key().decode()
CriarDono = Callable[[], uuid.UUID]
NovoModelo = Callable[..., Template]
Servico = Callable[[uuid.UUID], TemplateAssetService]


@pytest.fixture
def servico(sessao_da_aplicacao: Session) -> Servico:
    """Monta o service das imagens para um dono já ligado à sessão."""

    def montar(dono: uuid.UUID) -> TemplateAssetService:
        bind_current_user(sessao_da_aplicacao, dono)
        return TemplateAssetService(sessao_da_aplicacao, dono, CHAVE)

    return montar


@pytest.fixture
def novo_modelo(sessao_da_aplicacao: Session) -> NovoModelo:
    """Cria um modelo fictício do dono, no estado e com a estrutura pedidos."""

    def criar(
        dono: uuid.UUID, status: str = "review", content: dict[str, Any] | None = None
    ) -> Template:
        bind_current_user(sessao_da_aplicacao, dono)
        return TemplateRepository(sessao_da_aplicacao).add(
            Template(
                owner_id=dono,
                name=f"Modelo {uuid.uuid4().hex[:6]}",
                status=status,
                page_count=1,
                content=content,
                declared_no_patient_data_at=datetime.now(UTC),
            )
        )

    return criar


def _estrutura_com_logo(asset_id: uuid.UUID) -> dict[str, Any]:
    return {
        "schema_version": 2,
        "blocks": [
            {
                "type": "image",
                "id": "logo",
                "role": "logo",
                "width_mm": 30,
                "height_mm": 15,
                "asset_id": str(asset_id),
            }
        ],
        "fields": [],
    }


# region Envio
def test_deveria_guardar_o_png_cifrado_com_origem_enviada_e_os_metadados(
    sessao_da_aplicacao: Session, servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)
    png = gerar_png(40, 20)

    # Act
    imagem = servico(dono).upload(modelo.id, png, "logo")

    # Assert
    assert (imagem.role, imagem.mime, imagem.source) == ("logo", "image/png", "uploaded")
    assert (imagem.width_px, imagem.height_px) == (40, 20)
    cifrado: bytes = sessao_da_aplicacao.execute(
        text("SELECT content_encrypted FROM template_assets WHERE id = :id"), {"id": imagem.id}
    ).scalar_one()
    assert b"\x89PNG" not in bytes(cifrado)
    assert decrypt_bytes(bytes(cifrado), CHAVE) == normalize_image(png).data


@pytest.mark.parametrize("status", ["review", "confirmed"])
def test_deveria_aceitar_imagem_em_modelo_em_revisao_ou_confirmado(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono, status: str
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono, status)

    # Act
    imagem = servico(dono).upload(modelo.id, gerar_jpeg(), "image")

    # Assert
    assert imagem.mime == "image/jpeg"


@pytest.mark.parametrize("status", ["importing", "failed"])
def test_deveria_recusar_imagem_em_modelo_importando_ou_falho_sem_gravar_nada(
    sessao_da_aplicacao: Session,
    servico: Servico,
    novo_modelo: NovoModelo,
    criar_dono: CriarDono,
    status: str,
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono, status)

    # Act
    with pytest.raises(InvalidStateError):
        servico(dono).upload(modelo.id, gerar_png(), "logo")

    # Assert
    total = sessao_da_aplicacao.execute(text("SELECT count(*) FROM template_assets")).scalar_one()
    assert total == 0


def test_deveria_responder_modelo_inexistente_para_o_modelo_de_outro_dono(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    modelo_de_a = novo_modelo(a)

    # Act e Assert
    with pytest.raises(TemplateNotFoundError):
        servico(b).upload(modelo_de_a.id, gerar_png(), "logo")


def test_deveria_recusar_arquivo_que_nao_e_imagem_sem_gravar_nada(
    sessao_da_aplicacao: Session, servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)

    # Act
    with pytest.raises(InvalidImageError):
        servico(dono).upload(modelo.id, b"nao sou uma imagem", "logo")

    # Assert
    total = sessao_da_aplicacao.execute(text("SELECT count(*) FROM template_assets")).scalar_one()
    assert total == 0


def test_deveria_recusar_a_decima_primeira_imagem_do_modelo(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)
    for _ in range(MAX_ASSETS_PER_TEMPLATE):
        servico(dono).upload(modelo.id, gerar_png(), "image")

    # Act e Assert
    with pytest.raises(AssetLimitError):
        servico(dono).upload(modelo.id, gerar_png(), "image")
    assert len(servico(dono).list_assets(modelo.id)) == MAX_ASSETS_PER_TEMPLATE


# endregion


# region Consulta, download e exclusão
def test_deveria_listar_so_as_imagens_do_modelo_do_dono(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    modelo_a, modelo_b = novo_modelo(a), novo_modelo(b)
    do_a = servico(a).upload(modelo_a.id, gerar_png(), "logo")
    servico(b).upload(modelo_b.id, gerar_png(), "logo")

    # Act
    listadas = servico(a).list_assets(modelo_a.id)

    # Assert
    assert [i.id for i in listadas] == [do_a.id]
    with pytest.raises(TemplateNotFoundError):
        servico(b).list_assets(modelo_a.id)


def test_deveria_baixar_o_arquivo_descriptografado_com_o_tipo(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)
    png = gerar_png(40, 20)
    imagem = servico(dono).upload(modelo.id, png, "logo")

    # Act
    baixada = servico(dono).download(modelo.id, imagem.id)

    # Assert
    assert baixada.data == normalize_image(png).data
    assert baixada.mime == "image/png"


def test_deveria_responder_imagem_inexistente_para_imagem_de_outro_dono_ou_de_outro_modelo(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    modelo_a, outro_modelo_a, modelo_b = novo_modelo(a), novo_modelo(a), novo_modelo(b)
    imagem = servico(a).upload(modelo_a.id, gerar_png(), "logo")

    # Act e Assert
    with pytest.raises(AssetNotFoundError):
        servico(b).download(modelo_b.id, imagem.id)
    with pytest.raises(AssetNotFoundError):
        servico(a).download(outro_modelo_a.id, imagem.id)
    with pytest.raises(AssetNotFoundError):
        servico(a).delete(modelo_a.id, uuid.uuid4())


def test_deveria_excluir_a_imagem_livre(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)
    imagem = servico(dono).upload(modelo.id, gerar_png(), "logo")

    # Act
    servico(dono).delete(modelo.id, imagem.id)

    # Assert
    assert servico(dono).list_assets(modelo.id) == []


def test_deveria_recusar_a_exclusao_da_imagem_usada_pela_estrutura_do_modelo(
    sessao_da_aplicacao: Session, servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)
    imagem = servico(dono).upload(modelo.id, gerar_png(), "logo")
    modelo.content = _estrutura_com_logo(imagem.id)
    sessao_da_aplicacao.flush()

    # Act
    with pytest.raises(AssetInUseError):
        servico(dono).delete(modelo.id, imagem.id)

    # Assert
    assert len(servico(dono).list_assets(modelo.id)) == 1


# endregion


# region Interface para o módulo de laudos
def test_deveria_devolver_o_conteudo_so_das_imagens_pedidas_que_sao_do_modelo_do_dono(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    a, b = criar_dono(), criar_dono()
    modelo_a, modelo_b = novo_modelo(a), novo_modelo(b)
    pedida = servico(a).upload(modelo_a.id, gerar_png(40, 20), "logo")
    servico(a).upload(modelo_a.id, gerar_png(10, 10), "image")
    de_b = servico(b).upload(modelo_b.id, gerar_png(), "logo")

    # Act
    conteudos = servico(a).contents_for(modelo_a.id, [pedida.id, de_b.id, uuid.uuid4()])

    # Assert
    assert [c.id for c in conteudos] == [pedida.id]
    assert conteudos[0].data == normalize_image(gerar_png(40, 20)).data
    assert (conteudos[0].role, conteudos[0].mime) == ("logo", "image/png")


def test_deveria_devolver_lista_vazia_quando_nenhuma_imagem_e_pedida(
    servico: Servico, novo_modelo: NovoModelo, criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    modelo = novo_modelo(dono)

    # Act
    conteudos = servico(dono).contents_for(modelo.id, [])

    # Assert
    assert conteudos == []


# endregion
