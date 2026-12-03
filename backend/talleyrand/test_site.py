from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from talleyrand.site import create_site

INDEX = "<!doctype html><title>Talleyrand</title>"
SCRIPT = "console.log('app');" * 200  # big enough to be worth compressing


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(INDEX)
    (tmp_path / "robots.txt").write_text("User-agent: *")
    (tmp_path / "assets" / "index-abc123.js").write_text(SCRIPT)

    # Like the real API: mounted nowhere, told its prefix by root_path.
    api = FastAPI(root_path="/backend")

    @api.get("/health")
    async def health():
        return {"status": "healthy"}

    return TestClient(create_site(api, tmp_path))


def test_api_paths_reach_the_api(client: TestClient):
    assert client.get("/backend/health").json() == {"status": "healthy"}
    # An unknown API path is the API's 404, never the app's HTML.
    missing = client.get("/backend/nope")
    assert missing.status_code == 404
    assert missing.headers["content-type"].startswith("application/json")


def test_root_and_app_routes_get_the_entry_page(client: TestClient):
    for path in ("/", "/login", "/research/3f1c", "/shared/demo-free-will", "/index.html"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.text == INDEX, path
        # Never cached, or a deploy would leave browsers on the old build.
        assert response.headers["cache-control"] == "no-cache", path


def test_a_path_that_only_resembles_the_api_prefix_is_the_app(client: TestClient):
    assert client.get("/backends").text == INDEX


def test_hashed_assets_are_served_and_cached_forever(client: TestClient):
    response = client.get("/assets/index-abc123.js")
    assert response.status_code == 200
    assert response.text == SCRIPT
    assert "immutable" in response.headers["cache-control"]
    assert response.headers["content-encoding"] == "gzip"


def test_a_missing_asset_is_a_404_not_the_entry_page(client: TestClient):
    assert client.get("/assets/index-old999.js").status_code == 404


def test_other_files_are_served_as_they_are(client: TestClient):
    response = client.get("/robots.txt")
    assert response.text == "User-agent: *"
    assert "cache-control" not in response.headers


def test_files_outside_the_build_cannot_be_read(client: TestClient, tmp_path: Path):
    (tmp_path.parent / "secret.txt").write_text("secret")
    assert "secret" not in client.get("/%2e%2e/secret.txt").text
    assert "secret" not in client.get("/assets/..%2f..%2fsecret.txt").text


def test_the_frontend_takes_no_writes(client: TestClient):
    assert client.post("/login", json={}).status_code == 405


def test_a_directory_without_a_build_is_refused(tmp_path: Path):
    with pytest.raises(RuntimeError, match="does not hold a frontend build"):
        create_site(FastAPI(), tmp_path)
