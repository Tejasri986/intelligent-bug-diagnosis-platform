(function () {
  function esc(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
  }

  function label(name) {
    return name === "Unknown" ? "Unclassified" : name;
  }

  function barList(items) {
    if (!items || items.length === 0) {
      return '<div class="pa-empty">No data yet</div>';
    }
    const max = Math.max(...items.map((i) => i.count), 1);
    return items
      .map(
        (i) => `
        <div class="pa-row">
          <div class="pa-row-label"><span>${esc(label(i.name))}</span><strong>${esc(i.count)}</strong></div>
          <div class="pa-bar-bg"><div class="pa-bar" style="width:${(i.count / max) * 100}%"></div></div>
        </div>`
      )
      .join("");
  }

  function patternList(items) {
    if (!items || items.length === 0) {
      return '<div class="pa-empty">No systemic patterns detected yet. Submit more bugs.</div>';
    }
    return items
      .map(
        (p) => `
        <div class="pa-pattern">
          <div class="pa-type">${esc(p.type)} &middot; ${esc(p.occurrences)} occurrences</div>
          <div><strong>${esc(p.pattern)}</strong></div>
          <div>${esc(p.detail)}</div>
        </div>`
      )
      .join("");
  }

  function ensureSection() {
    let section = document.getElementById("patternAnalytics");
    if (!section) {
      section = document.createElement("section");
      section.id = "patternAnalytics";
      const host = document.getElementById("intelligence-section") || document.body;
      host.appendChild(section);
    }
    if (!section.querySelector(".pa-body")) {
      section.innerHTML = `
        <div class="pa-header">
          <h2>Defect Pattern Analytics</h2>
          <button class="pa-refresh" type="button">Refresh</button>
        </div>
        <div class="pa-body"><div class="pa-empty">Loading analytics...</div></div>
      `;
      section.querySelector(".pa-refresh").addEventListener("click", loadAnalytics);
    }
    return section;
  }

  async function loadAnalytics() {
    const section = ensureSection();
    const body = section.querySelector(".pa-body");
    try {
      const response = await fetch("/analytics");
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();

      const totalEl = document.getElementById("totalReports");
      if (totalEl) totalEl.textContent = data.total_submissions;

      body.innerHTML = `
        <div class="pa-total">Total bugs analysed: <strong>${esc(data.total_submissions)}</strong></div>
        <div class="pa-grid">
          <div class="pa-card"><h3>High-frequency components</h3>${barList(data.top_components)}</div>
          <div class="pa-card"><h3>Severity distribution</h3>${barList(data.severity_distribution)}</div>
          <div class="pa-card"><h3>Recurring bug themes</h3>${barList(data.recurring_themes)}</div>
          <div class="pa-card"><h3>Top exceptions</h3>${barList(data.top_exceptions)}</div>
        </div>
        <div class="pa-patterns">
          <h3>Systemic issue patterns</h3>
          ${patternList(data.systemic_patterns)}
        </div>
      `;
    } catch (err) {
      body.innerHTML = '<div class="pa-error">Could not load analytics: ' + esc(err.message) + "</div>";
    }
  }

  // Refresh analytics (and the total counter) after each successful bug submission
  const originalFetch = window.fetch;
  window.fetch = async function (...args) {
    const result = await originalFetch.apply(this, args);
    try {
      const url = typeof args[0] === "string" ? args[0] : args[0].url;
      if (url && url.includes("/submit") && result.ok) {
        setTimeout(loadAnalytics, 500);
      }
    } catch (e) {}
    return result;
  };

  document.addEventListener("DOMContentLoaded", loadAnalytics);
})();