# Page Pulse

Page Pulse is a lightweight, single-page website auditing tool. Paste in
any URL and get an instant snapshot of its HTTP status, response time,
and a handful of on-page SEO and accessibility signals — no build step,
no frontend framework, just Flask + vanilla HTML/CSS/JS.

## Features

- 🔎 **Single-page UI** — URL input, Audit button, loading spinner, and a
  responsive card-based results grid.
- ⚡ **Fast backend audit** — fetches the target page with a 10-second
  timeout and measures real response time.
- 📊 **Report includes:**
  - HTTP status code
  - Response time (ms)
  - Page title
  - Meta description (falls back to Open Graph description)
  - Number of `<h1>` tags
  - Number of `<img>` tags missing an `alt` attribute
  - Approximate visible word count (scripts, styles, head, etc. excluded)
- 🛡️ **Robust error handling** — invalid URLs, missing URLs, timeouts,
  DNS/connection failures, SSL errors, too-many-redirects, and non-HTML
  responses are all caught and returned as clear JSON error messages
  instead of crashing the server.
- 📱 **Responsive design** — works cleanly on mobile, tablet, and desktop.
- ⌨️ **Keyboard-friendly** — press Enter in the URL field to run an audit.
- 🚀 **Deployment-ready** — ships with a `gunicorn`-based `Procfile`-style
  entry point and instructions for deploying to Render.

## Project structure

```
page-pulse/
├── app.py                 # Flask backend + /audit API
├── requirements.txt        # Python dependencies
├── .gitignore
├── README.md
├── templates/
│   └── index.html          # Single-page frontend markup
└── static/
    ├── style.css            # Responsive, modern styling
    └── script.js            # Fetch call, rendering, error handling
```

## Requirements

- Python 3.9+
- pip

## Setup (local development)

1. **Clone the project and enter the directory:**

   ```bash
   git clone <your-repo-url> page-pulse
   cd page-pulse
   ```

2. **Create and activate a virtual environment:**

   ```bash
   python -m venv venv
   source venv/bin/activate   # on Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Run the app:**

   ```bash
   python app.py
   ```

   The app will be available at `http://localhost:5000`.

## Running with Gunicorn (production-style locally)

```bash
gunicorn app:app --bind 0.0.0.0:5000
```

## API usage

### `POST /audit`

**Request body (JSON):**

```json
{
  "url": "https://example.com"
}
```

> Tip: if you omit the scheme (e.g. `example.com`), Page Pulse will
> default to `https://`.

**Successful response (`200 OK`):**

```json
{
  "url": "https://example.com",
  "final_url": "https://example.com/",
  "redirected": true,
  "status_code": 200,
  "response_time_ms": 184,
  "title": "Example Domain",
  "meta_description": "This domain is for use in illustrative examples.",
  "h1_count": 1,
  "images_missing_alt": 0,
  "word_count": 28
}
```

**Error response (e.g. `400`, `502`, `504`):**

```json
{
  "error": "The request timed out after 10 seconds."
}
```

Example `curl` call:

```bash
curl -X POST http://localhost:5000/audit \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

## Error handling covered

| Scenario                          | HTTP status | Behavior                                  |
|------------------------------------|-------------|--------------------------------------------|
| Missing/empty URL                  | 400         | `"URL is required."`                        |
| Malformed / unsupported scheme     | 400         | `"That doesn't look like a valid URL."`     |
| Invalid JSON body                  | 400         | `"Request body must be valid JSON."`        |
| Request timeout (>10s)             | 504         | Timeout message returned                    |
| DNS / connection failure           | 502         | Connection error message returned           |
| SSL certificate error              | 502         | SSL error message returned                  |
| Too many redirects                 | 502         | Redirect loop message returned              |
| Non-HTML response (e.g. a PDF/API) | 200         | Report includes an `"error"` explaining why |
| Target site returns 4xx/5xx        | 200         | Status code is reported as part of the audit (this is not treated as a Page Pulse error — the fetch itself succeeded) |
| Unexpected parsing failure         | 500         | Generic server error message returned       |

## Deployment (Render)

1. Push this project to a GitHub repository.
2. In the [Render dashboard](https://dashboard.render.com/), click
   **New +** → **Web Service**, and connect your repository.
3. Configure the service:
   - **Environment:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Click **Create Web Service**. Render will install dependencies and
   start the app automatically. No environment variables are required
   for the base setup.

Once deployed, Render will give you a public URL where Page Pulse is
live and ready to audit pages.

## Notes & limitations

- ## Design Decisions

### 1. Flask as Backend Framework

Flask was chosen because it is lightweight, easy to configure, and suitable for building a small REST API-based web application like Page Pulse.

### 2. BeautifulSoup for HTML Parsing

BeautifulSoup was used for extracting webpage information such as title, meta description, headings, images, and visible text because it provides simple and reliable HTML parsing.

### 3. Timeout and Exception Handling

Timeouts and error handling were implemented to prevent application crashes when URLs are invalid, unreachable, slow, or return non-HTML content. This improves reliability and user experience.Page Pulse fetches pages server-side, so it cannot audit pages that
  require authentication or execute significant client-side JavaScript
  to render their content (it audits the initial HTML response, not a
  rendered DOM).
- Word count is an approximation based on visible text nodes after
  removing `<script>`, `<style>`, `<head>`, `<noscript>`, and similar
  non-visible elements — it is not a substitute for a full readability
  or content analysis tool.

## License

This project is provided as-is for educational and portfolio use.
