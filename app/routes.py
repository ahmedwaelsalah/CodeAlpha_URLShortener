import secrets
import string
from urllib.parse import urlparse

from flask import Blueprint, jsonify, redirect, render_template, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ShortURL


api = Blueprint("api", __name__)

ALPHABET = string.ascii_letters + string.digits
MAX_URL_LENGTH = 2048
SHORT_CODE_RETRY_LIMIT = 5
SHORT_CODE_GENERATION_ERROR = "Could not generate a unique short code. Please try again."


def is_valid_url(value):
    if not isinstance(value, str) or not value or len(value) > MAX_URL_LENGTH:
        return False

    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def generate_short_code(length=6):
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if not ShortURL.query.filter_by(short_code=code).first():
            return code


@api.get("/api/health")
def health():
    return jsonify({"status": "ok"}), 200


@api.get("/")
def index():
    return render_template("index.html")


@api.post("/api/shorten")
def shorten_url():
    payload = request.get_json(silent=True) or {}
    original_url = payload.get("url")

    if not is_valid_url(original_url):
        return jsonify({"error": "A valid http or https URL is required."}), 400

    for _ in range(SHORT_CODE_RETRY_LIMIT):
        short_url = ShortURL(original_url=original_url, short_code=generate_short_code())
        db.session.add(short_url)

        try:
            db.session.commit()
            break
        except IntegrityError:
            db.session.rollback()
    else:
        return jsonify({"error": SHORT_CODE_GENERATION_ERROR}), 500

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

    short_url.click_count += 1
    db.session.commit()

    return redirect(short_url.original_url, code=302)
