import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.integrations.models import DriveFile
from app.modules.integrations.services.drive_file_service import (
    DriveFileNotFoundError,
    DriveFileService,
    reason_for,
)
from app.modules.integrations.services.google_drive_client import DrivePdf
from app.modules.patients.services.patient_service import PatientNotFoundError, PatientService
from app.shared.rls import bind_current_user

CriarDono = Callable[[], uuid.UUID]
Montar = Callable[[uuid.UUID], tuple[DriveFileService, PatientService]]


def _pdf(drive_id: str, nome: str) -> DrivePdf:
    return DrivePdf(drive_id, nome, 1000, datetime(2026, 12, 13, tzinfo=UTC))


@pytest.fixture
def montar(sessao_da_aplicacao: Session) -> Montar:
    def criar(dono: uuid.UUID) -> tuple[DriveFileService, PatientService]:
        bind_current_user(sessao_da_aplicacao, dono)
        pacientes = PatientService(sessao_da_aplicacao, dono)
        return DriveFileService(sessao_da_aplicacao, dono, pacientes), pacientes

    return criar


def _todos(servico: DriveFileService) -> Sequence[DriveFile]:
    return servico.list_files(identified=None, patient_id=None, limit=100, offset=0)


def _situacoes(servico: DriveFileService) -> dict[str, tuple[bool, str | None]]:
    arquivos = servico.list_files(identified=None, patient_id=None, limit=100, offset=0)
    return {f.name: (f.patient_id is not None, reason_for(f)) for f in arquivos}


def test_deveria_associar_pelo_nome_com_numero_pelo_nome_unico_e_deixar_o_resto_nao_identificado(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    pacientes.create("Maria Exemplo", "0123", None)
    pacientes.create("João Teste", None, None)
    pacientes.create("Ana Fictícia", "0001", None)
    pacientes.create("Ana Fictícia", "0002", None)

    # Act
    servico.apply_listing(
        [
            _pdf("1", "Maria Exemplo - 0123.pdf"),
            _pdf("2", "joão teste.pdf"),
            _pdf("3", "Ana Fictícia.pdf"),
            _pdf("4", "Ana Fictícia - 0002.pdf"),
            _pdf("5", "Maria Exemplos.pdf"),
            _pdf("6", "Pessoa Inexistente.pdf"),
            _pdf("7", " - 0123.pdf"),
        ]
    )

    # Assert
    assert _situacoes(servico) == {
        "Maria Exemplo - 0123.pdf": (True, None),
        "joão teste.pdf": (True, None),
        "Ana Fictícia.pdf": (False, "ambiguous"),
        "Ana Fictícia - 0002.pdf": (True, None),
        "Maria Exemplos.pdf": (False, "patient_not_found"),
        "Pessoa Inexistente.pdf": (False, "patient_not_found"),
        " - 0123.pdf": (False, "invalid_name"),
    }


def test_deveria_nao_associar_a_paciente_de_outro_profissional_nem_a_arquivado(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    _, pacientes_de_outro = montar(criar_dono())
    pacientes_de_outro.create("Maria Exemplo", None, None)
    servico, pacientes = montar(criar_dono())
    arquivado = pacientes.create("João Teste", None, None)
    pacientes.archive(arquivado.id)

    # Act
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf"), _pdf("2", "João Teste.pdf")])

    # Assert
    assert _situacoes(servico) == {
        "Maria Exemplo.pdf": (False, "patient_not_found"),
        "João Teste.pdf": (False, "patient_not_found"),
    }


def test_deveria_atualizar_o_indice_renomeando_removendo_e_acrescentando_sem_duplicar(
    sessao_da_aplicacao: Session, montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, _ = montar(criar_dono())
    servico.apply_listing([_pdf("1", "A.pdf"), _pdf("2", "B.pdf")])

    # Act
    resumo = servico.apply_listing([_pdf("1", "A renomeado.pdf"), _pdf("3", "C.pdf")])

    # Assert
    assert set(_situacoes(servico)) == {"A renomeado.pdf", "C.pdf"}
    assert (resumo.added, resumo.removed) == (1, 1)
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM drive_files")).scalar_one() == 2


def test_deveria_reavaliar_a_regra_automatica_quando_o_paciente_for_cadastrado_depois(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf")])
    pacientes.create("Maria Exemplo", None, None)

    # Act
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf")])

    # Assert
    assert _situacoes(servico) == {"Maria Exemplo.pdf": (True, None)}


def test_deveria_preservar_a_decisao_manual_nas_sincronizacoes_seguintes(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    escolhido = pacientes.create("Paciente Escolhido", None, None)
    pacientes.create("Maria Exemplo", None, None)
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf"), _pdf("2", "Sem Padrão.pdf")])
    manual = servico.list_files(identified=True, patient_id=None, limit=10, offset=0)[0]
    servico.associate(manual.id, escolhido.id)  # manda "Maria Exemplo.pdf" para outro paciente

    # Act
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf"), _pdf("2", "Sem Padrão.pdf")])

    # Assert
    atual = servico.list_files(identified=None, patient_id=escolhido.id, limit=10, offset=0)
    assert [f.name for f in atual] == ["Maria Exemplo.pdf"]
    assert atual[0].association_source == "manual"


def test_deveria_associar_e_desfazer_manualmente_sem_a_regra_automatica_reassociar(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    maria = pacientes.create("Maria Exemplo", None, None)
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf")])
    arquivo = servico.list_files(identified=None, patient_id=None, limit=10, offset=0)[0]

    # Act
    desfeito = servico.unassociate(arquivo.id)
    apos_desfazer = (desfeito.patient_id, reason_for(desfeito))
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf")])
    depois_da_sync = _situacoes(servico)
    refeito = servico.associate(arquivo.id, maria.id)

    # Assert
    assert apos_desfazer == (None, "unlinked")
    assert depois_da_sync == {"Maria Exemplo.pdf": (False, "unlinked")}
    assert refeito.patient_id == maria.id and refeito.association_source == "manual"


def test_deveria_tratar_paciente_e_arquivo_de_outro_profissional_como_inexistentes(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico_a, pacientes_a = montar(criar_dono())
    paciente_de_a = pacientes_a.create("Maria Exemplo", None, None)
    servico_a.apply_listing([_pdf("1", "Qualquer.pdf")])
    arquivo_de_a = servico_a.list_files(identified=None, patient_id=None, limit=10, offset=0)[0]
    servico_b, pacientes_b = montar(criar_dono())
    servico_b.apply_listing([_pdf("9", "Do B.pdf")])
    arquivo_de_b = servico_b.list_files(identified=None, patient_id=None, limit=10, offset=0)[0]
    paciente_de_b = pacientes_b.create("Carlos Teste", None, None)

    # Act e Assert
    with pytest.raises(PatientNotFoundError):
        servico_b.associate(arquivo_de_b.id, paciente_de_a.id)
    with pytest.raises(DriveFileNotFoundError):
        servico_b.associate(arquivo_de_a.id, paciente_de_b.id)
    with pytest.raises(DriveFileNotFoundError):
        servico_b.unassociate(arquivo_de_a.id)
    assert list(_situacoes(servico_b)) == ["Do B.pdf"]


def test_deveria_listar_com_filtros_de_situacao_e_de_paciente_mostrando_o_motivo(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    maria = pacientes.create("Maria Exemplo", None, None)
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf"), _pdf("2", "Fora do padrão")])

    # Act
    nao_identificados = servico.list_files(identified=False, patient_id=None, limit=10, offset=0)
    da_maria = servico.list_files(identified=None, patient_id=maria.id, limit=10, offset=0)

    # Assert
    assert [(f.drive_file_id, reason_for(f)) for f in nao_identificados] == [("2", "invalid_name")]
    assert [f.name for f in da_maria] == ["Maria Exemplo.pdf"]


def _indexar(
    servico: DriveFileService, pacientes: PatientService
) -> tuple[dict[str, uuid.UUID], uuid.UUID]:
    """Cria a paciente fictícia, indexa dois PDFs e devolve os ids por nome e o da paciente."""
    paciente = pacientes.create("Maria Exemplo", None, None)
    servico.apply_listing(
        [
            _pdf("1", "Maria Exemplo.pdf"),
            _pdf("2", "Sem Dono Conhecido.pdf"),
        ]
    )
    arquivos = _todos(servico)
    return {arquivo.name: arquivo.id for arquivo in arquivos}, paciente.id


def test_deveria_devolver_id_nome_e_tamanho_dos_arquivos_do_paciente_na_ordem_pedida(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    paciente = pacientes.create("Maria Exemplo", None, None)
    servico.apply_listing([_pdf("1", "Maria Exemplo.pdf"), _pdf("2", "maria exemplo - 0.pdf")])
    ids = {f.name: f.id for f in _todos(servico)}
    for arquivo_id in ids.values():
        servico.associate(arquivo_id, paciente.id)
    pedido = [ids["maria exemplo - 0.pdf"], ids["Maria Exemplo.pdf"]]

    # Act
    resultado = servico.files_of_patient(paciente.id, pedido)

    # Assert
    assert [(a.id, a.name, a.size_bytes) for a in resultado] == [
        (pedido[0], "maria exemplo - 0.pdf", 1000),
        (pedido[1], "Maria Exemplo.pdf", 1000),
    ]


def test_deveria_recusar_arquivo_nao_associado_ou_de_outro_paciente_ou_inexistente(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    servico, pacientes = montar(criar_dono())
    ids, paciente_id = _indexar(servico, pacientes)
    outra = pacientes.create("Outra Pessoa", None, None)

    # Act / Assert
    with pytest.raises(DriveFileNotFoundError):
        servico.files_of_patient(paciente_id, [ids["Sem Dono Conhecido.pdf"]])
    with pytest.raises(DriveFileNotFoundError):
        servico.files_of_patient(outra.id, [ids["Maria Exemplo.pdf"]])
    with pytest.raises(DriveFileNotFoundError):
        servico.files_of_patient(paciente_id, [uuid.uuid4()])


def test_deveria_tratar_arquivo_de_outro_dono_como_inexistente(
    montar: Montar, criar_dono: CriarDono
) -> None:
    # Arrange
    dono_a, dono_b = criar_dono(), criar_dono()
    servico_a, pacientes_a = montar(dono_a)
    ids, _ = _indexar(servico_a, pacientes_a)
    servico_b, pacientes_b = montar(dono_b)
    paciente_b = pacientes_b.create("Maria Exemplo", None, None)

    # Act / Assert
    with pytest.raises(DriveFileNotFoundError):
        servico_b.files_of_patient(paciente_b.id, [ids["Maria Exemplo.pdf"]])
