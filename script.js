/**
 * Page Pulse — frontend logic
 * Handles form submission, calls POST /audit, and renders results/errors.
 */

(() => {
  const urlInput = document.getElementById('url-input');
  const auditBtn = document.getElementById('audit-btn');
  const btnLabel = auditBtn.querySelector('.btn-label');
  const errorMessageEl = document.getElementById('error-message');
  const loadingEl = document.getElementById('loading');
  const resultsEl = document.getElementById('results');

  /** Reset error/results panels before a new request. */
  function clearMessages() {
    errorMessageEl.hidden = true;
    errorMessageEl.textContent = '';
    resultsEl.hidden = true;
    resultsEl.innerHTML = '';
  }

  function showError(message) {
    errorMessageEl.textContent = message;
    errorMessageEl.hidden = false;
  }

  function setLoading(isLoading) {
    loadingEl.hidden = !isLoading;
    auditBtn.disabled = isLoading;
    urlInput.disabled = isLoading;
    btnLabel.textContent = isLoading ? 'Auditing…' : 'Audit';
  }

  function statusBadgeClass(statusCode) {
    if (statusCode >= 200 && statusCode < 300) return 'badge--success';
    if (statusCode >= 300 && statusCode < 400) return 'badge--warning';
    return 'badge--danger';
  }

  function speedBadgeClass(ms) {
    if (ms <= 800) return 'badge--success';
    if (ms <= 2000) return 'badge--warning';
    return 'badge--danger';
  }

  function altBadgeClass(count) {
    if (count === 0) return 'badge--success';
    if (count <= 5) return 'badge--warning';
    return 'badge--danger';
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  /** Build and inject result cards from a successful audit report. */
  function renderResults(report) {
    const cards = [];

    cards.push(`
      <div class="results__header">
        <h2>Audit results</h2>
        <span class="results__url">${escapeHtml(report.final_url || report.url)}</span>
      </div>
    `);

    if (report.redirected) {
      cards.push(`
        <div class="notice">
          This URL redirected to <strong>${escapeHtml(report.final_url)}</strong>.
        </div>
      `);
    }

    cards.push(`
      <div class="card">
        <span class="card__label">Status code</span>
        <span class="card__value">
          <span class="badge ${statusBadgeClass(report.status_code)}">${report.status_code}</span>
        </span>
      </div>
    `);

    cards.push(`
      <div class="card">
        <span class="card__label">Response time</span>
        <span class="card__value">
          <span class="badge ${speedBadgeClass(report.response_time_ms)}">${report.response_time_ms} ms</span>
        </span>
      </div>
    `);

    cards.push(`
      <div class="card card--full">
        <span class="card__label">Page title</span>
        <span class="card__value small">${report.title ? escapeHtml(report.title) : '<em>Missing</em>'}</span>
      </div>
    `);

    cards.push(`
      <div class="card card--full">
        <span class="card__label">Meta description</span>
        <span class="card__value small">${report.meta_description ? escapeHtml(report.meta_description) : '<em>Missing</em>'}</span>
      </div>
    `);

    cards.push(`
      <div class="card">
        <span class="card__label">H1 tags</span>
        <span class="card__value">${report.h1_count}</span>
      </div>
    `);

    cards.push(`
      <div class="card">
        <span class="card__label">Images missing alt</span>
        <span class="card__value">
          <span class="badge ${altBadgeClass(report.images_missing_alt)}">${report.images_missing_alt}</span>
        </span>
      </div>
    `);

    cards.push(`
      <div class="card">
        <span class="card__label">Visible word count</span>
        <span class="card__value">${report.word_count.toLocaleString()}</span>
      </div>
    `);

    resultsEl.innerHTML = cards.join('');
    resultsEl.hidden = false;
  }

  async function runAudit() {
    clearMessages();

    const rawUrl = urlInput.value.trim();
    if (!rawUrl) {
      showError('Please enter a URL to audit.');
      return;
    }

    setLoading(true);

    try {
      const response = await fetch('/audit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: rawUrl }),
      });

      let data;
      try {
        data = await response.json();
      } catch (parseErr) {
        showError('Unexpected response from the server. Please try again.');
        return;
      }

      if (!response.ok) {
        showError(data.error || 'Something went wrong while auditing this page.');
        return;
      }

      if (data.error) {
        // Successful HTTP fetch, but the payload itself carries a soft error
        // (e.g. non-HTML content type).
        showError(data.error);
        return;
      }

      renderResults(data);
    } catch (networkErr) {
      showError('Could not reach the audit service. Check your connection and try again.');
    } finally {
      setLoading(false);
    }
  }

  auditBtn.addEventListener('click', runAudit);

  urlInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      runAudit();
    }
  });
})();
