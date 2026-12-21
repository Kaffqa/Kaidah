/* app.js: Kaidah UI controller. Zero em dashes, zero buzzwords, real backend data only. */
"use strict";

const API_BASE = "";

// --- State ---
let currentAuditResult = null;  // last /audit response
let currentClaim = null;        // raw claim object (JSON) OR a File object (CSV/PDF path)
let currentResume = "";         // resume text string OR a File object (PDF)
let currentClaimFile = null;    // raw File for CSV uploads (sent as multipart)
let currentResumeFile = null;   // raw File for PDF uploads (sent as multipart)
let activeFilter = "all";       // current filter tab
let activeCaseNum = null;       // which sample case button is highlighted

// --- DOM refs (grouped by section) ---

// Header (3 tabs)
const themeToggle     = document.getElementById("themeToggle");
const tabAudit        = document.getElementById("tab-audit");
const tabRules        = document.getElementById("tab-rules");
const tabPanduan      = document.getElementById("tab-panduan");
const rulesCountBadge = document.getElementById("rulesCountBadge");
const panelAudit      = document.getElementById("panel-audit");
const panelRules      = document.getElementById("panel-rules");
const panelPanduan    = document.getElementById("panel-panduan");

// Intake bar
const claimFileInput  = document.getElementById("claimFile");
const resumeFileInput = document.getElementById("resumeFile");
const claimFilename   = document.getElementById("claimFilename");
const resumeFilename  = document.getElementById("resumeFilename");
const btnAudit        = document.getElementById("btnAudit");

// States
const emptyState   = document.getElementById("emptyState");
const loadingState = document.getElementById("loadingState");
const loadingMsg   = document.getElementById("loadingMsg");
const errorBanner  = document.getElementById("errorBanner");
const errorMsg     = document.getElementById("errorMsg");

// Workbench
const workbench          = document.getElementById("workbench");
const snapshotDl         = document.getElementById("snapshotDl");
const piiCount           = document.getElementById("piiCount");
const piiTokenList       = document.getElementById("piiTokenList");
const piiMaskedPre       = document.getElementById("piiMaskedPre");

// Verdict strip
const verdictBadge    = document.getElementById("verdictBadge");
const verdictClaimId  = document.getElementById("verdictClaimId");
const verdictMode     = document.getElementById("verdictMode");
const verdictLatency  = document.getElementById("verdictLatency");
const verdictProgress = document.getElementById("verdictProgress");
const btnExport       = document.getElementById("btnExport");

// Filter bar counts
const fcAll     = document.getElementById("fc-all");
const fcHigh    = document.getElementById("fc-high");
const fcMed     = document.getElementById("fc-med");
const fcPending = document.getElementById("fc-pending");

const findingsContainer = document.getElementById("findingsContainer");
const rulesContainer    = document.getElementById("rulesContainer");

// Theme toggle
themeToggle.addEventListener("click", () => {
  const html = document.documentElement;
  const dark = html.getAttribute("data-theme") === "dark";
  html.setAttribute("data-theme", dark ? "light" : "dark");
  themeToggle.setAttribute("aria-pressed", String(!dark));
  themeToggle.querySelector(".theme-toggle-label").textContent = dark ? "Mode Gelap" : "Mode Terang";
});

// Tab navigation (3 tabs with ArrowLeft/ArrowRight)
const ALL_TABS = [tabAudit, tabRules, tabPanduan];
const ALL_PANELS = [panelAudit, panelRules, panelPanduan];

function switchTab(tabId) {
  ALL_TABS.forEach(btn => {
    const active = btn.id === tabId;
    btn.setAttribute("aria-selected", String(active));
    btn.classList.toggle("tab-btn--active", active);
  });
  ALL_PANELS.forEach(panel => {
    panel.hidden = panel.id !== "panel-" + tabId.replace("tab-", "");
  });
  if (tabId === "tab-rules") loadRulesPanel();
}

tabAudit.addEventListener("click",   () => switchTab("tab-audit"));
tabRules.addEventListener("click",   () => switchTab("tab-rules"));
tabPanduan.addEventListener("click", () => switchTab("tab-panduan"));

ALL_TABS.forEach((btn, i) => {
  btn.addEventListener("keydown", e => {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      const next = ALL_TABS[(i + 1) % ALL_TABS.length];
      next.click(); next.focus();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      const prev = ALL_TABS[(i - 1 + ALL_TABS.length) % ALL_TABS.length];
      prev.click(); prev.focus();
    }
  });
});

// Upload button keyboard activation (Space/Enter on label)
document.querySelectorAll(".upload-btn").forEach(label => {
  label.addEventListener("keydown", e => {
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      label.click();
    }
  });
});

// File input change handlers
claimFileInput.addEventListener("change", async () => {
  const file = claimFileInput.files[0];
  if (!file) return;
  claimFilename.textContent = file.name;
  clearError();
  clearActiveCaseButtons();

  if (file.name.toLowerCase().endsWith(".csv")) {
    // CSV: keep the raw File; backend parses it via multipart.
    currentClaimFile = file;
    currentClaim = null; // cleared; multipart path will be used
  } else {
    // JSON: parse client-side as before.
    currentClaimFile = null;
    try {
      currentClaim = JSON.parse(await file.text());
    } catch {
      showError("File klaim tidak dapat dibaca sebagai JSON. Pastikan format file sudah benar.");
      currentClaim = null;
      claimFilename.textContent = "Belum dipilih";
    }
  }
});

resumeFileInput.addEventListener("change", () => {
  const file = resumeFileInput.files[0];
  if (!file) return;
  resumeFilename.textContent = file.name;

  if (file.name.toLowerCase().endsWith(".pdf")) {
    // PDF: keep the raw File; backend extracts text via multipart.
    currentResumeFile = file;
    currentResume = "";
  } else {
    // TXT: read client-side as before.
    currentResumeFile = null;
    file.text().then(t => { currentResume = t; });
  }
});

// Sample case loaders
document.querySelectorAll(".btn-case").forEach(btn => {
  btn.addEventListener("click", async () => {
    const n = btn.dataset.case;
    setLoadingState(true, `Memuat Kasus ${n}...`);
    clearError();
    try {
      const res = await fetch(`${API_BASE}/samples`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const slugMap = { "1": "case_01_clean", "2": "case_02_deterministic_high", "3": "case_03_evidence_gap" };
      const sample = data.samples.find(s => s.id === slugMap[n]);
      if (!sample) throw new Error("Kasus tidak ditemukan di server.");
      currentClaim = sample.claim;
      currentResume = sample.resume_text || "";
      currentClaimFile = null;
      currentResumeFile = null;
      claimFilename.textContent = `Kasus ${n} (sintetis)`;
      resumeFilename.textContent = `Resume ${n} (sintetis)`;
      setActiveCaseButton(n);
      setLoadingState(false);
      await runAudit(currentClaim, currentResume);
    } catch (err) {
      setLoadingState(false);
      showError(`Gagal memuat kasus sintetis: ${err.message}`);
    }
  });
});

function setActiveCaseButton(n) {
  activeCaseNum = n;
  document.querySelectorAll(".btn-case").forEach(b => {
    const active = b.dataset.case === String(n);
    b.setAttribute("aria-pressed", String(active));
  });
}

function clearActiveCaseButtons() {
  activeCaseNum = null;
  document.querySelectorAll(".btn-case").forEach(b => b.setAttribute("aria-pressed", "false"));
}

// Main audit button
btnAudit.addEventListener("click", async () => {
  clearError();
  const hasClaim = currentClaim !== null || currentClaimFile !== null;
  if (!hasClaim) {
    showError("Belum ada file klaim. Unggah JSON/CSV klaim atau pilih kasus sintetis.");
    return;
  }
  await runAudit(currentClaim, currentResume);
});

// Core audit flow
async function runAudit(claim, resumeText) {
  setLoadingState(true, "Menyamarkan PII lokal dan menjalankan 5 kategori aturan...");
  hideWorkbench();

  try {
    setTimeout(() => {
      if (!loadingState.hidden) {
        loadingMsg.textContent = "Meminta ekstraksi bukti ke Langflow (atau mode deterministik lokal)...";
      }
    }, 700);

    let res;

    if (currentClaimFile !== null || currentResumeFile !== null) {
      // Multipart path: CSV claim or PDF resume present.
      const fd = new FormData();
      if (currentClaimFile) {
        fd.append("claim_file", currentClaimFile, currentClaimFile.name);
      } else {
        // JSON claim as a form field.
        fd.append("claim_json", JSON.stringify(claim));
      }
      if (currentResumeFile) {
        fd.append("resume_file", currentResumeFile, currentResumeFile.name);
      } else if (resumeText) {
        fd.append("resume_text", resumeText);
      }
      res = await fetch(`${API_BASE}/audit`, { method: "POST", body: fd });
    } else {
      // JSON body path (sample cases and JSON file uploads).
      const body = JSON.stringify({ claim, resume_text: resumeText || "" });
      res = await fetch(`${API_BASE}/audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body,
      });
    }

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP ${res.status}`);
    }

    const result = await res.json();
    currentAuditResult = result;
    setLoadingState(false);
    renderWorkbench(result);
  } catch (err) {
    setLoadingState(false);
    showError(`Audit gagal: ${err.message}. Pastikan server backend berjalan.`);
  }
}

// Render workbench
function renderWorkbench(result) {
  emptyState.hidden = true;
  workbench.hidden = false;

  renderClaimSnapshot(result);
  renderPiiPanel(result);
  renderVerdictStrip(result);
  renderFilterBar(result.findings || []);
  renderFindings(result.findings || []);
}

// --- Left column: claim snapshot ---
function renderClaimSnapshot(result) {
  const s = result.sanitized_claim_summary || {};
  snapshotDl.innerHTML = "";

  function row(label, valueEl) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    if (typeof valueEl === "string") {
      dd.textContent = valueEl || "-";
    } else {
      dd.appendChild(valueEl);
    }
    snapshotDl.appendChild(dt);
    snapshotDl.appendChild(dd);
  }

  function hairline() {
    const hr = document.createElement("div");
    hr.className = "hairline-row";
    snapshotDl.appendChild(hr);
  }

  function codeTags(arr) {
    const wrap = document.createElement("span");
    if (!arr || arr.length === 0) {
      wrap.textContent = "-";
      return wrap;
    }
    arr.forEach(code => {
      const tag = document.createElement("span");
      tag.className = "code-tag";
      tag.textContent = code;
      wrap.appendChild(tag);
    });
    return wrap;
  }

  const ageGender = [s.age_years != null ? `${s.age_years} thn` : null, s.gender].filter(Boolean).join(" / ") || "-";
  row("Usia/Jenis Kelamin", ageGender);
  row("Jenis Kunjungan", s.encounter_type || "-");

  // LOS calculation
  if (s.admission_date && s.discharge_date) {
    const los = Math.round((new Date(s.discharge_date) - new Date(s.admission_date)) / 86400000);
    row("MRS", s.admission_date);
    row("KRS", s.discharge_date);
    row("LOS", `${los} hari`);
  } else {
    row("MRS", s.admission_date || "-");
    row("KRS", s.discharge_date || "-");
  }

  if (s.previous_discharge_date) {
    row("KRS Sebelumnya", s.previous_discharge_date);
  }

  hairline();
  row("ICD-10 Utama", s.primary_icd10 ? (() => { const t = document.createElement("span"); t.className = "code-tag"; t.textContent = s.primary_icd10; return t; })() : "-");

  if (s.secondary_icd10 && s.secondary_icd10.length > 0) {
    row("ICD-10 Sekunder", codeTags(s.secondary_icd10));
  }
  if (s.procedures_icd9 && s.procedures_icd9.length > 0) {
    row("ICD-9-CM", codeTags(s.procedures_icd9));
  }

  hairline();
  if (s.attachments && s.attachments.length > 0) {
    row("Lampiran", codeTags(s.attachments));
  } else {
    row("Lampiran", "-");
  }

  // Claim ID header
  const idH = document.createElement("dt");
  idH.textContent = "Claim ID";
  idH.style.cssText = "order:-1;";
  const idV = document.createElement("dd");
  idV.className = "mono";
  idV.textContent = result.claim_id || "-";
  snapshotDl.prepend(idV);
  snapshotDl.prepend(idH);
}

// --- Left column: PII panel ---
function renderPiiPanel(result) {
  const count = result.pii_scrubbed_count || 0;
  const types = result.pii_types_masked || [];

  piiCount.textContent = count;

  piiTokenList.innerHTML = types.length
    ? types.map(t => `<li>${escHtml(t)}</li>`).join("")
    : "<li>Tidak ada</li>";

  const preview = result.masked_text_preview || "";
  // Highlight [TOKEN_N] patterns inside the preview text.
  piiMaskedPre.innerHTML = preview
    ? highlightTokens(escHtml(preview)) + (preview.length >= 300 ? "\n... (dipotong)" : "")
    : "(Tidak ada teks resume)";
}

function highlightTokens(html) {
  // Wrap [XXX_N] tokens in a highlight span.
  return html.replace(/(\[(?:NAME|NIK|BPJS|MRN|PHONE|ADDRESS)_\d+\])/g,
    '<span class="pii-token-highlight">$1</span>');
}

// --- Right column: verdict strip ---
function renderVerdictStrip(result) {
  const risk = result.overall_risk || "LOW";
  const riskMap = {
    HIGH:   { label: "Risiko Tinggi Pending", cls: "verdict-badge--high" },
    MEDIUM: { label: "Perlu Review",          cls: "verdict-badge--medium" },
    LOW:    { label: "Bersih",               cls: "verdict-badge--low" },
  };
  const info = riskMap[risk] || riskMap.LOW;
  verdictBadge.textContent = info.label;
  verdictBadge.className = `verdict-badge ${info.cls}`;

  verdictClaimId.textContent = result.claim_id || "";

  const isLive = result.analysis_mode === "langflow_live";
  verdictMode.textContent  = isLive ? "Langflow Live" : "Mode Deterministik Lokal";
  verdictMode.title = isLive
    ? "Langflow berhasil dipanggil untuk ekstraksi bukti klinis."
    : "Langflow tidak tersedia; hanya aturan deterministik yang dijalankan.";

  // Real latency from backend elapsed_ms field.
  const ms = result.elapsed_ms;
  verdictLatency.textContent = ms != null ? `${(ms / 1000).toFixed(2)} dtk` : "";

  updateProgressBadge(result.findings || []);
}

function updateProgressBadge(findings) {
  const decided = findings.filter(f =>
    f.coder_decision === "APPROVED" || f.coder_decision === "REJECTED"
  ).length;
  verdictProgress.textContent = `${decided} / ${findings.length} temuan diputuskan`;
}

// --- Filter bar ---
function renderFilterBar(findings) {
  const high    = findings.filter(f => f.severity === "HIGH").length;
  const med     = findings.filter(f => f.severity === "MEDIUM").length;
  const pending = findings.filter(f =>
    f.coder_decision !== "APPROVED" && f.coder_decision !== "REJECTED"
  ).length;

  fcAll.textContent     = findings.length;
  fcHigh.textContent    = high;
  fcMed.textContent     = med;
  fcPending.textContent = pending;

  // Reset to "all" filter on each new audit.
  setFilter("all");
}

document.querySelectorAll(".btn-filter").forEach(btn => {
  btn.addEventListener("click", () => setFilter(btn.dataset.filter));
  btn.addEventListener("keydown", e => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); btn.click(); }
  });
});

function setFilter(filter) {
  activeFilter = filter;
  document.querySelectorAll(".btn-filter").forEach(btn => {
    const active = btn.dataset.filter === filter;
    btn.classList.toggle("btn-filter--active", active);
    btn.setAttribute("aria-pressed", String(active));
  });
  applyFilter();
}

function applyFilter() {
  const cards = findingsContainer.querySelectorAll(".finding-card");
  cards.forEach(card => {
    const sev = card.dataset.severity || "";
    const dec = card.dataset.decision || "PENDING_REVIEW";
    let show = true;
    if (activeFilter === "HIGH")   show = sev === "HIGH";
    else if (activeFilter === "MEDIUM") show = sev === "MEDIUM";
    else if (activeFilter === "pending") show = dec !== "APPROVED" && dec !== "REJECTED";
    card.hidden = !show;
  });
}

// --- Findings ---
function renderFindings(findings) {
  findingsContainer.innerHTML = "";

  if (findings.length === 0) {
    const notice = document.createElement("div");
    notice.className = "findings-empty";
    notice.textContent = "Tidak ada temuan. Klaim tampak bersih berdasarkan aturan yang aktif.";
    findingsContainer.appendChild(notice);
    return;
  }

  findings.forEach((f, idx) => {
    findingsContainer.appendChild(buildFindingCard(f, idx));
  });

  applyFilter();
}

function buildFindingCard(f, idx) {
  const sev = f.severity || "LOW";
  const isRaC = f.rule_id && f.rule_id.startsWith("BA-") &&
                (f.source_type !== "AI_EXTRACTED");
  const isAI  = f.source_type === "AI_EXTRACTED";

  const card = document.createElement("article");
  card.className = `finding-card finding-card--${sev.toLowerCase()}`;
  card.dataset.severity = sev;
  card.dataset.decision = f.coder_decision || "PENDING_REVIEW";
  card.setAttribute("aria-label", `Temuan ${idx + 1}: ${f.rule_id || ""}`);

  // Source label markup
  let sourceLabelHtml = "";
  if (isRaC) {
    sourceLabelHtml = `<span class="source-label source-label--rac">Rule-as-Code: needs_review</span>`;
  } else if (isAI) {
    sourceLabelHtml = `<span class="source-label source-label--ai">Ekstraksi Langflow</span>`;
  }

  // DPJP block
  const dpjpId = `dpjq-${idx}`;
  const dpjpHtml = f.dpjp_query
    ? `<div class="dpjp-block">
        <p class="dpjp-label">Draf Pertanyaan DPJP (untuk ditinjau koder)</p>
        <p class="dpjp-text" id="${dpjpId}">${escHtml(f.dpjp_query)}</p>
        <button type="button" class="btn-copy" data-dpjq-id="${dpjpId}" aria-label="Salin pertanyaan DPJP">Salin Pertanyaan</button>
      </div>`
    : "";

  // Format evidence_quote: strip Python list bracket syntax if present (e.g. from raw repr).
  const rawQuote = f.evidence_quote || "";
  const cleanQuote = rawQuote.replace(/^\[['"]|['"]\]$/g, "").replace(/['"]\s*,\s*['"]/g, " | ");

  card.innerHTML = `
    <div class="finding-header">
      <span class="severity-badge severity-badge--${sev}">${escHtml(sev)}</span>
      <span class="rule-stamp mono">[${escHtml(f.rule_id || "")}]</span>
      ${sourceLabelHtml}
    </div>
    <p class="finding-message">${escHtml(f.message || "")}</p>
    <p class="finding-ref">${escHtml(f.source_ref || "")}</p>
    ${cleanQuote ? `<div class="evidence-quote">${escHtml(cleanQuote)}</div>` : ""}
    ${f.recommended_action ? `<p class="recommended-action">${escHtml(f.recommended_action)}</p>` : ""}
    ${dpjpHtml}
    <div class="decision-controls" id="dc-${idx}">
      <button type="button" class="btn-approve" data-idx="${idx}"
              aria-pressed="false" aria-label="Setujui temuan ${idx + 1}">Approve</button>
      <button type="button" class="btn-reject"  data-idx="${idx}"
              aria-pressed="false" aria-label="Tolak temuan ${idx + 1}">Reject</button>
      <input type="text" class="note-input" placeholder="Catatan koder..." data-idx="${idx}"
             aria-label="Catatan koder untuk temuan ini">
      <span class="decision-status" id="dec-status-${idx}">Menunggu keputusan</span>
    </div>
  `;

  // Copy button
  const copyBtn = card.querySelector(".btn-copy");
  if (copyBtn) {
    copyBtn.addEventListener("click", () => {
      const targetEl = document.getElementById(copyBtn.dataset.dpjqId);
      if (!targetEl) return;
      navigator.clipboard.writeText(targetEl.textContent).then(() => {
        copyBtn.textContent = "Tersalin";
        setTimeout(() => { copyBtn.textContent = "Salin Pertanyaan"; }, 2000);
      }).catch(() => { copyBtn.textContent = "Gagal menyalin"; });
    });
  }

  // Approve / Reject
  const approveBtn  = card.querySelector(".btn-approve");
  const rejectBtn   = card.querySelector(".btn-reject");
  const noteInput   = card.querySelector(".note-input");
  const statusEl    = card.querySelector(`#dec-status-${idx}`);

  function setDecision(decision) {
    if (!currentAuditResult?.findings?.[idx]) return;
    currentAuditResult.findings[idx].coder_decision = decision;
    currentAuditResult.findings[idx].coder_note     = noteInput.value;

    approveBtn.classList.toggle("active", decision === "APPROVED");
    approveBtn.setAttribute("aria-pressed", String(decision === "APPROVED"));
    rejectBtn.classList.toggle("active", decision === "REJECTED");
    rejectBtn.setAttribute("aria-pressed", String(decision === "REJECTED"));

    statusEl.textContent = decision === "APPROVED" ? "Disetujui" : "Ditolak";

    // Update card data-decision for filter and progress badge.
    card.dataset.decision = decision;
    applyFilter();
    updateProgressBadge(currentAuditResult.findings);

    // Keep filter-count badge for pending up to date.
    const pendingCount = currentAuditResult.findings.filter(
      fi => fi.coder_decision !== "APPROVED" && fi.coder_decision !== "REJECTED"
    ).length;
    fcPending.textContent = pendingCount;
  }

  approveBtn.addEventListener("click", () => setDecision("APPROVED"));
  rejectBtn.addEventListener("click",  () => setDecision("REJECTED"));
  noteInput.addEventListener("change", () => {
    if (currentAuditResult?.findings?.[idx]) {
      currentAuditResult.findings[idx].coder_note = noteInput.value;
    }
  });

  return card;
}

// Export
btnExport.addEventListener("click", () => {
  if (!currentAuditResult) return;
  const blob = new Blob([JSON.stringify(currentAuditResult, null, 2)], { type: "application/json" });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement("a");
  a.href     = url;
  a.download = `audit_${currentAuditResult.claim_id || "export"}.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
});

// Rules panel
async function loadRulesPanel() {
  if (rulesContainer.dataset.loaded) return;
  try {
    const res = await fetch(`${API_BASE}/rules`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderRules(data.rules || []);
    rulesContainer.dataset.loaded = "1";

    // Update tab badge with count.
    rulesCountBadge.textContent = data.rules.length;
    rulesCountBadge.hidden = false;
  } catch (err) {
    rulesContainer.innerHTML = `<p class="error-banner">Gagal memuat daftar aturan: ${escHtml(err.message)}. Pastikan server backend berjalan.</p>`;
  }
}

function renderRules(rules) {
  if (rules.length === 0) {
    rulesContainer.innerHTML = "<p class='loading-inline'>Tidak ada aturan yang dimuat.</p>";
    return;
  }
  const rows = rules.map(r => {
    const isNeeds  = r.review_status === "needs_review";
    const cls      = isNeeds ? "review-needs" : "review-approved";
    const label    = isNeeds ? "needs_review" : "approved";
    const sourceLabel = isNeeds
      ? `<span class="source-label source-label--rac" style="display:inline-block">Rule-as-Code</span>`
      : "";
    return `<tr>
      <td><span class="mono">${escHtml(r.rule_id || "")}</span></td>
      <td>${escHtml(r.category || "")}</td>
      <td>${escHtml(r.source_type || "")}</td>
      <td>${escHtml(r.source_ref || "")} ${r.regulation_ref && r.regulation_ref !== r.source_ref ? escHtml(r.regulation_ref) : ""}</td>
      <td><span class="mono ${cls}">${escHtml(label)}</span>${sourceLabel}</td>
    </tr>`;
  }).join("");

  rulesContainer.innerHTML = `
    <table class="rules-table" aria-label="Daftar aturan aktif">
      <thead>
        <tr>
          <th>Rule ID</th>
          <th>Kategori</th>
          <th>Sumber</th>
          <th>Referensi Regulasi</th>
          <th>Status Review</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

// UI helpers
function setLoadingState(active, msg) {
  loadingState.hidden = !active;
  if (msg) loadingMsg.textContent = msg;
  btnAudit.disabled = active;
  document.querySelectorAll(".btn-case").forEach(b => { b.disabled = active; });
}

function hideWorkbench() {
  workbench.hidden  = true;
  emptyState.hidden = true;
}

function showError(msg) {
  errorMsg.textContent  = msg;
  errorBanner.hidden    = false;
}

function clearError() {
  errorBanner.hidden   = true;
  errorMsg.textContent = "";
}

function escHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
