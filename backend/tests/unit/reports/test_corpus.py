import uuid
from collections.abc import Callable

import pytest

from app.modules.integrations.services.drive_file_service import (
    DriveFileNotFoundError,
    PatientFile,
)
from app.modules.integrations.services.google_drive_client import (
    DriveError,
    DriveFileTooLargeError,
    DriveFolderNotFoundError,
    DriveRateLimitError,
)
from app.modules.reports.services.corpus import (
    MAX_TOTAL_CHARS,
    NoUsableFilesError,
    collect_corpus,
)
from tests.support.pdfs import gerar_pdf_com_texto, gerar_pdf_escaneado

BASE = "Relato fictício da sessão com atividade lúdica e observações do comportamento. "


def _arquivo(nome: str) -> PatientFile:
    return PatientFile(uuid.uuid4(), nome, 1000)


def _leitor(conteudos: dict[uuid.UUID, bytes | Exception]) -> Callable[[uuid.UUID], bytes]:
    def ler(arquivo_id: uuid.UUID) -> bytes:
        conteudo = conteudos[arquivo_id]
        if isinstance(conteudo, Exception):
            raise conteudo
        return conteudo

    return ler


def _texto(tamanho: int) -> bytes:
    return gerar_pdf_com_texto([(BASE * (tamanho // len(BASE) + 1))[:tamanho]])


def test_deveria_manter_a_ordem_confirmada_e_marcar_cada_arquivo_como_usado() -> None:
    # Arrange
    a, b = _arquivo("a.pdf"), _arquivo("b.pdf")
    leitor = _leitor({a.id: _texto(200), b.id: _texto(400)})

    # Act
    corpus = collect_corpus([b, a], leitor)

    # Assert
    assert [o.file_id for o in corpus.outcomes] == [b.id, a.id]
    assert all(o.used and o.reason is None for o in corpus.outcomes)
    assert len(corpus.texts[0]) > len(corpus.texts[1])  # o texto de `b`, maior, veio primeiro


def test_deveria_deixar_de_fora_o_arquivo_que_nao_cabe_e_aceitar_um_menor_depois() -> None:
    # Arrange
    a, b, c = _arquivo("a.pdf"), _arquivo("b.pdf"), _arquivo("c.pdf")
    leitor = _leitor({a.id: _texto(600), b.id: _texto(700), c.id: _texto(300)})

    # Act
    corpus = collect_corpus([a, b, c], leitor, max_chars=1000)

    # Assert
    assert [(o.used, o.reason) for o in corpus.outcomes] == [
        (True, None),
        (False, "text_limit"),
        (True, None),
    ]
    assert len(corpus.texts) == 2


def test_deveria_aceitar_arquivo_que_completa_exatamente_o_limite() -> None:
    # Arrange
    a = _arquivo("a.pdf")
    leitor = _leitor({a.id: _texto(300)})
    tamanho = len(collect_corpus([a], leitor).texts[0])

    # Act
    corpus = collect_corpus([a], leitor, max_chars=tamanho)

    # Assert
    assert corpus.outcomes[0].used is True


def test_deveria_registrar_o_motivo_de_cada_arquivo_excluido() -> None:
    # Arrange
    ok, escaneado, grande, sumido, quebrado = (
        _arquivo(n) for n in ("ok", "escaneado", "grande", "sumido", "quebrado")
    )
    leitor = _leitor(
        {
            ok.id: _texto(200),
            escaneado.id: gerar_pdf_escaneado(),
            grande.id: DriveFileTooLargeError(),
            sumido.id: DriveFileNotFoundError(),
            quebrado.id: b"%PDF-1.4 corrompido",
        }
    )

    # Act
    corpus = collect_corpus([ok, escaneado, grande, sumido, quebrado], leitor)

    # Assert
    assert [(o.used, o.reason) for o in corpus.outcomes] == [
        (True, None),
        (False, "no_text"),
        (False, "too_large"),
        (False, "not_found"),
        (False, "unreadable"),
    ]


def test_deveria_tratar_arquivo_que_nao_existe_mais_no_drive_como_nao_encontrado() -> None:
    # Arrange
    a, b = _arquivo("a.pdf"), _arquivo("b.pdf")
    leitor = _leitor({a.id: DriveFolderNotFoundError(), b.id: _texto(200)})

    # Act
    corpus = collect_corpus([a, b], leitor)

    # Assert
    assert [(o.used, o.reason) for o in corpus.outcomes] == [(False, "not_found"), (True, None)]


def test_deveria_excluir_so_o_arquivo_com_erro_permanente_do_drive_e_seguir_com_os_demais() -> None:
    # Arrange
    a, b = _arquivo("a.pdf"), _arquivo("b.pdf")
    leitor = _leitor({a.id: DriveError(), b.id: _texto(200)})

    # Act
    corpus = collect_corpus([a, b], leitor)

    # Assert
    assert [(o.used, o.reason) for o in corpus.outcomes] == [(False, "unavailable"), (True, None)]


def test_deveria_deixar_passar_erro_repetivel_do_drive() -> None:
    # Arrange
    a = _arquivo("a.pdf")
    leitor = _leitor({a.id: DriveRateLimitError()})

    # Act e Assert
    with pytest.raises(DriveRateLimitError):
        collect_corpus([a], leitor)


def test_deveria_levantar_quando_nenhum_arquivo_for_aproveitavel_levando_os_motivos() -> None:
    # Arrange
    a, b = _arquivo("a.pdf"), _arquivo("b.pdf")
    leitor = _leitor({a.id: gerar_pdf_escaneado(), b.id: DriveFileTooLargeError()})

    # Act
    with pytest.raises(NoUsableFilesError) as erro:
        collect_corpus([a, b], leitor)

    # Assert
    assert [o.reason for o in erro.value.outcomes] == ["no_text", "too_large"]


def test_deveria_deixar_passar_erro_do_google_que_nao_e_do_arquivo() -> None:
    # Arrange
    a = _arquivo("a.pdf")
    leitor = _leitor({a.id: RuntimeError("falha de rede simulada")})

    # Act e Assert
    with pytest.raises(RuntimeError):
        collect_corpus([a], leitor)


def test_deveria_limitar_o_texto_total_a_120_mil_caracteres_e_nao_guardar_bytes() -> None:
    # Arrange
    a = _arquivo("a.pdf")

    # Act
    corpus = collect_corpus([a], _leitor({a.id: _texto(200)}))

    # Assert
    assert MAX_TOTAL_CHARS == 120_000
    assert all(isinstance(texto, str) for texto in corpus.texts)
    assert not any(isinstance(valor, bytes) for o in corpus.outcomes for valor in vars(o).values())
