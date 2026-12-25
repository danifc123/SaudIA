import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.modules.templates.models import Template, TemplateAsset
from app.modules.templates.repositories.template_asset_repository import TemplateAssetRepository
from app.modules.templates.repositories.template_repository import TemplateRepository
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]


def _imagem(dono: uuid.UUID, modelo: uuid.UUID, origem: str = "uploaded") -> TemplateAsset:
    return TemplateAsset(
        owner_id=dono,
        template_id=modelo,
        role="logo",
        mime="image/png",
        width_px=40,
        height_px=20,
        size_bytes=3,
        source=origem,
        content_encrypted=b"cifrado",
    )


@pytest.fixture
def cenario(
    sessao_da_aplicacao: Session, criar_dono: CriarDono
) -> tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID]:
    """Repositório, dois donos fictícios e um modelo do primeiro."""
    a, b = criar_dono(), criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    modelo = TemplateRepository(sessao_da_aplicacao).add(
        Template(
            owner_id=a,
            name="Avaliação",
            status="review",
            page_count=1,
            declared_no_patient_data_at=datetime.now(UTC),
        )
    )
    return TemplateAssetRepository(sessao_da_aplicacao), a, b, modelo.id


def test_deveria_buscar_a_imagem_do_dono_e_devolver_none_para_a_de_outro(
    cenario: tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    repositorio, a, b, modelo = cenario
    imagem = repositorio.add(_imagem(a, modelo))

    # Act
    do_dono = repositorio.get(a, modelo, imagem.id)
    de_outro = repositorio.get(b, modelo, imagem.id)

    # Assert
    assert do_dono is not None and de_outro is None


def test_deveria_listar_contar_e_devolver_os_ids_so_do_modelo_do_dono(
    cenario: tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    repositorio, a, b, modelo = cenario
    primeira = repositorio.add(_imagem(a, modelo))
    segunda = repositorio.add(_imagem(a, modelo, "extracted"))

    # Act
    listadas = repositorio.list_by_template(a, modelo)
    total = repositorio.count(a, modelo)
    ids = repositorio.ids_of_template(a, modelo)

    # Assert
    assert {i.id for i in listadas} == {primeira.id, segunda.id}
    assert total == 2
    assert ids == {primeira.id, segunda.id}
    assert repositorio.count(b, modelo) == 0 and repositorio.ids_of_template(b, modelo) == set()


def test_deveria_apagar_so_as_imagens_extraidas_do_modelo(
    cenario: tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    repositorio, a, _, modelo = cenario
    enviada = repositorio.add(_imagem(a, modelo, "uploaded"))
    repositorio.add(_imagem(a, modelo, "extracted"))

    # Act
    apagadas = repositorio.delete_extracted(a, modelo)

    # Assert
    assert apagadas == 1
    assert repositorio.ids_of_template(a, modelo) == {enviada.id}


def test_deveria_devolver_o_conteudo_cifrado_so_das_imagens_pedidas_do_dono(
    cenario: tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    repositorio, a, b, modelo = cenario
    pedida = repositorio.add(_imagem(a, modelo))
    repositorio.add(_imagem(a, modelo))

    # Act
    do_dono = repositorio.contents(a, modelo, [pedida.id])
    de_outro = repositorio.contents(b, modelo, [pedida.id])

    # Assert
    assert [i.content_encrypted for i in do_dono] == [b"cifrado"]
    assert de_outro == []


def test_deveria_excluir_a_imagem(
    cenario: tuple[TemplateAssetRepository, uuid.UUID, uuid.UUID, uuid.UUID],
) -> None:
    # Arrange
    repositorio, a, _, modelo = cenario
    imagem = repositorio.add(_imagem(a, modelo))

    # Act
    repositorio.delete(imagem)

    # Assert
    assert repositorio.get(a, modelo, imagem.id) is None
