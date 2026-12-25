"""Validação e recodificação das imagens do modelo: formato pelo conteúdo, limites e metadados."""

import io
import os

import pytest
from PIL import Image, PngImagePlugin

from app.modules.templates.services.images import (
    MAX_IMAGE_BYTES,
    MAX_SIDE_PX,
    InvalidImageError,
    normalize_image,
)


def _png(largura: int = 40, altura: int = 20, modo: str = "RGB", **extra: object) -> bytes:
    saida = io.BytesIO()
    cor = (30, 90, 160, 128) if modo == "RGBA" else (30, 90, 160)
    Image.new(modo, (largura, altura), cor).save(saida, format="PNG", **extra)
    return saida.getvalue()


def _jpeg_com_exif(largura: int = 40, altura: int = 20, orientacao: int | None = None) -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "MarcaFicticiaDaCamera"
    gps = exif.get_ifd(0x8825)
    gps[1] = "S"
    gps[2] = (23.0, 33.0, 0.0)
    if orientacao is not None:
        exif[0x0112] = orientacao
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), (200, 20, 20)).save(saida, format="JPEG", exif=exif)
    return saida.getvalue()


# region Formatos aceitos
def test_deveria_aceitar_png_e_devolver_tipo_e_dimensoes() -> None:
    # Arrange
    dados = _png(40, 20)

    # Act
    imagem = normalize_image(dados)

    # Assert
    assert imagem.mime == "image/png"
    assert (imagem.width_px, imagem.height_px) == (40, 20)
    assert Image.open(io.BytesIO(imagem.data)).format == "PNG"


def test_deveria_aceitar_jpeg_e_devolver_tipo_e_dimensoes() -> None:
    # Arrange
    dados = _jpeg_com_exif(40, 20)

    # Act
    imagem = normalize_image(dados)

    # Assert
    assert imagem.mime == "image/jpeg"
    assert (imagem.width_px, imagem.height_px) == (40, 20)
    assert Image.open(io.BytesIO(imagem.data)).format == "JPEG"


def test_deveria_preservar_a_transparencia_do_png() -> None:
    # Arrange
    dados = _png(modo="RGBA")

    # Act
    imagem = normalize_image(dados)

    # Assert
    recodificada = Image.open(io.BytesIO(imagem.data)).convert("RGBA")
    assert recodificada.getpixel((0, 0))[3] == 128


def test_deveria_usar_so_o_primeiro_quadro_de_um_png_animado() -> None:
    # Arrange
    quadros = [Image.new("RGB", (20, 20), cor) for cor in ((255, 0, 0), (0, 255, 0))]
    saida = io.BytesIO()
    quadros[0].save(saida, format="PNG", save_all=True, append_images=quadros[1:])

    # Act
    imagem = normalize_image(saida.getvalue())

    # Assert
    assert getattr(Image.open(io.BytesIO(imagem.data)), "n_frames", 1) == 1


# endregion


# region Remoção de metadados
def test_deveria_remover_exif_e_localizacao_do_jpeg() -> None:
    # Arrange
    dados = _jpeg_com_exif()
    assert b"MarcaFicticiaDaCamera" in dados

    # Act
    imagem = normalize_image(dados)

    # Assert
    assert b"MarcaFicticiaDaCamera" not in imagem.data
    assert len(Image.open(io.BytesIO(imagem.data)).getexif()) == 0


def test_deveria_remover_textos_embutidos_do_png() -> None:
    # Arrange
    texto = PngImagePlugin.PngInfo()
    texto.add_text("Autor", "NomeFicticioDoAutor")
    dados = _png(pnginfo=texto)
    assert b"NomeFicticioDoAutor" in dados

    # Act
    imagem = normalize_image(dados)

    # Assert
    assert b"NomeFicticioDoAutor" not in imagem.data


def test_deveria_aplicar_a_orientacao_do_exif_antes_de_remove_la() -> None:
    # Arrange
    dados = _jpeg_com_exif(largura=40, altura=20, orientacao=6)  # girar 90 graus

    # Act
    imagem = normalize_image(dados)

    # Assert
    assert (imagem.width_px, imagem.height_px) == (20, 40)


# endregion


# region Recusas
def test_deveria_recusar_arquivo_de_texto_chamado_logo_png() -> None:
    # Arrange
    dados = b"isto nao e uma imagem, apesar do nome logo.png"

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(dados)

    # Assert
    assert erro.value.reason == "not_image"


@pytest.mark.parametrize("formato", ["GIF", "BMP", "WEBP"])
def test_deveria_recusar_imagem_de_formato_nao_aceito(formato: str) -> None:
    # Arrange
    saida = io.BytesIO()
    Image.new("RGB", (20, 20), (10, 10, 10)).save(saida, format=formato)

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(saida.getvalue())

    # Assert
    assert erro.value.reason == "not_image"


def test_deveria_recusar_png_truncado() -> None:
    # Arrange
    dados = _png(200, 200)[:-40]

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(dados)

    # Assert
    assert erro.value.reason == "not_image"


def test_deveria_recusar_arquivo_acima_do_limite_de_bytes() -> None:
    # Arrange
    dados = os.urandom(MAX_IMAGE_BYTES + 1)

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(dados)

    # Assert
    assert erro.value.reason == "too_large"


@pytest.mark.parametrize("dimensoes", [(MAX_SIDE_PX + 1, 10), (10, MAX_SIDE_PX + 1)])
def test_deveria_recusar_imagem_com_lado_acima_do_limite_sem_decodificar(
    dimensoes: tuple[int, int],
) -> None:
    # Arrange
    dados = _png(*dimensoes)

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(dados)

    # Assert
    assert erro.value.reason == "too_many_pixels"


def test_deveria_nao_incluir_o_conteudo_na_mensagem_do_erro() -> None:
    # Arrange
    dados = b"conteudo-reconhecivel-que-nao-pode-vazar"

    # Act
    with pytest.raises(InvalidImageError) as erro:
        normalize_image(dados)

    # Assert
    assert "reconhecivel" not in str(erro.value)


# endregion
