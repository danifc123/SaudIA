from typing import Annotated

from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.database import get_session_factory
from app.dependencies import get_session
from app.main import create_app


def test_deveria_abrir_e_fechar_sessao_por_requisicao(engine: Engine) -> None:
    # Arrange
    app = create_app()
    app.dependency_overrides[get_session_factory] = lambda: sessionmaker(bind=engine)

    @app.get("/rota-de-teste")
    def consulta(session: Annotated[Session, Depends(get_session)]) -> dict[str, int]:
        return {"resultado": session.execute(text("SELECT 1")).scalar_one()}

    client = TestClient(app)
    pool = engine.pool
    assert isinstance(pool, QueuePool)

    # Act
    resposta = client.get("/rota-de-teste")

    # Assert
    assert resposta.status_code == 200
    assert resposta.json() == {"resultado": 1}
    assert pool.checkedout() == 0
