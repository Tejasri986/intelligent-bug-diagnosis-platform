(function () {
  let currentReportId = null;

  const style = document.createElement("style");
  style.textContent = `
    #resolveCard {
      margin-top: 24px;
      padding: 24px;
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 16px;
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
    }
    #resolveCard h3 { margin: 0 0 6px; }
    #resolveCard p.rc-intro { margin: 0 0 14px; color: #6b7280; font-size: 0.9rem; }
    #resolveCard textarea {
      width: 100%;
      min-height: 90px;
      padding: 12px;
      border: 1px solid #d1d5db;
      border-radius: 10px;
      font-family: inherit;
      font-size: 0.95rem;
      box-sizing: border-box;
      resize: vertical;
    }
    #resolveCard button {
      margin-top: 12px;
      padding: 10px 20px;
      border: none;
      border-radius: 8px;
      background: #4f46e5;
      color: #fff;
      font-weight: 600;
      cursor: pointer;
    }
    #resolveCard button:disabled { background: #9ca3af; cursor: not-allowed; }
    #resolveCard .rc-msg { margin-top: 10px; font-size: 0.9rem; }
    #resolveCard .rc-msg.ok { color: #15803d; }
    #resolveCard .rc-msg.err { color: #b91c1c; }
  `;
  document.head.appendChild(style);

  function ensureCard() {
    const results = document.getElementById("analysisResults");
    if (!results || !currentReportId) return;

    let card = document.getElementById("resolveCard");
    if (!card) {
      card = document.createElement("div");
      card.id = "resolveCard";
    }
    results.appendChild(card);

    card.innerHTML = `
      <h3>Resolved this bug? Teach the knowledge base</h3>
      <p class="rc-intro">Enter the confirmed fix. It will be added to the knowledge base so future reports get better duplicate matches and recommendations.</p>
      <textarea id="rcFix" maxlength="2000" placeholder="e.g. Increased the connection pool size and added retry with exponential backoff"></textarea>
      <button type="button" id="rcButton">Mark as resolved</button>
      <div class="rc-msg" id="rcMsg" role="status"></div>
    `;
    document.getElementById("rcButton").addEventListener("click", submitFix);
  }

  async function submitFix() {
    const textarea = document.getElementById("rcFix");
    const button = document.getElementById("rcButton");
    const msg = document.getElementById("rcMsg");
    const fix = textarea.value.trim();

    if (fix.length < 10) {
      msg.className = "rc-msg err";
      msg.textContent = "Please describe the confirmed fix (at least 10 characters).";
      return;
    }

    button.disabled = true;
    button.textContent = "Saving...";
    msg.textContent = "";

    try {
      const response = await fetch("/resolve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ report_id: currentReportId, confirmed_fix: fix }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "HTTP " + response.status);

      msg.className = "rc-msg ok";
      msg.textContent = "Added to the knowledge base (" + data.kb_size + " entries total).";
      textarea.disabled = true;
      button.textContent = "Resolved ✓";
    } catch (err) {
      msg.className = "rc-msg err";
      msg.textContent = "Could not save: " + err.message;
      button.disabled = false;
      button.textContent = "Mark as resolved";
    }
  }

  // After each successful submission, remember the report id and show a fresh card
  const originalFetch = window.fetch;
  window.fetch = async function (...args) {
    const result = await originalFetch.apply(this, args);
    try {
      const url = typeof args[0] === "string" ? args[0] : args[0].url;
      if (url && url.includes("/submit") && result.ok) {
        result
          .clone()
          .json()
          .then((data) => {
            if (data && data.report_id) {
              currentReportId = data.report_id;
              setTimeout(ensureCard, 800);
            }
          })
          .catch(() => {});
      }
    } catch (e) {}
    return result;
  };
})();