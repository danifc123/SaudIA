"""Fontes livres do exportador: arquivos presentes e íntegros, mapeamento de nomes e variantes."""

import hashlib
import re

import pytest

from app.modules.reports.services.export_fonts import (
    DEFAULT_FAMILY,
    FONTS_DIR,
    font_file,
    pdf_font_name,
    resolve_family,
)

FAMILIAS = ("Carlito", "LiberationMono", "LiberationSans", "LiberationSerif")
VARIANTES = ("Regular", "Bold", "Italic", "BoldItalic")


def test_deveria_ter_os_dezesseis_arquivos_de_fonte_onde_o_modulo_procura() -> None:
    # Arrange
    esperados = {f"{familia}-{variante}.ttf" for familia in FAMILIAS for variante in VARIANTES}

    # Act
    presentes = {arquivo.name for arquivo in FONTS_DIR.glob("*.ttf")}

    # Assert
    assert presentes == esperados


def test_deveria_conferir_o_sha256_de_cada_fonte_com_o_fonts_md() -> None:
    # Arrange
    registro = (FONTS_DIR / "FONTS.md").read_text(encoding="utf-8")
    declarados = dict(re.findall(r"- `([\w-]+\.ttf)` `([0-9a-f]{64})`", registro))

    # Act
    reais = {
        arquivo.name: hashlib.sha256(arquivo.read_bytes()).hexdigest()
        for arquivo in FONTS_DIR.glob("*.ttf")
    }

    # Assert
    assert len(declarados) == 16
    assert reais == declarados


def test_deveria_incluir_os_textos_de_licenca_ao_lado_das_fontes() -> None:
    # Arrange
    licencas = ("LICENSE-Carlito.txt", "LICENSE-Liberation.txt")

    # Act
    presentes = [(FONTS_DIR / nome).is_file() for nome in licencas]

    # Assert
    assert all(presentes)


@pytest.mark.parametrize(
    ("nome", "familia"),
    [
        ("Calibri", "Carlito"),
        ("Carlito", "Carlito"),
        ("Arial", "LiberationSans"),
        ("Helvetica", "LiberationSans"),
        ("Liberation Sans", "LiberationSans"),
        ("Times New Roman", "LiberationSerif"),
        ("Georgia", "LiberationSerif"),
        ("Courier New", "LiberationMono"),
        ("Courier", "LiberationMono"),
    ],
)
def test_deveria_mapear_o_nome_da_fonte_do_modelo_para_a_familia_livre(
    nome: str, familia: str
) -> None:
    # Arrange / Act
    resultado = resolve_family(nome)

    # Assert
    assert resultado == familia


@pytest.mark.parametrize("nome", ["  ARIAL ", "arial", "Times   New  Roman", "TIMES NEW ROMAN"])
def test_deveria_ignorar_maiusculas_e_espacos_extras_no_nome_da_fonte(nome: str) -> None:
    # Arrange / Act
    resultado = resolve_family(nome)

    # Assert
    assert resultado in ("LiberationSans", "LiberationSerif")


@pytest.mark.parametrize("nome", ["FonteInexistente", "", "   ", None])
def test_deveria_usar_a_fonte_padrao_quando_o_nome_e_desconhecido_ou_ausente(
    nome: str | None,
) -> None:
    # Arrange / Act
    resultado = resolve_family(nome)

    # Assert
    assert resultado == DEFAULT_FAMILY == "Carlito"


@pytest.mark.parametrize(
    ("negrito", "italico", "variante"),
    [
        (False, False, "Regular"),
        (True, False, "Bold"),
        (False, True, "Italic"),
        (True, True, "BoldItalic"),
    ],
)
def test_deveria_escolher_a_variante_pelo_negrito_e_pelo_italico(
    negrito: bool, italico: bool, variante: str
) -> None:
    # Arrange / Act
    arquivo = font_file("LiberationSans", bold=negrito, italic=italico)

    # Assert
    assert arquivo.name == f"LiberationSans-{variante}.ttf"
    assert arquivo.is_file()


def test_deveria_registrar_a_fonte_no_reportlab_uma_unica_vez_e_devolver_o_nome() -> None:
    # Arrange / Act
    primeiro = pdf_font_name("Calibri", bold=True, italic=False)
    segundo = pdf_font_name("calibri", bold=True, italic=False)

    # Assert
    assert primeiro == segundo == "Carlito-Bold"
