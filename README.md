# CodeAlpha URL Shortener

A small Flask backend for shortening URLs with SQLite persistence.

## Features

- `POST /api/shorten` creates a short URL.
- `GET /<short_code>` redirects to the original URL and increments click count.
- `GET /api/stats/<short_code>` returns metadata and click count.
- `GET /api/health` returns service health.

## Setup

Use the existing virtual environment from this project folder:

```bash
source .venv/bin/activate
```

The required packages are listed in `requirements.txt`.

## Run

```bash
python run.py
```

The app stores its SQLite database in `instance/urlshortener.sqlite` by default.
Set `DATABASE_URL` in a `.env` file to override it.

## API

Create a short URL:

```bash
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

Create a short URL with a custom code:

```bash
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "custom_code": "example"}'
```

## Test

```bash
pytest
```
