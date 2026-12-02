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
    assert response.headers["Content-Range"] == "links */0"

    first = create_link(client)
    second = create_link(client, ANOTHER_LINK)
    assert isinstance(first["id"], int)
    assert first == {**LINK, "id": first["id"], "short_url": "http://testserver/r/exmpl"}
    assert second["original_url"] == ANOTHER_LINK["original_url"]

    response = client.get("/api/links")
    assert response.status_code == 200
    assert response.json() == [first, second]
    assert response.headers["Content-Range"] == "links 0-2/2"

    response = client.get(f"/api/links/{first['id']}")
    assert response.status_code == 200
    assert response.json() == first


def test_list_links_with_range(client: TestClient) -> None:
    links = [
        create_link(client, {**LINK, "short_name": f"seed-{index}"})
        for index in range(12)
    ]
    removed = links.pop(2)
    assert client.delete(f"/api/links/{removed['id']}").status_code == 204

    cases = (
        ("[0,10]", links[:10], "links 0-10/11"),
        ("[5, 10]", links[5:10], "links 5-10/11"),
        ("[10,20]", links[10:], "links 10-11/11"),
        ("[11,20]", [], "links */11"),
        ("[20,30]", [], "links */11"),
        ("[5,5]", [], "links */11"),
    )
    for bounds, expected_links, content_range in cases:
        response = client.get("/api/links", params={"range": bounds})
        assert response.status_code == 200
        assert response.json() == expected_links
        assert response.headers["Content-Range"] == content_range


def test_list_links_with_range_on_empty_collection(client: TestClient) -> None:
    response = client.get("/api/links", params={"range": "[0,10]"})
    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["Content-Range"] == "links */0"


def test_browser_cors_for_local_ui(client: TestClient) -> None:
    origin = "http://localhost:5173"
    headers = {"Origin": origin}
    preflight = client.options(
        "/api/links",
        headers={
            **headers,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["Access-Control-Allow-Origin"] == origin
    assert "POST" in preflight.headers["Access-Control-Allow-Methods"].split(", ")
    assert "content-type" in preflight.headers["Access-Control-Allow-Headers"].lower()

    created = client.post("/api/links", headers=headers, json=LINK)
    assert created.status_code == 201
    assert created.headers["Access-Control-Allow-Origin"] == origin

    response = client.get("/api/links", headers=headers)
    assert response.json() == [created.json()]
    assert response.headers["Access-Control-Allow-Origin"] == origin
    assert response.headers["Access-Control-Expose-Headers"] == "Content-Range"
    assert response.headers["Content-Range"] == "links 0-1/1"


@pytest.mark.parametrize(
    "bounds",
    ["", "0,10", "[0]", "[0,10,20]", "[-1,10]", "[10,5]", "[0,2.5]", "[false,10]"],
)
def test_invalid_link_range(client: TestClient, bounds: str) -> None:
    response = client.get("/api/links", params={"range": bounds})
    assert response.status_code == 422
    (error,) = response.json()["detail"]
    assert error["loc"][:2] == ["query", "range"]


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

    monkeypatch.setenv("BASE_URL", "https://public.example/")
    assert client.get("/api/links").json()[0]["short_url"] == "https://public.example/r/exmpl"


def test_startup_creates_table_and_preserves_data(configured_database: None) -> None:
    with TestClient(app) as client:
        payload = create_link(client)
        with Session(app.state.engine) as session:
            link = session.get(Link, payload["id"])
            assert link is not None
            assert link.created_at is not None

    with TestClient(app) as client:
        assert client.get("/api/links").json() == [payload]
