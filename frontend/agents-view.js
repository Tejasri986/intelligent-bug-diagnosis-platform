(function () {
  const AGENTS = [
    { n: 1, name: "Triage Agent", match: "triage" },
    { n: 2, name: "Log Analysis", match: "log" },
    { n: 3, name: "Duplicate Detection", match: "duplic" },
    { n: 4, name: "Root Cause Analysis", match: "root" },
    { n: 5, name: "Remediation Agent", match: "remed" },
  ];

  let latest = null; // analysis of the most recent submission

  const style = document.createElement("style");
  style.textContent = `
    .agent-card { cursor: pointer; transition: transform .15s ease, box-shadow .15s ease; }
    .agent-card:hover { transform: translateY(-3px); box-shadow: 0 8px 20px rgba(79,70,229,.15); }
    .agent-card:focus-visible { outline: 3px solid #4f46e5; outline-offset: 2px; }
    #agentStrip { display: flex; flex-wrap: wrap; gap: 10px; margin: 18px 0; }
    #agentStrip button {
      padding: 9px 16px; border: 1px solid #d1d5db; border-radius: 999px;
      background: #fff; font-weight: 600; cursor: pointer; font-family: inherit;
    }
    #agentStrip button:hover { background: #eef2ff; border-color: #4f46e5; }
    #avOverlay {
      position: fixed; inset: 0; background: rgba(17,24,39,.55);
      display: none; align-items: center; justify-content: center; z-index: 9999; padding: 20px;
    }
    #avOverlay.open { display: flex; }
    #avModal {
      background: #fff; width: 100%; max-width: 760px; max-height: 85vh; overflow-y: auto;
      border-radius: 16px; padding: 26px; box-shadow: 0 20px 50px rgba(0,0,0,.3);
    }
    #avModal .av-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
    #avModal h2 { margin: 0; font-size: 1.3rem; }
    #avModal .av-close {
      border: none; background: #f3f4f6; border-radius: 8px; width: 34px; height: 34px;
      font-size: 1.1rem; cursor: pointer;
    }
    #avModal .av-sub { color: #6b7280; font-size: .85rem; margin-bottom: 16px; }
    #avModal .av-field { margin-bottom: 12px; }
    #avModal .av-label { font-size: .72rem; font-weight: 700; letter-spacing: .05em; color: #6b7280; text-transform: uppercase; }
    #avModal .av-value { margin-top: 2px; font-size: .95rem; word-break: break-word; }
    #avModal ul { margin: 4px 0 0; padding-left: 20px; }
    #avModal li { margin-bottom: 4px; }
    #avModal .av-item { background: #f8f9fc; border-radius: 10px; padding: 12px; margin-top: 6px; }
    #avModal .av-item.confirmed { background: #ecfdf5; border-left: 4px solid #16a34a; }
    #avModal .av-badge {
      display: inline-block; background: #16a34a; color: #fff; font-size: .7rem;
      font-weight: 700; padding: 2px 8px; border-radius: 999px; margin-bottom: 6px;
    }
    #avModal .av-empty { color: #6b7280; }
  `;
  document.head.appendChild(style);

  function esc(v) {
    const d = document.createElement("div");
    d.textContent = v == null ? "" : String(v);
    return d.innerHTML;
  }

  function pretty(key) {
    return key.replace(/_/g, " ");
  }

  function renderValue(v) {
    if (v == null || v === "") return '<span class="av-empty">—</span>';
    if (Array.isArray(v)) {
      if (v.length === 0) return '<span class="av-empty">None</span>';
      if (v.every((x) => typeof x !== "object")) {
        return "<ul>" + v.map((x) => "<li>" + esc(x) + "</li>").join("") + "</ul>";
      }
      return v.map((x) => renderValue(x)).join("");
    }
    if (typeof v === "object") {
      const confirmed = v.confirmed_fix ? " confirmed" : "";
      const badge = v.confirmed_fix ? '<span class="av-badge">✓ TEAM-CONFIRMED FIX</span><br>' : "";
      return (
        '<div class="av-item' + confirmed + '">' + badge +
        Object.keys(v).map((k) => fieldHtml(k, v[k])).join("") +
        "</div>"
      );
    }
    if (typeof v === "number") return esc(Number.isInteger(v) ? v : v.toFixed(1));
    return esc(v);
  }

  function fieldHtml(key, value) {
    if (key === "report_id") return "";
    return (
      '<div class="av-field"><div class="av-label">' + esc(pretty(key)) +
      '</div><div class="av-value">' + renderValue(value) + "</div></div>"
    );
  }

  function findData(agent) {
    if (!latest) return null;
    const key = Object.keys(latest).find((k) => k.toLowerCase().includes(agent.match));
    return key ? latest[key] : null;
  }

  function ensureModal() {
    let overlay = document.getElementById("avOverlay");
    if (overlay) return overlay;
    overlay = document.createElement("div");
    overlay.id = "avOverlay";
    overlay.innerHTML = '<div id="avModal" role="dialog" aria-modal="true"></div>';
    document.body.appendChild(overlay);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) closeModal(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
    return overlay;
  }

  function closeModal() {
    const o = document.getElementById("avOverlay");
    if (o) o.classList.remove("open");
  }

  function openAgent(index) {
    const agent = AGENTS[index];
    const overlay = ensureModal();
    const modal = document.getElementById("avModal");
    const data = findData(agent);

    let body;
    if (!latest) {
      body = '<p class="av-empty">No analysis yet. Submit a bug first and this agent’s results will appear here.</p>';
    } else if (data == null) {
      body =
        '<p class="av-empty">The server did not return data for this agent.</p>' +
        '<p class="av-empty">Keys received: ' + esc(Object.keys(latest).join(", ")) + "</p>";
    } else if (typeof data === "object" && !Array.isArray(data)) {
      body = Object.keys(data).map((k) => fieldHtml(k, data[k])).join("");
    } else {
      body = renderValue(data);
    }

    modal.innerHTML =
      '<div class="av-head"><h2>Agent 0' + agent.n + " · " + esc(agent.name) +
      '</h2><button class="av-close" type="button" aria-label="Close">✕</button></div>' +
      '<div class="av-sub">Analysis for the latest submitted bug</div>' + body;
    modal.querySelector(".av-close").addEventListener("click", closeModal);
    overlay.classList.add("open");
  }

  function wireCards() {
    document.querySelectorAll(".agent-card").forEach((card, i) => {
      if (i > 4) return;
      card.setAttribute("role", "button");
      card.setAttribute("tabindex", "0");
      card.addEventListener("click", () => openAgent(i));
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openAgent(i); }
      });
    });
  }

  function buildStrip() {
    const summary = document.querySelector("#analysisResults .result-summary");
    if (!summary) return;
    const old = document.getElementById("agentStrip");
    if (old) old.remove();
    const strip = document.createElement("div");
    strip.id = "agentStrip";
    AGENTS.forEach((a, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = "Agent 0" + a.n + " · " + a.name;
      b.addEventListener("click", () => openAgent(i));
      strip.appendChild(b);
    });
    summary.insertAdjacentElement("afterend", strip);
  }

  // Capture the analysis returned by each successful submission
  const originalFetch = window.fetch;
  window.fetch = async function (...args) {
    const result = await originalFetch.apply(this, args);
    try {
      const url = typeof args[0] === "string" ? args[0] : args[0].url;
      if (url && url.includes("/submit") && result.ok) {
        result.clone().json().then((data) => {
          latest = (data && data.analysis) || data;
          buildStrip();
        }).catch(() => {});
      }
    } catch (e) {}
    return result;
  };

  document.addEventListener("DOMContentLoaded", wireCards);
})();