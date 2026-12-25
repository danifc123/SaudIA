"""Regressão: o que o service de laudos grava precisa sobreviver ao fim da sessão da requisição.

Os demais testes usam uma sessão transacional compartilhada, que esconde a falta de `commit`.
Aqui a operação roda numa sessão própria, que é fechada (como o `get_session` de produção), e o
resultado é relido por outra conexão.
"""

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.integrations.models import DriveFile
from app.modules.integrations.services.drive_file_service import DriveFileService
from app.modules.integrations.services.google_drive_client import DrivePdf
from app.modules.patients.services.patient_service import PatientService
from app.modules.reports.services.report_service import ReportService
from app.modules.templates.models import Template
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import TemplateService
from app.shared.rls import bind_current_user

CHAVE = Fernet.generate_key().decode()
ESTRUTURA: dict[str, Any] = {
    "schema_version": 1,
    "blocks": [{"type": "text", "id": "t", "text": "{{campo}}"}],
    "fields": [{"id": "campo", "label": "Campo", "kind": "variable", "instruction": "Preencher"}],
}
TABELAS_DO_DONO = ("reports", "drive_files", "templates", "ai_credentials", "jobs", "patients")


@pytest.fixture
def dono(engine: Engine, esquema_migrado: None) -> Iterator[uuid.UUID]:
    """Profissional fictício realmente gravado; ele e seus dados são removidos ao final."""
    usuario = uuid.uuid4()
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "INSERT INTO users (id, email, name, password_hash, role, status,"
                " must_change_password, totp_enabled, failed_attempts) VALUES (:id, :email,"
                " 'Fictício', 'hash', 'profissional', 'active', false, false, 0)"
            ),
            {"id": usuario, "email": f"{usuario.hex[:10]}@exemplo.test"},
        )
    yield usuario
    with engine.begin() as conexao:
        for tabela in TABELAS_DO_DONO:
            conexao.execute(text(f"DELETE FROM {tabela} WHERE owner_id = :id"), {"id": usuario})
        conexao.execute(text("DELETE FROM users WHERE id = :id"), {"id": usuario})


def _montar(sessao: Session, dono: uuid.UUID) -> ReportService:
    credenciais = AICredentialService(sessao, dono, CHAVE, allow_fake=True)
    pacientes = PatientService(sessao, dono)
    return ReportService(
        sessao,
        dono,
        CHAVE,
        TemplateService(sessao, dono, CHAVE, credenciais),
        TemplateAssetService(sessao, dono, CHAVE),
        pacientes,
        DriveFileService(sessao, dono, pacientes),
        credenciais,
    )


def test_deveria_persistir_o_laudo_e_a_tarefa_de_geracao_depois_de_fechar_a_sessao(
    engine: Engine, dono: uuid.UUID
) -> None:
    # Arrange
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)

    def requisicao(acao: Callable[[Session], Any]) -> Any:
        with fabrica() as sessao:
            bind_current_user(sessao, dono)
            return acao(sessao)

    def preparar(sessao: Session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
        AICredentialService(sessao, dono, CHAVE, allow_fake=True).save("fake", "m", "k", None)
        paciente = PatientService(sessao, dono).create("Maria Exemplo", None, None)
        modelo = Template(
            owner_id=dono,
            name="Modelo",
            status="confirmed",
            content=ESTRUTURA,
            page_count=1,
            declared_no_patient_data_at=datetime.now(UTC),
        )
        sessao.add(modelo)
        arquivos = DriveFileService(sessao, dono, PatientService(sessao, dono))
        arquivos.apply_listing([DrivePdf("d1", "Maria Exemplo.pdf", 10, None)])
        arquivo = sessao.query(DriveFile).one()
        sessao.commit()
        return modelo.id, paciente.id, arquivo.id

    modelo, paciente, arquivo = requisicao(preparar)

    # Act
    requisicao(
        lambda s: _montar(s, dono).create(
            template_id=modelo, patient_id=paciente, file_ids=[arquivo], files_confirmed=True
        )
    )

    # Assert
    with engine.connect() as conexao:
        laudos = conexao.execute(
            text("SELECT status, generate_job_id FROM reports WHERE owner_id = :id"), {"id": dono}
        ).all()
        tarefas = conexao.execute(
            text("SELECT payload FROM jobs WHERE owner_id = :id AND type = 'report.generate'"),
            {"id": dono},
        ).all()
    assert [(laudo.status, laudo.generate_job_id is not None) for laudo in laudos] == [
        ("generating", True)
    ]
    assert len(tarefas) == 1
