from pathlib import Path

REPORTS = Path(__file__).resolve().parents[3] / "app" / "modules" / "reports"
INTERNOS = ("google_drive_client", "drive_file_repository", "drive_connection_repository")


def test_deveria_usar_do_modulo_integrations_so_services_publicos() -> None:
    # Arrange
    fontes = {arquivo: arquivo.read_text(encoding="utf-8") for arquivo in REPORTS.rglob("*.py")}

    # Act
    infratores = [
        arquivo.name
        for arquivo, fonte in fontes.items()
        if any(f"integrations.services.{interno}" in fonte for interno in INTERNOS)
        or "integrations.repositories" in fonte
    ]

    # Assert
    assert infratores == []
