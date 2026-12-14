import uuid
from collections.abc import Callable
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.integrations.models import DriveConnection
from app.modules.integrations.services.drive_connection_service import (
    DriveConnectionService,
    DriveNotConfiguredError,
    InvalidFolderError,
    NoFolderError,
    NotConnectedError,
    SyncInProgressError,
)
from app.modules.integrations.services.google_drive_client import (
    GoogleDriveClient,
    GoogleOAuthConfig,
)
from app.modules.integrations.services.oauth_state import InvalidOAuthStateError
from app.shared.crypto import decrypt
from app.shared.rls import bind_current_user
from tests.support.clock import RelogioFalso

CriarDono = Callable[[], uuid.UUID]
TOKEN_ATUALIZACAO = "token-atualizacao-ficticio-reconhecivel"
PASTA = {"id": "pasta-1", "name": "Pacientes", "mimeType": "application/vnd.google-apps.folder"}


class Google:
    """Google simulado: responde na ordem e guarda os pedidos."""

    def __init__(self, *respostas: httpx.Response) -> None:
        self.respostas = list(respostas)
        self.pedidos: list[httpx.Request] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(requisicao)
        return self.respostas.pop(0) if self.respostas else httpx.Response(200, json={})


def _ok(corpo: object) -> httpx.Response:
    return httpx.Response(200, json=corpo)


@pytest.fixture
def montar(
    sessao_da_aplicacao: Session, settings_drive: Settings, relogio: RelogioFalso
) -> Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]]:
    """Cria o service de um dono novo, com o Google simulado pelas respostas informadas."""

    def criar(
        dono: uuid.UUID, *respostas: httpx.Response, configurado: bool = True
    ) -> tuple[DriveConnectionService, uuid.UUID, Google]:
        google = Google(*respostas)
        bind_current_user(sessao_da_aplicacao, dono)
        settings = (
            settings_drive
            if configurado
            else settings_drive.model_copy(update={"google_client_id": None})
        )
        config = GoogleOAuthConfig("id-ficticio", "segredo-google", "http://localhost/cb")
        cliente = GoogleDriveClient(
            config, http_client=httpx.Client(transport=httpx.MockTransport(google))
        )
        servico = DriveConnectionService(
            sessao_da_aplicacao, dono, settings, client=cliente, now=relogio
        )
        return servico, dono, google

    return criar


def _estado_da_url(url: str) -> str:
    return parse_qs(urlparse(url).query)["state"][0]


def _conectar(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], dono: uuid.UUID
) -> tuple[DriveConnectionService, Google]:
    servico, _, google = montar(
        dono, _ok({"access_token": "acesso", "refresh_token": TOKEN_ATUALIZACAO})
    )
    url = servico.start_authorization()
    servico.complete_authorization(_estado_da_url(url), "codigo-ficticio")
    return servico, google


def test_deveria_iniciar_a_autorizacao_gravando_so_o_hash_do_nonce_e_nenhum_token(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    servico, dono, _ = montar(criar_dono())

    # Act
    url = servico.start_authorization()

    # Assert
    conexao = sessao_da_aplicacao.query(DriveConnection).one()
    consulta = parse_qs(urlparse(url).query)
    assert conexao.status == "pending" and conexao.encrypted_refresh_token is None
    assert conexao.oauth_nonce_hash is not None and len(conexao.oauth_nonce_hash) == 64
    assert consulta["scope"] == ["https://www.googleapis.com/auth/drive.readonly"]
    assert consulta["state"][0] not in (conexao.oauth_nonce_hash or "")


def test_deveria_conectar_cifrando_o_token_e_apagar_o_nonce_de_uso_unico(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
    settings_drive: Settings,
) -> None:
    # Arrange
    servico, _ = _conectar(montar, criar_dono())

    # Act
    conexao = sessao_da_aplicacao.query(DriveConnection).one()
    bruto: str = sessao_da_aplicacao.execute(
        text("SELECT encrypted_refresh_token FROM drive_connections")
    ).scalar_one()

    # Assert
    assert conexao.status == "connected" and conexao.oauth_nonce_hash is None
    assert TOKEN_ATUALIZACAO not in bruto
    assert decrypt(bruto, settings_drive.encryption_key) == TOKEN_ATUALIZACAO
    assert servico.status().connection is not None


def test_deveria_recusar_estado_reutilizado_adulterado_ou_de_outro_profissional(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], criar_dono: CriarDono
) -> None:
    # Arrange
    dono = criar_dono()
    servico, google = _conectar(montar, dono)
    estado = _estado_da_url(servico.start_authorization())
    google.respostas.append(_ok({"access_token": "a", "refresh_token": "t2"}))
    servico.complete_authorization(estado, "c1")  # primeiro uso

    # Act e Assert
    with pytest.raises(InvalidOAuthStateError):
        servico.complete_authorization(estado, "c2")  # reutilizado
    with pytest.raises(InvalidOAuthStateError):
        servico.complete_authorization(estado[:-3] + "xyz", "c3")  # adulterado
    outro, _, _ = montar(criar_dono())
    with pytest.raises(InvalidOAuthStateError):
        outro.complete_authorization(estado, "c4")  # de outro profissional
    assert len(google.pedidos) >= 1


def test_deveria_manter_a_pasta_ao_reconectar_e_voltar_o_estado_para_conectado(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    dono = criar_dono()
    servico, google = _conectar(montar, dono)
    google.respostas += [_ok({"access_token": "a2"}), _ok(PASTA)]
    servico.choose_folder("pasta-1")
    conexao = sessao_da_aplicacao.query(DriveConnection).one()
    conexao.status = "needs_reconnect"
    sessao_da_aplicacao.flush()
    google.respostas.append(_ok({"access_token": "a3", "refresh_token": "novo-token"}))

    # Act
    servico.complete_authorization(_estado_da_url(servico.start_authorization()), "c")

    # Assert
    assert conexao.status == "connected" and conexao.folder_id == "pasta-1"


def test_deveria_exigir_a_configuracao_do_google_para_conectar_e_sincronizar(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], criar_dono: CriarDono
) -> None:
    # Arrange
    servico, _, _ = montar(criar_dono(), configurado=False)

    # Act e Assert
    with pytest.raises(DriveNotConfiguredError):
        servico.start_authorization()
    with pytest.raises(DriveNotConfiguredError):
        servico.request_sync()


def test_deveria_listar_pastas_e_escolher_uma_valida_e_recusar_a_invalida(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], criar_dono: CriarDono
) -> None:
    # Arrange
    servico, google = _conectar(montar, criar_dono())
    google.respostas += [
        _ok({"access_token": "a"}),
        _ok({"files": [{"id": "x", "name": "X"}]}),
        _ok({"access_token": "a"}),
        _ok(PASTA),
        _ok({"access_token": "a"}),
        httpx.Response(404, json={}),
    ]

    # Act
    pastas = servico.list_folders(None)
    escolhida = servico.choose_folder("pasta-1")
    with pytest.raises(InvalidFolderError):
        servico.choose_folder("inexistente")

    # Assert
    assert [p.id for p in pastas] == ["x"]
    assert (escolhida.folder_id, escolhida.folder_name) == ("pasta-1", "Pacientes")
    mantida = servico.status().connection
    assert mantida is not None and mantida.folder_id == "pasta-1"  # a pasta anterior não mudou


def test_deveria_exigir_conexao_para_listar_pastas_e_escolher_pasta(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], criar_dono: CriarDono
) -> None:
    # Arrange
    servico, _, _ = montar(criar_dono())

    # Act e Assert
    with pytest.raises(NotConnectedError):
        servico.list_folders(None)
    with pytest.raises(NotConnectedError):
        servico.choose_folder("pasta-1")


def test_deveria_marcar_precisa_reconectar_quando_o_google_recusar_o_token(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    servico, google = _conectar(montar, criar_dono())
    google.respostas.append(httpx.Response(400, json={"error": "invalid_grant"}))

    # Act
    with pytest.raises(NotConnectedError):
        servico.list_folders(None)

    # Assert
    conexao = sessao_da_aplicacao.query(DriveConnection).one()
    assert conexao.status == "needs_reconnect"
    assert conexao.last_error_code == "drive_authorization_revoked"


def test_deveria_desconectar_revogando_o_token_e_apagando_conexao_e_indice(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    dono = criar_dono()
    servico, google = _conectar(montar, dono)
    sessao_da_aplicacao.execute(
        text(
            "INSERT INTO drive_files (id, owner_id, drive_file_id, name)"
            " VALUES (gen_random_uuid(), :d, 'a', 'A.pdf')"
        ),
        {"d": dono},
    )

    # Act
    servico.disconnect()

    # Assert
    assert str(google.pedidos[-1].url).startswith("https://oauth2.googleapis.com/revoke")
    assert (
        sessao_da_aplicacao.execute(text("SELECT count(*) FROM drive_connections")).scalar_one()
        == 0
    )
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM drive_files")).scalar_one() == 0
    assert servico.status().connection is None


def test_deveria_desconectar_mesmo_quando_a_revogacao_no_google_falhar(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    servico, google = _conectar(montar, criar_dono())
    google.respostas.append(httpx.Response(503, text=TOKEN_ATUALIZACAO))

    # Act
    servico.disconnect()

    # Assert
    assert (
        sessao_da_aplicacao.execute(text("SELECT count(*) FROM drive_connections")).scalar_one()
        == 0
    )


def test_deveria_enfileirar_a_sincronizacao_travando_a_linha_e_recusar_a_segunda(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    servico, google = _conectar(montar, criar_dono())
    google.respostas += [_ok({"access_token": "a"}), _ok(PASTA)]
    servico.choose_folder("pasta-1")
    consultas: list[str] = []
    motor = sessao_da_aplicacao.get_bind()
    capturar = lambda _c, _cur, statement, *_a: consultas.append(statement)  # noqa: E731
    event.listen(motor, "before_cursor_execute", capturar)

    # Act
    try:
        tarefa = servico.request_sync()
    finally:
        event.remove(motor, "before_cursor_execute", capturar)
    with pytest.raises(SyncInProgressError):
        servico.request_sync()

    # Assert
    job = sessao_da_aplicacao.execute(text("SELECT type, payload, status FROM jobs")).one()
    assert tuple(job) == ("drive.sync", {}, "pending") and tarefa is not None
    assert any("FOR UPDATE" in c and "drive_connections" in c for c in consultas)


def test_deveria_aceitar_nova_sincronizacao_quando_a_anterior_terminou(
    sessao_da_aplicacao: Session,
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]],
    criar_dono: CriarDono,
) -> None:
    # Arrange
    servico, google = _conectar(montar, criar_dono())
    google.respostas += [_ok({"access_token": "a"}), _ok(PASTA)]
    servico.choose_folder("pasta-1")
    servico.request_sync()
    sessao_da_aplicacao.execute(text("UPDATE jobs SET status = 'succeeded'"))

    # Act
    segunda = servico.request_sync()

    # Assert
    assert segunda is not None
    assert sessao_da_aplicacao.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 2


def test_deveria_recusar_sincronizacao_sem_conexao_ou_sem_pasta(
    montar: Callable[..., tuple[DriveConnectionService, uuid.UUID, Google]], criar_dono: CriarDono
) -> None:
    # Arrange
    sem_conexao, _, _ = montar(criar_dono())
    com_conexao, _ = _conectar(montar, criar_dono())

    # Act e Assert
    with pytest.raises(NotConnectedError):
        sem_conexao.request_sync()
    with pytest.raises(NoFolderError):
        com_conexao.request_sync()
