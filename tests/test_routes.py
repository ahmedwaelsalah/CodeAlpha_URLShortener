import app.routes as routes
from app.extensions import db
from app.models import ShortURL


def create_short_url(client, url="https://example.com/articles/one"):
    return client.post("/api/shorten", json={"url": url})


def test_health_check(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_index_page_renders_frontend(client):
    response = client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "CodeAlpha URL Shortener" in page
    assert 'id="url-input"' in page
    assert "Shorten" in page
    assert 'fetch("/api/shorten"' in page


def test_shorten_url_generates_code(client):
    response = create_short_url(client)
    body = response.get_json()

    assert response.status_code == 201
    assert body["original_url"] == "https://example.com/articles/one"
    assert len(body["short_code"]) == 6
    assert body["short_url"].endswith(f"/{body['short_code']}")


def test_shorten_url_rejects_invalid_url(client):
    response = create_short_url(client, url="not-a-url")

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_missing_url(client):
    response = client.post("/api/shorten", json={})

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_non_string_url(client):
    response = create_short_url(client, url=123)

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_unsupported_scheme(client):
    response = create_short_url(client, url="ftp://example.com/file")

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_empty_host(client):
    response = create_short_url(client, url="https:///missing-host")

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_overlong_url(client):
    response = create_short_url(client, url="https://example.com/" + ("a" * 2030))

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_retries_after_code_collision(app, client, monkeypatch):
    with app.app_context():
        db.session.add(
            ShortURL(original_url="https://example.com/existing", short_code="abc123")
        )
        db.session.commit()

    codes = iter(["abc123", "def456"])
    monkeypatch.setattr(routes, "generate_short_code", lambda: next(codes))

    response = create_short_url(client, url="https://example.com/retry")
    body = response.get_json()

    assert response.status_code == 201
    assert body["short_code"] == "def456"
    assert body["original_url"] == "https://example.com/retry"


def test_shorten_url_returns_error_after_collision_retries(app, client, monkeypatch):
    with app.app_context():
        db.session.add(
            ShortURL(original_url="https://example.com/existing", short_code="abc123")
        )
        db.session.commit()

    calls = []

    def duplicate_code():
        calls.append("abc123")
        return "abc123"

    monkeypatch.setattr(routes, "generate_short_code", duplicate_code)

    response = create_short_url(client, url="https://example.com/retry-fails")
    body = response.get_json()

    assert response.status_code == 500
    assert body == {"error": routes.SHORT_CODE_GENERATION_ERROR}
    assert len(calls) == routes.SHORT_CODE_RETRY_LIMIT


def test_redirect_increments_clicks_and_redirects(client):
    created = create_short_url(client).get_json()

    redirect_response = client.get(f"/{created['short_code']}")
    stats_response = client.get(f"/api/stats/{created['short_code']}")

    assert redirect_response.status_code == 302
    assert redirect_response.headers["Location"] == created["original_url"]
    assert stats_response.get_json()["click_count"] == 1


def test_stats_returns_metadata(client):
    created = create_short_url(client).get_json()
    response = client.get(f"/api/stats/{created['short_code']}")
    body = response.get_json()

    assert response.status_code == 200
    assert body["original_url"] == created["original_url"]
    assert body["short_code"] == created["short_code"]
    assert body["click_count"] == 0
    assert "created_at" in body


def test_missing_short_code_returns_404(client):
    redirect_response = client.get("/missing")
    stats_response = client.get("/api/stats/missing")

    assert redirect_response.status_code == 404
    assert stats_response.status_code == 404
    assert "error" in stats_response.get_json()
