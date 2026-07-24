"""
Page Pulse
==========
A lightweight website auditing tool.

Given a URL, this Flask application fetches the page, measures response
time, and extracts a handful of on-page SEO / accessibility signals:
HTTP status code, page title, meta description, H1 count, images
missing `alt` attributes, and an approximate visible word count.

Run locally:
    python app.py

Production:
    gunicorn app:app
"""

import time
import re
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REQUEST_TIMEOUT_SECONDS = 10
MAX_REDIRECTS = 5
USER_AGENT = (
    "Mozilla/5.0 (compatible; PagePulseBot/1.0; "
    "+https://github.com/page-pulse) AppleWebKit/537.36"
)

# Tags whose text content should be excluded from the visible word count.
NON_VISIBLE_TAGS = ["script", "style", "head", "noscript", "template", "meta", "link"]


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def normalize_and_validate_url(raw_url: str):
    """
    Validate a user-supplied URL and normalize it.

    Returns a tuple of (normalized_url, error_message). Exactly one of the
    two values will be truthy/None depending on success or failure.
    """
    if raw_url is None:
        return None, "URL is required."

    candidate = raw_url.strip()

    if not candidate:
        return None, "URL is required."

    # Default to https:// if no scheme was supplied, so users can type
    # "example.com" instead of the full "https://example.com".
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", candidate):
        candidate = f"https://{candidate}"

    parsed = urlparse(candidate)

    if parsed.scheme not in ("http", "https"):
        return None, "Only http:// and https:// URLs are supported."

    if not parsed.netloc:
        return None, "That doesn't look like a valid URL."

    # A very basic sanity check on the hostname (must contain a dot or be
    # 'localhost', and must not contain spaces).
    hostname = parsed.hostname or ""
    if " " in candidate or not hostname:
        return None, "That doesn't look like a valid URL."

    return candidate, None


# ---------------------------------------------------------------------------
# Page analysis helpers
# ---------------------------------------------------------------------------

def extract_visible_word_count(soup: BeautifulSoup) -> int:
    """Approximate the number of visible words on the page."""
    # Work on a copy so we don't mutate the soup used for other extractions.
    body = soup.body if soup.body else soup

    for tag in body.find_all(NON_VISIBLE_TAGS):
        tag.decompose()

    # Also strip HTML comments, which BeautifulSoup keeps as NavigableString-like
    # Comment objects; get_text() would otherwise include their contents.
    text = body.get_text(separator=" ", strip=True)
    words = re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE)
    return len(words)


def extract_meta_description(soup: BeautifulSoup):
    """Pull the meta description content, if present."""
    tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if tag and tag.get("content"):
        return tag["content"].strip()

    # Fall back to Open Graph description if a standard meta tag is absent.
    og_tag = soup.find("meta", attrs={"property": re.compile(r"^og:description$", re.I)})
    if og_tag and og_tag.get("content"):
        return og_tag["content"].strip()

    return None


def count_images_missing_alt(soup: BeautifulSoup) -> int:
    """Count <img> tags with no alt attribute, or an empty/whitespace alt."""
    images = soup.find_all("img")
    missing = 0
    for img in images:
        alt = img.get("alt")
        if alt is None or not alt.strip():
            missing += 1
    return missing


def build_report(url: str, response: requests.Response, elapsed_ms: int) -> dict:
    """Assemble the JSON-serializable audit report from a successful fetch."""
    content_type = response.headers.get("Content-Type", "")

    if "html" not in content_type.lower():
        return {
            "url": url,
            "status_code": response.status_code,
            "response_time_ms": elapsed_ms,
            "error": (
                f"The response was not HTML (Content-Type: "
                f"{content_type or 'unknown'}). Nothing to audit."
            ),
        }

    soup = BeautifulSoup(response.text, "html.parser")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag and title_tag.get_text(strip=True) else None

    h1_count = len(soup.find_all("h1"))

    return {
        "url": url,
        "final_url": response.url,
        "redirected": response.url != url,
        "status_code": response.status_code,
        "response_time_ms": elapsed_ms,
        "title": title,
        "meta_description": extract_meta_description(soup),
        "h1_count": h1_count,
        "images_missing_alt": count_images_missing_alt(soup),
        "word_count": extract_visible_word_count(soup),
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Serve the single-page frontend."""
    return render_template("index.html")


@app.route("/audit", methods=["POST"])
def audit():
    """
    Accepts JSON: {"url": "https://example.com"}
    Returns a JSON audit report, or a JSON error with an appropriate
    HTTP status code.
    """
    payload = request.get_json(silent=True)

    if payload is None:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_url = payload.get("url")
    url, validation_error = normalize_and_validate_url(raw_url)

    if validation_error:
        return jsonify({"error": validation_error}), 400

    headers = {"User-Agent": USER_AGENT}

    try:
        start_time = time.monotonic()
        response = requests.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=True,
        )
        elapsed_ms = round((time.monotonic() - start_time) * 1000)

    except requests.exceptions.Timeout:
        return jsonify({
            "error": f"The request timed out after {REQUEST_TIMEOUT_SECONDS} seconds."
        }), 504

    except requests.exceptions.SSLError:
        return jsonify({
            "error": "SSL certificate verification failed for this URL."
        }), 502

    except requests.exceptions.ConnectionError:
        return jsonify({
            "error": "Could not connect to the site. Check the domain name and "
                     "try again (it may also be temporarily unreachable)."
        }), 502

    except requests.exceptions.TooManyRedirects:
        return jsonify({
            "error": "Too many redirects occurred while trying to reach this URL."
        }), 502

    except requests.exceptions.RequestException as exc:
        return jsonify({
            "error": f"Failed to fetch the URL: {str(exc)}"
        }), 502

    # Fetch succeeded at the transport level; server-side errors (4xx/5xx)
    # are still reported back as part of the audit rather than treated as
    # exceptions, since the response itself was received successfully.
    try:
        report = build_report(url, response, elapsed_ms)
    except Exception as exc:  # noqa: BLE001 - guard against unexpected parse errors
        return jsonify({
            "error": f"Failed to parse the page content: {str(exc)}"
        }), 500

    return jsonify(report), 200


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify({"error": "Method not allowed."}), 405


@app.errorhandler(500)
def internal_error(_error):
    return jsonify({"error": "An unexpected server error occurred."}), 500


if __name__ == "__main__":
    # Debug mode should be disabled in production; use gunicorn there instead.
    app.run(host="0.0.0.0", port=5000, debug=True)
