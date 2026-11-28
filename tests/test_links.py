import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from links import Link
from main import app

LINK = {"original_url": "https://example.com/long-url", "short_name": "exmpl"}
ANOTHER_LINK = {"original_url": "https://example.org", "short_name": "another"}


def create_link(client: TestClient, data: dict[str, str] = LINK) -> dict:
    response = client.post("/api/links", json=data)
    assert response.status_code == 201
    return response.json()


def test_create_list_and_read_links(client: TestClient) -> None:
    response = client.get("/api/links")
    assert response.status_code == 200
    assert response.json() == []

    first = create_link(client)
    second = create_link(client, ANOTHER_LINK)
    assert isinstance(first["id"], int)
    assert first == {**LINK, "id": first["id"], "short_url": "http://testserver/r/exmpl"}
    assert second["original_url"] == ANOTHER_LINK["original_url"]

    response = client.get("/api/links")
    assert response.status_code == 200
    assert response.json() == [first, second]

    response = client.get(f"/api/links/{first['id']}")
    assert response.status_code == 200
    assert response.json() == first


def test_update_changes_link_and_redirect(client: TestClient) -> None:
    link = create_link(client)
    response = client.get("/r/exmpl", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == LINK["original_url"]

    response = client.put(f"/api/links/{link['id']}", json=ANOTHER_LINK)
    assert response.status_code == 200
    assert response.json() == {
        **ANOTHER_LINK,
        "id": link["id"],
        "short_url": "http://testserver/r/another",
    }
    assert client.get("/r/exmpl", follow_redirects=False).status_code == 404
    response = client.get("/r/another", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == ANOTHER_LINK["original_url"]


def test_delete_link(client: TestClient) -> None:
    link = create_link(client)
    response = client.delete(f"/api/links/{link['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/links/{link['id']}").status_code == 404
    assert client.get("/r/exmpl", follow_redirects=False).status_code == 404
    assert client.get("/api/links").json() == []


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_missing_link_id(client: TestClient, method: str) -> None:
    kwargs = {"json": LINK} if method == "PUT" else {}
    response = client.request(method, "/api/links/1000", **kwargs)
    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)


def test_missing_short_name(client: TestClient) -> None:
    response = client.get("/r/unknown", follow_redirects=False)
    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {**LINK, "original_url": "not a URL"},
        {**LINK, "original_url": "ftp://example.com"},
        {**LINK, "short_name": ""},
        {**LINK, "short_name": "a/b"},
    ],
)
def test_invalid_payload(client: TestClient, payload: dict) -> None:
    link = create_link(client)
    responses = (
        client.post("/api/links", json=payload),
        client.put(f"/api/links/{link['id']}", json=payload),
    )
    for response in responses:
        assert response.status_code == 422
        assert isinstance(response.json()["detail"], list)


def test_conflicting_short_name(client: TestClient) -> None:
    create_link(client)
    second = create_link(client, ANOTHER_LINK)
    response = client.post("/api/links", json=LINK)
    assert response.status_code == 409
    assert isinstance(response.json()["detail"], str)

    path = f"/api/links/{second['id']}"
    response = client.put(path, json=LINK)
    assert response.status_code == 409
    assert isinstance(response.json()["detail"], str)
    assert client.get(path).json() == second
    assert client.put(path, json=ANOTHER_LINK).status_code == 200


def test_short_url_uses_public_base_url(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.onrender.com")
    assert create_link(client)["short_url"] == "https://example.onrender.com/r/exmpl"

    monkeypatch.setenv("APP_BASE_URL", "https://short.example/")
    assert client.get("/api/links").json()[0]["short_url"] == "https://short.example/r/exmpl"


def test_startup_creates_table_and_preserves_data(configured_database: None) -> None:
    with TestClient(app) as client:
        payload = create_link(client)
        with Session(app.state.engine) as session:
            link = session.get(Link, payload["id"])
            assert link is not None
            assert link.created_at is not None

    with TestClient(app) as client:
        assert client.get("/api/links").json() == [payload]
