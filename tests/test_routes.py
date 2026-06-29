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
