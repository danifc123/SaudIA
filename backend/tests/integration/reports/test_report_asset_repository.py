import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.reports.models import Report, ReportAsset
from app.modules.reports.repositories.report_asset_repository import ReportAssetRepository
from app.modules.reports.repositories.report_repository import ReportRepository
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
Cenario = tuple[Session, ReportRepository, ReportAssetRepository, uuid.UUID, uuid.UUID, Report]


def _imagem(dono: uuid.UUID, laudo: uuid.UUID, arquivo: uuid.UUID | None = None) -> ReportAsset:
    return ReportAsset(
        owner_id=dono,
        report_id=laudo,
        asset_id=arquivo or uuid.uuid4(),
        role="logo",
        mime="image/png",
        width_px=40,
        height_px=20,
        content_encrypted=b"cifrado",
    )


@pytest.fixture
def cenario(sessao_da_aplicacao: Session, criar_dono: CriarDono) -> Cenario:
    """Sessão, repositórios, dois donos fictícios e um laudo do primeiro (com paciente)."""
    a, b = criar_dono(), criar_dono()
    bind_current_user(sessao_da_aplicacao, a)
    paciente = uuid.uuid4()
    sessao_da_aplicacao.execute(
        text("INSERT INTO patients (id, owner_id, name) VALUES (:id, :dono, 'Paciente Fictício')"),
        {"id": paciente, "dono": a},
    )
    laudo = ReportRepository(sessao_da_aplicacao).add(
        Report(owner_id=a, patient_id=paciente, status="draft", content_encrypted="cifrado")
    )
    return (
        sessao_da_aplicacao,
        ReportRepository(sessao_da_aplicacao),
        ReportAssetRepository(sessao_da_aplicacao),
        a,
        b,
        laudo,
    )


def test_deveria_buscar_a_imagem_do_laudo_com_o_conteudo_e_so_para_o_dono(cenario: Cenario) -> None:
    # Arrange
    _, _, imagens, a, b, laudo = cenario
    arquivo = uuid.uuid4()
    imagens.add(_imagem(a, laudo.id, arquivo))

    # Act
    do_dono = imagens.get(a, laudo.id, arquivo)
    de_outro = imagens.get(b, laudo.id, arquivo)

    # Assert
    assert do_dono is not None and do_dono.content_encrypted == b"cifrado"
    assert de_outro is None


def test_deveria_listar_as_imagens_do_laudo_do_dono(cenario: Cenario) -> None:
    # Arrange
    _, _, imagens, a, b, laudo = cenario
    primeira = imagens.add(_imagem(a, laudo.id))
    segunda = imagens.add(_imagem(a, laudo.id))

    # Act
    do_dono = imagens.list_by_report(a, laudo.id)
    de_outro = imagens.list_by_report(b, laudo.id)

    # Assert
    assert {i.id for i in do_dono} == {primeira.id, segunda.id}
    assert de_outro == []


def test_deveria_recusar_a_mesma_imagem_duas_vezes_no_mesmo_laudo(cenario: Cenario) -> None:
    # Arrange
    sessao, _, imagens, a, _, laudo = cenario
    arquivo = uuid.uuid4()
    imagens.add(_imagem(a, laudo.id, arquivo))

    # Act e Assert
    with pytest.raises(IntegrityError), sessao.begin_nested():
        imagens.add(_imagem(a, laudo.id, arquivo))


def test_deveria_excluir_as_imagens_quando_o_laudo_e_excluido(cenario: Cenario) -> None:
    # Arrange
    sessao, laudos, imagens, a, _, laudo = cenario
    imagens.add(_imagem(a, laudo.id))
    sessao.expire_all()

    # Act
    laudos.delete(laudo)
    sessao.flush()

    # Assert
    total: int = sessao.execute(text("SELECT count(*) FROM report_assets")).scalar_one()
    assert total == 0


def test_deveria_excluir_as_imagens_quando_o_paciente_e_excluido(cenario: Cenario) -> None:
    # Arrange
    sessao, _, imagens, a, _, laudo = cenario
    imagens.add(_imagem(a, laudo.id))

    # Act
    sessao.execute(text("DELETE FROM patients WHERE id = :id"), {"id": laudo.patient_id})

    # Assert
    total: int = sessao.execute(text("SELECT count(*) FROM report_assets")).scalar_one()
    assert total == 0


def test_deveria_manter_as_imagens_do_laudo_quando_o_modelo_e_excluido(cenario: Cenario) -> None:
    # Arrange
    sessao, _, imagens, a, _, laudo = cenario
    modelo = uuid.uuid4()
    sessao.execute(
        text(
            "INSERT INTO templates (id, owner_id, name, status, page_count,"
            " declared_no_patient_data_at) VALUES (:id, :dono, 'Modelo', 'confirmed', 1, now())"
        ),
        {"id": modelo, "dono": a},
    )
    laudo.template_id = modelo
    imagens.add(_imagem(a, laudo.id))

    # Act
    sessao.execute(text("DELETE FROM templates WHERE id = :id"), {"id": modelo})

    # Assert
    total: int = sessao.execute(text("SELECT count(*) FROM report_assets")).scalar_one()
    assert total == 1
