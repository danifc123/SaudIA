"""Cenário fictício dos testes de laudos: dono com modelo confirmado, paciente e arquivos."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.modules.identity.services.ai_credential_service import AICredentialService
from app.modules.integrations.models import DriveFile
from app.modules.integrations.services.drive_file_service import DriveFileService
from app.modules.integrations.services.google_drive_client import DrivePdf
from app.modules.patients.services.patient_service import PatientService
from app.modules.reports.services.report_content import load_content, store_content
from app.modules.reports.services.report_service import ReportService
from app.modules.templates.models import Template
from app.modules.templates.services.asset_service import TemplateAssetService
from app.modules.templates.services.template_service import TemplateService
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso

CHAVE = Fernet.generate_key().decode()
NOME_ARQUIVO = "Relatorio Reconhecivel.pdf"
ESTRUTURA: dict[str, Any] = {
    "schema_version": 1,
    "blocks": [
        {
            "type": "text",
            "id": "t",
            "text": "{{avaliacao}} {{nascimento}} {{observacao}} {{clinica}}",
        }
    ],
    "fields": [
        {"id": "avaliacao", "label": "Avaliação", "kind": "variable", "instruction": "Resumir"},
        {
            "id": "nascimento",
            "label": "Nascimento",
            "kind": "variable",
            "data_type": "date",
            "instruction": "Data de nascimento",
        },
        {"id": "observacao", "label": "Observação", "kind": "variable", "instruction": "Notas"},
        {"id": "clinica", "label": "Clínica", "kind": "fixed", "value": "Clínica Fictícia"},
    ],
}


class Cenario:
    """Dono com modelo confirmado, paciente, dois arquivos associados e credencial de IA."""

    def __init__(
        self, sessao: Session, relogio: RelogioFalso, dono: uuid.UUID, *, com_numero: bool = False
    ) -> None:
        bind_current_user(sessao, dono)
        self.sessao, self.dono = sessao, dono
        credenciais = AICredentialService(sessao, dono, CHAVE, allow_fake=True)
        self.credenciais = credenciais
        self.pacientes = PatientService(sessao, dono)
        self.arquivos = DriveFileService(sessao, dono, self.pacientes)
        self.modelos = TemplateService(sessao, dono, CHAVE, credenciais, relogio)
        self.imagens = TemplateAssetService(sessao, dono, CHAVE)
        self.servico = ReportService(
            sessao,
            dono,
            CHAVE,
            self.modelos,
            self.imagens,
            self.pacientes,
            self.arquivos,
            credenciais,
            relogio,
        )
        numero, nascimento = ("0123", date(2015, 3, 9)) if com_numero else (None, None)
        self.paciente = self.pacientes.create("Maria Exemplo Silva", numero, nascimento)
        self.arquivos.apply_listing(
            [
                DrivePdf("d1", NOME_ARQUIVO, 100, datetime(2026, 12, 1, tzinfo=UTC)),
                DrivePdf("d2", "Maria Exemplo Silva.pdf", 200, datetime(2026, 12, 2, tzinfo=UTC)),
            ]
        )
        self.ids = [f.id for f in sessao.query(DriveFile).order_by(DriveFile.name)]
        for arquivo_id in self.ids:
            self.arquivos.associate(arquivo_id, self.paciente.id)
        self.modelo = self._modelo("confirmed")

    def com_credencial(self) -> "Cenario":
        self.credenciais.save("fake", "m", "chave-ficticia", None)
        return self

    def _modelo(self, estado: str) -> Template:
        modelo = Template(
            owner_id=self.dono,
            name=f"Modelo {estado}",
            status=estado,
            content=ESTRUTURA,
            page_count=1,
            declared_no_patient_data_at=datetime.now(UTC),
        )
        self.sessao.add(modelo)
        self.sessao.flush()
        return modelo

    def rascunho(self, valores: dict[str, str | None] | None = None, estado: str = "draft") -> Any:
        """Cria um laudo e o leva direto ao estado pedido, com valores fictícios."""
        laudo = self.criar()
        conteudo = load_content(laudo, CHAVE)
        conteudo.values = valores or {
            "avaliacao": "Texto reconhecivel do rascunho",
            "nascimento": "09/03/2015",
            "observacao": None,
        }
        for arquivo in conteudo.files:
            arquivo.used = True
        store_content(laudo, conteudo, CHAVE)
        laudo.status = estado
        self.sessao.flush()
        return laudo

    def criar(self, **mudancas: Any) -> Any:
        pedido: dict[str, Any] = {
            "template_id": self.modelo.id,
            "patient_id": self.paciente.id,
            "file_ids": self.ids,
            "files_confirmed": True,
        } | mudancas
        return self.servico.create(**pedido)
