import json
from collections.abc import Iterator
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.modules.integrations.services.google_drive_client import (
    DRIVE_SCOPE,
    DriveAuthRevokedError,
    DriveError,
    DriveFileTooLargeError,
    DriveFolderNotFoundError,
    DriveFolderTooLargeError,
    DriveRateLimitError,
    DriveUnavailableError,
    GoogleDriveClient,
    GoogleOAuthConfig,
)

CONFIG = GoogleOAuthConfig("id-ficticio", "segredo-ficticio", "http://localhost/callback")
TOKEN_RECONHECIVEL = "token-ficticio-reconhecivel"


class Google:
    """Google simulado: guarda os pedidos e responde com a próxima resposta da fila."""

    def __init__(self, *respostas: httpx.Response) -> None:
        self.respostas = list(respostas)
        self.pedidos: list[httpx.Request] = []

    def __call__(self, requisicao: httpx.Request) -> httpx.Response:
        self.pedidos.append(requisicao)
        return self.respostas.pop(0)

    def cliente(self) -> GoogleDriveClient:
        return GoogleDriveClient(
            CONFIG, http_client=httpx.Client(transport=httpx.MockTransport(self))
        )


def _json(corpo: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=corpo)


def test_deveria_montar_a_url_de_autorizacao_somente_leitura_com_acesso_offline() -> None:
    # Arrange
    cliente = Google().cliente()

    # Act
    url = cliente.authorization_url("estado-ficticio")

    # Assert
    consulta = parse_qs(urlparse(url).query)
    assert urlparse(url).netloc == "accounts.google.com"
    assert consulta["scope"] == [DRIVE_SCOPE] and DRIVE_SCOPE.endswith("drive.readonly")
    assert consulta["access_type"] == ["offline"] and consulta["prompt"] == ["consent"]
    assert consulta["state"] == ["estado-ficticio"] and consulta["client_id"] == ["id-ficticio"]


def test_deveria_trocar_o_codigo_pelo_token_de_atualizacao() -> None:
    # Arrange
    google = Google(_json({"access_token": "acesso", "refresh_token": TOKEN_RECONHECIVEL}))

    # Act
    token = google.cliente().exchange_code("codigo-ficticio")

    # Assert
    corpo = parse_qs(google.pedidos[0].content.decode())
    assert token.refresh_token == TOKEN_RECONHECIVEL and token.access_token == "acesso"
    assert corpo["grant_type"] == ["authorization_code"] and corpo["code"] == ["codigo-ficticio"]


def test_deveria_recusar_a_troca_sem_token_de_atualizacao_sem_vazar_o_corpo() -> None:
    # Arrange
    google = Google(_json({"access_token": TOKEN_RECONHECIVEL}))

    # Act e Assert
    with pytest.raises(DriveAuthRevokedError) as erro:
        google.cliente().exchange_code("codigo")
    assert TOKEN_RECONHECIVEL not in str(erro.value)


def test_deveria_renovar_o_token_de_acesso_e_mapear_invalid_grant_para_autorizacao_revogada() -> (
    None
):
    # Arrange
    google = Google(
        _json({"access_token": "novo-acesso"}),
        _json({"error": "invalid_grant", "error_description": TOKEN_RECONHECIVEL}, 400),
    )
    cliente = google.cliente()

    # Act
    acesso = cliente.refresh_access_token("atualizacao")
    with pytest.raises(DriveAuthRevokedError) as erro:
        cliente.refresh_access_token("atualizacao")

    # Assert
    assert acesso == "novo-acesso"
    assert (erro.value.code, erro.value.retryable) == ("drive_authorization_revoked", False)
    assert TOKEN_RECONHECIVEL not in str(erro.value)


def test_deveria_revogar_o_token_no_endpoint_do_google() -> None:
    # Arrange
    google = Google(httpx.Response(200))

    # Act
    google.cliente().revoke("atualizacao")

    # Assert
    assert str(google.pedidos[0].url).startswith("https://oauth2.googleapis.com/revoke")
    assert parse_qs(google.pedidos[0].content.decode())["token"] == ["atualizacao"]


def test_deveria_ler_a_pasta_e_recusar_arquivo_que_nao_e_pasta() -> None:
    # Arrange
    google = Google(
        _json({"id": "p1", "name": "Pacientes", "mimeType": "application/vnd.google-apps.folder"}),
        _json({"id": "f1", "name": "x.pdf", "mimeType": "application/pdf"}),
    )
    cliente = google.cliente()

    # Act
    pasta = cliente.get_folder("acesso", "p1")
    with pytest.raises(DriveFolderNotFoundError):
        cliente.get_folder("acesso", "f1")

    # Assert
    assert (pasta.id, pasta.name) == ("p1", "Pacientes")
    assert google.pedidos[0].headers["authorization"] == "Bearer acesso"


def test_deveria_listar_pastas_do_pai_pedindo_so_id_e_nome() -> None:
    # Arrange
    google = Google(_json({"files": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]}))

    # Act
    pastas = google.cliente().list_folders("acesso", parent=None)

    # Assert
    consulta = parse_qs(urlparse(str(google.pedidos[0].url)).query)
    assert [(p.id, p.name) for p in pastas] == [("a", "A"), ("b", "B")]
    assert "'root' in parents" in consulta["q"][0]
    assert "application/vnd.google-apps.folder" in consulta["q"][0]
    assert consulta["fields"] == ["files(id,name)"] or "nextPageToken" in consulta["fields"][0]


def test_deveria_listar_so_pdfs_da_pasta_em_varias_paginas_sem_baixar_conteudo() -> None:
    # Arrange
    google = Google(
        _json(
            {
                "nextPageToken": "pagina-2",
                "files": [
                    {
                        "id": "1",
                        "name": "A.pdf",
                        "size": "10",
                        "modifiedTime": "2026-01-02T03:04:05.000Z",
                    }
                ],
            }
        ),
        _json({"files": [{"id": "2", "name": "B.pdf"}]}),
    )

    # Act
    arquivos = google.cliente().list_pdfs("acesso", "pasta-1", max_files=100)

    # Assert
    primeira = parse_qs(urlparse(str(google.pedidos[0].url)).query)
    segunda = parse_qs(urlparse(str(google.pedidos[1].url)).query)
    assert [a.id for a in arquivos] == ["1", "2"]
    assert arquivos[0].size_bytes == 10 and arquivos[0].modified_at is not None
    assert arquivos[1].size_bytes is None and arquivos[1].modified_at is None
    assert "'pasta-1' in parents" in primeira["q"][0] and "application/pdf" in primeira["q"][0]
    assert "trashed = false" in primeira["q"][0]
    assert segunda["pageToken"] == ["pagina-2"]
    assert all("alt" not in dict(p.url.params) for p in google.pedidos)  # nunca baixa conteúdo


def test_deveria_recusar_pasta_com_mais_arquivos_que_o_limite() -> None:
    # Arrange
    google = Google(_json({"files": [{"id": str(i), "name": f"{i}.pdf"} for i in range(3)]}))

    # Act e Assert
    with pytest.raises(DriveFolderTooLargeError) as erro:
        google.cliente().list_pdfs("acesso", "pasta", max_files=2)
    assert (erro.value.code, erro.value.retryable) == ("drive_folder_too_large", False)


@pytest.mark.parametrize(
    ("resposta", "tipo", "codigo", "repetivel"),
    [
        (
            _json({"error": {"code": 401}}, 401),
            DriveAuthRevokedError,
            "drive_authorization_revoked",
            False,
        ),
        (
            _json({"error": {"code": 404}}, 404),
            DriveFolderNotFoundError,
            "drive_folder_not_found",
            False,
        ),
        (
            _json({"error": {"errors": [{"reason": "insufficientFilePermissions"}]}}, 403),
            DriveFolderNotFoundError,
            "drive_folder_not_found",
            False,
        ),
        (
            _json({"error": {"errors": [{"reason": "userRateLimitExceeded"}]}}, 403),
            DriveRateLimitError,
            "drive_rate_limit",
            True,
        ),
        (_json({"error": {"code": 429}}, 429), DriveRateLimitError, "drive_rate_limit", True),
        (
            httpx.Response(503, text=TOKEN_RECONHECIVEL),
            DriveUnavailableError,
            "drive_unavailable",
            True,
        ),
    ],
)
def test_deveria_mapear_os_erros_do_google_para_codigos_padronizados_sem_vazar_o_corpo(
    resposta: httpx.Response,
    tipo: type[DriveError],
    codigo: str,
    repetivel: bool,
) -> None:
    # Arrange
    google = Google(resposta)

    # Act
    with pytest.raises(tipo) as erro:
        google.cliente().list_pdfs("acesso", "pasta", max_files=10)

    # Assert
    assert (erro.value.code, erro.value.retryable) == (codigo, repetivel)
    assert TOKEN_RECONHECIVEL not in str(erro.value)


def test_deveria_tratar_falha_de_rede_como_indisponibilidade_repetivel() -> None:
    # Arrange
    def quebra(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("sem resposta")

    cliente = GoogleDriveClient(
        CONFIG, http_client=httpx.Client(transport=httpx.MockTransport(quebra))
    )

    # Act e Assert
    with pytest.raises(DriveUnavailableError) as erro:
        cliente.list_pdfs("acesso", "pasta", max_files=10)
    assert erro.value.retryable is True


def test_deveria_serializar_a_cadeia_de_erros_sem_conteudo_do_corpo() -> None:
    # Arrange
    google = Google(
        httpx.Response(500, content=json.dumps({"segredo": TOKEN_RECONHECIVEL}).encode())
    )

    # Act
    with pytest.raises(DriveUnavailableError) as erro:
        google.cliente().get_folder("acesso", "p")

    # Assert
    assert TOKEN_RECONHECIVEL not in repr(erro.value) and TOKEN_RECONHECIVEL not in str(erro.value)


def test_deveria_baixar_o_arquivo_com_alt_media_e_token_no_cabecalho() -> None:
    # Arrange
    google = Google(httpx.Response(200, content=b"%PDF-conteudo-ficticio"))

    # Act
    conteudo = google.cliente().download("acesso-ficticio", "arquivo-1", max_bytes=1000)

    # Assert
    pedido = google.pedidos[0]
    assert conteudo == b"%PDF-conteudo-ficticio"
    assert pedido.url.path.endswith("/files/arquivo-1")
    assert parse_qs(pedido.url.query.decode())["alt"] == ["media"]
    assert pedido.headers["authorization"] == "Bearer acesso-ficticio"


def test_deveria_recusar_download_acima_do_limite_pelo_tamanho_anunciado() -> None:
    # Arrange
    google = Google(httpx.Response(200, content=b"x" * 50, headers={"content-length": "50"}))

    # Act
    with pytest.raises(DriveFileTooLargeError) as erro:
        google.cliente().download("acesso", "arquivo-1", max_bytes=10)

    # Assert
    assert (erro.value.code, erro.value.retryable) == ("drive_file_too_large", False)


def test_deveria_interromper_o_fluxo_quando_o_corpo_passa_do_limite_sem_tamanho_anunciado() -> None:
    # Arrange
    def corpo() -> Iterator[bytes]:
        yield b"x" * 6
        yield b"x" * 6
        raise AssertionError("o fluxo devia ter sido interrompido")

    google = Google(httpx.Response(200, content=corpo()))

    # Act e Assert
    with pytest.raises(DriveFileTooLargeError):
        google.cliente().download("acesso", "arquivo-1", max_bytes=10)


@pytest.mark.parametrize(
    ("status", "tipo", "codigo", "repetivel"),
    [
        (401, DriveAuthRevokedError, "drive_authorization_revoked", False),
        (403, DriveFolderNotFoundError, "drive_folder_not_found", False),
        (404, DriveFolderNotFoundError, "drive_folder_not_found", False),
        (429, DriveRateLimitError, "drive_rate_limit", True),
        (503, DriveUnavailableError, "drive_unavailable", True),
    ],
)
def test_deveria_mapear_erros_do_download_sem_vazar_token_nem_corpo(
    status: int, tipo: type[DriveError], codigo: str, repetivel: bool
) -> None:
    # Arrange
    google = Google(httpx.Response(status, text=TOKEN_RECONHECIVEL))

    # Act
    with pytest.raises(tipo) as erro:
        google.cliente().download(TOKEN_RECONHECIVEL, "arquivo-1", max_bytes=1000)

    # Assert
    assert (erro.value.code, erro.value.retryable) == (codigo, repetivel)
    assert TOKEN_RECONHECIVEL not in str(erro.value) and TOKEN_RECONHECIVEL not in repr(erro.value)
