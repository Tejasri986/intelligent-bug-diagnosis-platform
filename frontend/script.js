"use strict";

const bugForm = document.getElementById("bugForm");
const formMessage = document.getElementById("formMessage");
const totalReports = document.getElementById("totalReports");
const analysisResults = document.getElementById("analysisResults");
const submitButton = document.getElementById("submitButton");
const fileInput = document.getElementById("file");
const fileLabel = document.getElementById("fileLabel");
const fileDropzone = document.getElementById("fileDropzone");
const copyTraceBtn = document.getElementById("copyTraceBtn");

let reportCount = 0;

// Load the stylesheet for the Structured Findings Display
(function loadFindingsStyles() {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "/static/findings.css";
    document.head.appendChild(link);
})();

// Container for the Structured Findings Display (placed under the agent cards)
const findingsResults = document.createElement("section");
findingsResults.id = "findingsResults";
findingsResults.className = "findings";
findingsResults.style.display = "none";
if (analysisResults) {
    analysisResults.insertAdjacentElement("afterend", findingsResults);
} else {
    document.body.appendChild(findingsResults);
}

// Active sidebar link handling
document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", () => {
        document.querySelectorAll(".nav-link").forEach(el => el.classList.remove("active"));
        link.classList.add("active");
    });
});

// File upload preview feedback
if (fileInput) {
    fileInput.addEventListener("change", () => {
        const selected = fileInput.files[0];
        if (selected) {
            const sizeKB = (selected.size / 1024).toFixed(1);
            fileLabel.innerHTML = `<strong>${selected.name}</strong> (${sizeKB} KB)`;
            fileDropzone.classList.add("has-file");
        } else {
            fileLabel.innerHTML = `<strong>Click to upload</strong> or drag and drop log file`;
            fileDropzone.classList.remove("has-file");
        }
    });
}

// Copy stack trace button
if (copyTraceBtn) {
    copyTraceBtn.addEventListener("click", async () => {
        const traceText = document.getElementById("codePath").textContent;
        try {
            await navigator.clipboard.writeText(traceText);
            copyTraceBtn.textContent = "Copied!";
            setTimeout(() => {
                copyTraceBtn.textContent = "Copy";
            }, 1800);
        } catch {
            copyTraceBtn.textContent = "Failed";
            setTimeout(() => {
                copyTraceBtn.textContent = "Copy";
            }, 1800);
        }
    });
}

// Smooth scroll to form
function showSubmitForm() {
    document.getElementById("submit-section").scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
    document.getElementById("title").focus();
}

function displayValue(value) {
    if (value === null || value === undefined || value === "") {
        return "Not available";
    }
    if (typeof value === "object") {
        return JSON.stringify(value, null, 2);
    }
    return String(value);
}

function getField(object, names, fallback = null) {
    if (!object || typeof object !== "object") {
        return fallback;
    }
    for (const name of names) {
        if (object[name] !== undefined && object[name] !== null && object[name] !== "") {
            return object[name];
        }
    }
    return fallback;
}

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = displayValue(value);
    }
}

function setConfidence(valueId, barId, value) {
    const valueElement = document.getElementById(valueId);
    const barElement = document.getElementById(barId);
    if (!valueElement || !barElement) return;

    let score = Number(value);
    if (value === null || value === undefined || value === "" || !Number.isFinite(score)) {
        valueElement.textContent = "Not available";
        barElement.style.width = "0%";
        return;
    }

    if (score >= 0 && score <= 1) {
        score *= 100;
    }
    score = Math.max(0, Math.min(100, score));

    valueElement.textContent = `${score.toFixed(1)}%`;
    barElement.style.width = `${score}%`;
}

function updateSeverity(severity) {
    const element = document.getElementById("severity");
    const level = String(severity || "").trim().toLowerCase();

    element.textContent = displayValue(severity);
    element.className = "severity-value";

    if (["critical", "high", "medium", "low"].includes(level)) {
        element.classList.add(`severity-${level}`);
    }

    document.querySelectorAll(".severity-track span").forEach(item => {
        item.classList.toggle("selected", item.dataset.level === level);
    });
}

function updateAgentStatus(selector, successful) {
    document.querySelectorAll(selector).forEach(element => {
        element.textContent = successful ? "Completed" : "Incomplete";
        element.classList.toggle("status-complete", successful);
        element.classList.toggle("status-incomplete", !successful);
    });
}

function displayCodePath(logs) {
    const codePath = document.getElementById("codePath");
    const path = getField(logs, [
        "probable_code_path",
        "code_path",
        "stack_trace",
        "traceback",
        "call_stack"
    ]);

    if (Array.isArray(path)) {
        codePath.textContent = path.length
            ? path.map(displayValue).join("\n")
            : "No code path detected.";
    } else if (typeof path === "string" && path.trim()) {
        codePath.textContent = path;
    } else {
        codePath.textContent = "No code path detected in the submitted logs.";
    }
}

/* ---------- Structured Findings Display (Milestone 3) ---------- */

// Safe element builder: all text is inserted with textContent (no HTML injection)
function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function clampPercent(value) {
    const score = Number(value);
    if (!Number.isFinite(score)) return 0;
    return Math.max(0, Math.min(100, score));
}

function meter(label, value) {
    const percent = clampPercent(value);
    const row = el("div", "fd-meter");
    row.appendChild(el("span", "fd-meter-label", label));

    const bar = el("div", "fd-bar");
    const fill = document.createElement("span");
    fill.style.width = `${percent}%`;
    bar.appendChild(fill);
    row.appendChild(bar);

    row.appendChild(el("span", "fd-meter-value", `${percent.toFixed(1)}%`));
    return row;
}

function bulletList(items, className) {
    const list = document.createElement(className === "fd-steps" ? "ol" : "ul");
    list.className = className || "fd-list";
    items.forEach(item => list.appendChild(el("li", null, displayValue(item))));
    return list;
}

function failureLocation(logs) {
    const file = getField(logs, ["failure_file"]);
    if (!file) return null;

    let text = String(file);
    const line = getField(logs, ["failure_line"]);
    const method = getField(logs, ["failure_method"]);
    if (line) text += `:${line}`;
    if (method) text += ` (${method})`;
    return text;
}

function buildFindingsHeader(analysis, reportId) {
    const triage = analysis.triage || {};
    const logs = analysis.log_analysis || {};

    const head = el("div", "findings-head");

    const titleBlock = el("div");
    titleBlock.appendChild(el("h2", null, "Diagnosis findings"));
    titleBlock.appendChild(el("p", "findings-sub", `Report ${displayValue(reportId)}`));
    head.appendChild(titleBlock);

    const facts = el("div", "findings-facts");

    const severity = getField(triage, ["severity"]);
    if (severity) {
        const level = String(severity).toLowerCase();
        facts.appendChild(el("span", `fd-chip fd-sev-${level}`, `Severity: ${severity}`));
    }

    const priority = getField(triage, ["priority"]);
    if (priority) facts.appendChild(el("span", "fd-chip", `Priority: ${priority}`));

    const component = getField(triage, ["affected_component"]);
    if (component) facts.appendChild(el("span", "fd-chip", `Component: ${component}`));

    const exception = getField(logs, ["exception_type"]);
    if (exception) facts.appendChild(el("span", "fd-chip", `Exception: ${exception}`));

    const location = failureLocation(logs);
    if (location) facts.appendChild(el("span", "fd-chip", `Failure: ${location}`));

    head.appendChild(facts);
    return head;
}

function buildRootCauseCard(rootCause) {
    const card = el("article", "fd-card");
    card.appendChild(el("h3", null, "Root cause hypothesis"));

    if (!rootCause) {
        card.appendChild(el("p", "fd-empty", "The Root Cause Agent did not return a result."));
        return card;
    }

    card.appendChild(el("span", "fd-category", displayValue(rootCause.category)));
    card.appendChild(el("p", null, displayValue(rootCause.hypothesis)));
    card.appendChild(meter("Confidence", rootCause.confidence_score));

    const evidence = Array.isArray(rootCause.supporting_evidence) ? rootCause.supporting_evidence : [];
    card.appendChild(el("h4", null, "Supporting evidence"));
    if (evidence.length) {
        card.appendChild(bulletList(evidence));
    } else {
        card.appendChild(el("p", "fd-empty", "No supporting evidence found."));
    }

    if (rootCause.reasoning) {
        card.appendChild(el("p", "fd-muted", rootCause.reasoning));
    }
    return card;
}

function buildDuplicatesCard(duplicates) {
    const card = el("article", "fd-card");
    card.appendChild(el("h3", null, "Duplicate and similar issues"));

    if (!duplicates) {
        card.appendChild(el("p", "fd-empty", "The Duplicate Detection Agent did not return a result."));
        return card;
    }

    const matches = Array.isArray(duplicates.matches) ? duplicates.matches : [];

    if (!matches.length) {
        card.appendChild(el("p", "fd-empty", "No similar historical issues found."));
        return card;
    }

    const banner = duplicates.is_potential_duplicate
        ? el("div", "fd-banner fd-banner-dup", "Likely duplicate of a past issue")
        : el("div", "fd-banner fd-banner-info", "No exact duplicate. Closest resolved issues are shown.");
    card.appendChild(banner);

    matches.forEach(match => {
        const item = el("div", "fd-match");
        item.appendChild(el("p", "fd-match-title", `#${displayValue(match.bug_id)}  ${displayValue(match.title)}`));

        const tags = el("div", "fd-tags");
        if (match.component) tags.appendChild(el("span", "fd-tag", match.component));
        if (match.status) tags.appendChild(el("span", "fd-tag", match.status));
        if (match.resolution) {
            const fixed = String(match.resolution).toUpperCase() === "FIXED";
            tags.appendChild(el("span", fixed ? "fd-tag fd-tag-fixed" : "fd-tag", match.resolution));
        }
        item.appendChild(tags);

        item.appendChild(meter("Similarity", match.similarity_score));
        item.appendChild(el("p", "fd-muted", displayValue(match.resolution_summary)));
        card.appendChild(item);
    });

    return card;
}

function buildRemediationCard(remediation) {
    const card = el("article", "fd-card fd-wide");
    card.appendChild(el("h3", null, "Recommended fix"));

    if (!remediation) {
        card.appendChild(el("p", "fd-empty", "The Remediation Agent did not return a result."));
        return card;
    }

    card.appendChild(el("p", null, displayValue(remediation.summary)));
    card.appendChild(meter("Confidence", remediation.confidence_score));

    const steps = Array.isArray(remediation.recommended_steps) ? remediation.recommended_steps : [];
    card.appendChild(el("h4", null, "Steps to fix"));
    if (steps.length) {
        card.appendChild(bulletList(steps, "fd-steps"));
    } else {
        card.appendChild(el("p", "fd-empty", "No fix steps available."));
    }

    const practices = Array.isArray(remediation.best_practices) ? remediation.best_practices : [];
    if (practices.length) {
        card.appendChild(el("h4", null, "Best practices"));
        card.appendChild(bulletList(practices));
    }

    const references = Array.isArray(remediation.historical_references) ? remediation.historical_references : [];
    if (references.length) {
        card.appendChild(el("h4", null, "Based on historical resolutions"));
        card.appendChild(bulletList(references));
    }

    if (remediation.reasoning) {
        card.appendChild(el("p", "fd-muted", remediation.reasoning));
    }
    return card;
}

function displayFindings(analysis, reportId) {
    findingsResults.innerHTML = "";

    findingsResults.appendChild(buildFindingsHeader(analysis, reportId));

    const grid = el("div", "findings-grid");
    grid.appendChild(buildRootCauseCard(analysis.root_cause));
    grid.appendChild(buildDuplicatesCard(analysis.duplicates));
    grid.appendChild(buildRemediationCard(analysis.remediation));
    findingsResults.appendChild(grid);

    findingsResults.style.display = "block";
}

/* ---------- End of Structured Findings Display ---------- */

function displayAnalysis(analysis, reportId) {
    if (!analysis || typeof analysis !== "object") {
        throw new Error("The server did not return valid analysis data.");
    }

    analysisResults.style.display = "block";
    window.latestAgentAnalysis = analysis;
    console.log("DUPLICATE DEBUG:", analysis.duplicates);
    window.dispatchEvent(new CustomEvent("bugAnalysisUpdated", {
        detail: analysis
}));

    const triage = analysis.triage || {};
    const logs = analysis.log_analysis || {};

    const triageAvailable = Object.keys(triage).length > 0;
    const logsAvailable = Object.keys(logs).length > 0;

    const resolvedReportId =
        reportId ||
        analysis.report_id ||
        analysis.id ||
        "Not available";
    setText("reportId", resolvedReportId);

    // Triage Agent
    updateSeverity(getField(triage, ["severity", "bug_severity", "severity_level"]));
    setText("priority", getField(triage, ["priority", "bug_priority"]));
    setText("component", getField(triage, ["affected_component", "component", "affected_components"]));
    setText("triageReasoning", getField(triage, ["reasoning", "explanation", "classification_reasoning", "reason"]));
    setConfidence("triageConfidence", "triageConfidenceBar", getField(triage, ["confidence_score", "confidence", "confidence_percentage"]));

    // Log Analysis Agent
    setText("exceptionType", getField(logs, ["exception_type", "error_type", "exception", "exception_name"]));
    setText("errorMessage", getField(logs, ["error_message", "message", "error", "exception_message"]));
    setText("failureFile", getField(logs, ["failure_file", "file_name", "filename", "file"]));
    setText("failureMethod", getField(logs, ["failure_method", "method_name", "function_name", "function"]));
    setText("failureLine", getField(logs, ["failure_line", "line_number", "line"]));
    setText("failureClass", getField(logs, ["failure_class", "class_name", "class"]));
    setText("logReasoning", getField(logs, ["reasoning", "analysis_reasoning", "explanation", "reason"]));
    setConfidence("logConfidence", "logConfidenceBar", getField(logs, ["confidence_score", "confidence", "confidence_percentage"]));

    displayCodePath(logs);

    updateAgentStatus(".triage-card .completed", triageAvailable);
    updateAgentStatus(".log-card .completed", logsAvailable);

    // Milestone 3: root cause, duplicates and recommended fix
    displayFindings(analysis, resolvedReportId);

    const hasErrors = Array.isArray(analysis.errors) && analysis.errors.length > 0;
    const allAgentsAvailable =
        triageAvailable &&
        logsAvailable &&
        Boolean(analysis.duplicates) &&
        Boolean(analysis.root_cause) &&
        Boolean(analysis.remediation);

    const status = document.getElementById("resultsStatus");
    status.innerHTML = "";

    const dot = document.createElement("span");
    dot.className = "system-dot";

    const statusText = document.createElement("span");
    statusText.textContent = (allAgentsAvailable && !hasErrors)
        ? "Analysis complete"
        : "Partial analysis";

    status.append(dot, statusText);

    if (hasErrors) {
        formMessage.style.color = "#d97706";
        formMessage.textContent = "Report received. " + analysis.errors.join(" ");
    }

    analysisResults.scrollIntoView({ behavior: "smooth", block: "start" });
}

bugForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const title = document.getElementById("title").value.trim();
    const description = document.getElementById("description").value.trim();
    const file = fileInput.files[0];

    if (!title) {
        formMessage.textContent = "Please enter a bug title.";
        formMessage.style.color = "#dc2626";
        return;
    }

    if (!description && !file) {
        formMessage.textContent = "Please provide an issue description or upload a diagnostic log.";
        formMessage.style.color = "#dc2626";
        return;
    }

    if (file && file.size > 1024 * 1024) {
        formMessage.textContent = "File size must not exceed 1 MB.";
        formMessage.style.color = "#dc2626";
        return;
    }

    const formData = new FormData();
    formData.append("title", title);
    formData.append("description", description);
    if (file) {
        formData.append("file", file);
    }

    submitButton.disabled = true;
    submitButton.textContent = "Analyzing...";
    formMessage.style.color = "#5b4ee6";
    formMessage.textContent = "Running Triage, Log Analysis, Duplicate Detection, Root Cause and Remediation agents...";
    analysisResults.style.display = "none";
    findingsResults.style.display = "none";

    try {
        const response = await fetch("/submit", {
            method: "POST",
            body: formData
        });

        const rawText = await response.text();
        let result = {};
        try {
            result = rawText ? JSON.parse(rawText) : {};
        } catch {
            throw new Error(`Server returned an unexpected response (${response.status}).`);
        }

        if (!response.ok) {
            throw new Error(result.detail || `Bug submission failed (${response.status}).`);
        }

        if (!result.analysis) {
            throw new Error("The report was received, but no analysis was returned.");
        }

        reportCount++;
        totalReports.textContent = reportCount;

        const idDisplay = result.report_id || result.analysis.report_id || result.id;
        formMessage.style.color = "#0f9d6e";
        formMessage.textContent = idDisplay
            ? `Report diagnosed successfully. ID: ${idDisplay}`
            : "Report diagnosed successfully.";

        displayAnalysis(result.analysis, idDisplay);
        bugForm.reset();
        fileLabel.innerHTML = `<strong>Click to upload</strong> or drag and drop log file`;
        fileDropzone.classList.remove("has-file");

    } catch (error) {
        formMessage.style.color = "#dc2626";
        formMessage.textContent = error.message;
        console.error("Submission error:", error);
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Analyze bug report →";
    }
});

/* =====================================
   CLICKABLE AI AGENT RESULTS
===================================== */

(function () {

    const cards = document.querySelectorAll(".agent-card[data-agent]");
    const panel = document.getElementById("agentDetailPanel");
    const title = document.getElementById("agentDetailTitle");
    const status = document.getElementById("agentDetailStatus");
    const body = document.getElementById("agentDetailBody");

    if (!cards.length || !panel || !title || !status || !body) {
        return;
    }

    const agentNames = {
        triage: "Triage Agent",
        log_analysis: "Log Analysis Agent",
        duplicates: "Duplicate Detection Agent",
        root_cause: "Root Cause Analysis Agent",
        remediation: "Remediation Agent"
    };

    // Styling
    const style = document.createElement("style");

    style.textContent = `
        .agent-card-clickable {
            cursor: pointer;
            transition: 0.25s ease;
        }

        .agent-card-clickable:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 25px rgba(100,80,230,0.15);
        }

        .agent-card-clickable.selected-agent {
            border: 2px solid #7868ee;
            box-shadow: 0 0 15px rgba(120,104,238,0.2);
        }

        .agent-detail-panel {
            margin-top: 25px;
            padding: 25px;
            border: 1px solid rgba(120,104,238,0.3);
            border-radius: 16px;
            background: rgba(120,104,238,0.05);
        }

        .agent-detail-panel[hidden] {
            display: none;
        }

        .agent-detail-heading {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 15px;
            margin-bottom: 20px;
        }

        .agent-detail-body {
            line-height: 1.7;
            overflow-wrap: anywhere;
        }

        .agent-output-grid {
            display: grid;
            grid-template-columns: repeat(
                auto-fit,
                minmax(180px, 1fr)
            );
            gap: 15px;
            margin: 15px 0;
        }

        .agent-output-item {
            padding: 15px;
            border-radius: 10px;
            background: rgba(120,104,238,0.08);
        }

        .agent-output-item small {
            display: block;
            color: #89849d;
            margin-bottom: 5px;
        }

        .agent-output-section {
            margin-top: 20px;
        }

        .agent-output-section h4 {
            margin-bottom: 8px;
        }

        .agent-output-section p {
            white-space: pre-wrap;
        }
    `;

    document.head.appendChild(style);

    // Safely display values
    function addField(container, label, value) {

        if (value === null ||
            value === undefined ||
            value === "") return;

        const item = document.createElement("div");
        item.className = "agent-output-item";

        const heading = document.createElement("small");
        heading.textContent = label;

        const content = document.createElement("strong");

        content.textContent =
            typeof value === "object"
                ? JSON.stringify(value, null, 2)
                : String(value);

        item.append(heading, content);
        container.appendChild(item);
    }

    function addSection(container, heading, value) {

        if (value === null ||
            value === undefined ||
            value === "") return;

        const section = document.createElement("div");
        section.className = "agent-output-section";

        const h4 = document.createElement("h4");
        h4.textContent = heading;

        const p = document.createElement("p");

        p.textContent = Array.isArray(value)
            ? value.map(v => typeof v === "object"
                ? JSON.stringify(v)
                : String(v)).join("\n")
            : typeof value === "object"
                ? JSON.stringify(value, null, 2)
                : String(value);

        section.append(h4, p);
        container.appendChild(section);
    }

    function addList(container, heading, items) {

        if (!Array.isArray(items) || !items.length) return;

        const section = document.createElement("div");
        section.className = "agent-output-section";

        const h4 = document.createElement("h4");
        h4.textContent = heading;

        const list = document.createElement("ul");

        items.forEach(item => {
            const li = document.createElement("li");

            li.textContent = typeof item === "object"
                ? JSON.stringify(item)
                : String(item);

            list.appendChild(li);
        });

        section.append(h4, list);
        container.appendChild(section);
    }

    // Display selected agent result
    function showAgent(agentKey, card) {

        cards.forEach(c => {
            c.classList.toggle("selected-agent", c === card);
        });

        panel.hidden = false;

        title.textContent = agentNames[agentKey];

        body.replaceChildren();

        const analysis = window.latestAgentAnalysis;

        if (!analysis) {
            status.textContent = "Waiting for analysis";
            body.textContent =
                "Please submit a bug report first. Agent results will appear here.";
            panel.scrollIntoView({
                behavior: "smooth",
                block: "nearest"
            });
            return;
        }

        const data = analysis[agentKey];

        if (!data ||
            (typeof data === "object" &&
             !Array.isArray(data) &&
             Object.keys(data).length === 0)) {

            status.textContent = "No result returned";

            body.textContent =
                "The backend did not return a result for this agent.";

            return;
        }

        status.textContent = "Analysis result available";

        const grid = document.createElement("div");
        grid.className = "agent-output-grid";

        // AGENT 01: TRIAGE
        if (agentKey === "triage") {

            addField(grid, "Severity",
                data.severity || data.bug_severity);

            addField(grid, "Priority",
                data.priority || data.bug_priority);

            addField(grid, "Component",
                data.affected_component || data.component);

            addField(grid, "Confidence",
                data.confidence_score || data.confidence);

            body.appendChild(grid);

            addSection(body, "Reasoning",
                data.reasoning || data.explanation);

        }

        // AGENT 02: LOG ANALYSIS
        else if (agentKey === "log_analysis") {

            addField(grid, "Exception Type",
                data.exception_type || data.error_type);

            addField(grid, "Error Message",
                data.error_message || data.message);

            addField(grid, "Failure File",
                data.failure_file || data.filename);

            addField(grid, "Failure Method",
                data.failure_method || data.method_name);

            addField(grid, "Failure Line",
                data.failure_line || data.line_number);

            addField(grid, "Confidence",
                data.confidence_score || data.confidence);

            body.appendChild(grid);

            addSection(body, "Analysis Reasoning",
                data.reasoning || data.explanation);

            addSection(body, "Stack Trace",
                data.stack_trace || data.traceback ||
                data.probable_code_path);

        }

        // AGENT 03: DUPLICATE DETECTION
        else if (agentKey === "duplicates") {

            addField(grid, "Potential Duplicate",
                data.is_potential_duplicate === undefined
                    ? "Not available"
                    : data.is_potential_duplicate ? "Yes" : "No");

            addField(grid, "Matches Found",
                data.matches ? data.matches.length : 0);

            body.appendChild(grid);

            if (Array.isArray(data.matches)) {

                data.matches.forEach((match, index) => {

                    addSection(
                        body,
                        "Match " + (index + 1),
                        match.title
                    );

                    const matchGrid =
                        document.createElement("div");

                    matchGrid.className = "agent-output-grid";

                    addField(matchGrid, "Bug ID", match.bug_id);
                    addField(matchGrid, "Similarity",
                        match.similarity_score);
                    addField(matchGrid, "Component",
                        match.component);
                    addField(matchGrid, "Resolution",
                        match.resolution);

                    body.appendChild(matchGrid);

                });

            }

        }

        // AGENT 04: ROOT CAUSE
        else if (agentKey === "root_cause") {

            addField(grid, "Category", data.category);

            addField(grid, "Confidence",
                data.confidence_score);

            body.appendChild(grid);

            addSection(body, "Root Cause Hypothesis",
                data.hypothesis);

            addList(body, "Supporting Evidence",
                data.supporting_evidence);

            addSection(body, "Reasoning",
                data.reasoning);

        }

        // AGENT 05: REMEDIATION
        else if (agentKey === "remediation") {

            addField(grid, "Confidence",
                data.confidence_score);

            body.appendChild(grid);

            addSection(body, "Recommended Fix",
                data.summary);

            addList(body, "Steps to Fix",
                data.recommended_steps);

            addList(body, "Best Practices",
                data.best_practices);

            addList(body, "Historical References",
                data.historical_references);

            addSection(body, "Reasoning",
                data.reasoning);

        }

        if (!body.childElementCount) {
            body.textContent = JSON.stringify(data, null, 2);
        }

        panel.scrollIntoView({
            behavior: "smooth",
            block: "nearest"
        });
    }

    // Card click events
    cards.forEach(card => {

        card.addEventListener("click", () => {
            showAgent(card.dataset.agent, card);
        });

        card.addEventListener("keydown", event => {

            if (event.key === "Enter" ||
                event.key === " ") {

                event.preventDefault();

                showAgent(card.dataset.agent, card);
            }
        });

    });

})();
