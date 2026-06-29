def create_short_url(client, url="https://example.com/articles/one", **payload):
    data = {"url": url}
    data.update(payload)
    return client.post("/api/shorten", json=data)


def test_health_check(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_shorten_url_generates_code(client):
    response = create_short_url(client)
    body = response.get_json()

    assert response.status_code == 201
    assert body["original_url"] == "https://example.com/articles/one"
    assert len(body["short_code"]) == 6
    assert body["short_url"].endswith(f"/{body['short_code']}")


def test_shorten_url_accepts_custom_code(client):
    response = create_short_url(client, custom_code="docs_123")

    assert response.status_code == 201
    assert response.get_json()["short_code"] == "docs_123"


def test_shorten_url_rejects_invalid_url(client):
    response = create_short_url(client, url="not-a-url")

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_shorten_url_rejects_duplicate_custom_code(client):
    first = create_short_url(client, custom_code="dup-code")
    second = create_short_url(client, url="https://example.org", custom_code="dup-code")

    assert first.status_code == 201
    assert second.status_code == 409


def test_redirect_increments_clicks_and_redirects(client):
    created = create_short_url(client, custom_code="go-now").get_json()

    redirect_response = client.get(f"/{created['short_code']}")
    stats_response = client.get(f"/api/stats/{created['short_code']}")

    assert redirect_response.status_code == 302
    assert redirect_response.headers["Location"] == created["original_url"]
    assert stats_response.get_json()["clicks"] == 1


def test_stats_returns_metadata(client):
    created = create_short_url(client, custom_code="stats").get_json()
    response = client.get("/api/stats/stats")
    body = response.get_json()

    assert response.status_code == 200
    assert body["original_url"] == created["original_url"]
    assert body["short_code"] == "stats"
    assert body["clicks"] == 0
    assert "created_at" in body


def test_missing_short_code_returns_404(client):
    redirect_response = client.get("/missing")
    stats_response = client.get("/api/stats/missing")

    assert redirect_response.status_code == 404
    assert stats_response.status_code == 404
