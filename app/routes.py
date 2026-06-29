import secrets
import string
from urllib.parse import urlparse

from flask import Blueprint, jsonify, redirect, request

from app.extensions import db
from app.models import ShortURL


api = Blueprint("api", __name__)

ALPHABET = string.ascii_letters + string.digits


def is_valid_url(value):
    parsed = urlparse(value or "")
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_valid_short_code(value):
    allowed = set(ALPHABET + "-_")
    return (
        isinstance(value, str)
        and 3 <= len(value) <= 32
        and all(character in allowed for character in value)
    )


def generate_short_code(length=6):
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if not ShortURL.query.filter_by(short_code=code).first():
            return code


@api.get("/api/health")
def health():
    return jsonify({"status": "ok"}), 200


@api.post("/api/shorten")
def shorten_url():
    payload = request.get_json(silent=True) or {}
    original_url = payload.get("url")
    custom_code = payload.get("custom_code")

    if not is_valid_url(original_url):
        return jsonify({"error": "A valid http or https URL is required."}), 400

    if custom_code is not None:
        if not is_valid_short_code(custom_code):
            return jsonify({"error": "custom_code must be 3-32 URL-safe characters."}), 400
        if ShortURL.query.filter_by(short_code=custom_code).first():
            return jsonify({"error": "custom_code is already in use."}), 409
        short_code = custom_code
    else:
        short_code = generate_short_code()

    short_url = ShortURL(original_url=original_url, short_code=short_code)
    db.session.add(short_url)
    db.session.commit()

    return (
        jsonify(
            {
                "original_url": short_url.original_url,
                "short_code": short_url.short_code,
                "short_url": request.host_url.rstrip("/") + f"/{short_url.short_code}",
            }
        ),
        201,
    )


@api.get("/api/stats/<short_code>")
def stats(short_code):
    short_url = ShortURL.query.filter_by(short_code=short_code).first()
    if not short_url:
        return jsonify({"error": "short_code not found."}), 404

    return jsonify(short_url.to_stats()), 200


@api.get("/<short_code>")
def follow_short_url(short_code):
    short_url = ShortURL.query.filter_by(short_code=short_code).first()
    if not short_url:
        return jsonify({"error": "short_code not found."}), 404

    short_url.clicks += 1
    db.session.commit()

    return redirect(short_url.original_url, code=302)
