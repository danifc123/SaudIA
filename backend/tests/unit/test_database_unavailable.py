from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import create_app


def test_deveria_responder_503_sem_expor_credenciais_quando_banco_estiver_indisponivel() -> None:
    # Arrange
    app = create_app()
    segredo_ficticio = "senha_ficticia@host-interno"

    @app.get("/rota-de-teste")
    def rota_que_usa_banco() -> None:
        raise OperationalError("SELECT 1", {}, Exception(segredo_ficticio))

    client = TestClient(app)

    # Act
    resposta = client.get("/rota-de-teste")

    # Assert
    assert resposta.status_code == 503
    assert segredo_ficticio not in resposta.text
    assert "postgresql" not in resposta.text
