from fastapi.testclient import TestClient


def test_ping(client: TestClient) -> None:
    response = client.get("/ping")

    assert response.status_code == 200
    assert response.content == b"pong"
    assert response.headers["content-type"].partition(";")[0] == "text/plain"
