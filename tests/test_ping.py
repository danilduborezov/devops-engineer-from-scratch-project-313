from fastapi.testclient import TestClient

from main import app


def test_ping() -> None:
    with TestClient(app) as client:
        response = client.get("/ping")

    assert response.status_code == 200
    assert response.content == b"pong"
    assert response.headers["content-type"].partition(";")[0] == "text/plain"
