# PRD: Kaidah
**Privacy-First BPJS Claim Pre-Audit & Living Rule-as-Code System**

| Field | Value |
|---|---|
| Product Name | **Kaidah** (from Indonesian *kaidah koding*, referencing official ICD-10/ICD-9-CM and Kemenkes/BPJS coding rules) |
| Hackathon Theme | Healthcare & Wellbeing |
| Document Version | 1.1 (English Baseline, Hackathon MVP) |
| Date | December 21, 2026 |
| Primary Users | Casemix teams and medical coders at Type C/D private hospitals in Indonesia |
| Tech Stack | Python (`FastAPI`, `pytest`), lightweight web UI (`HTML`, `CSS`, `JavaScript`), **IBM Langflow** (MCP Server and RAG), **IBM Bob** (MCP Client and rule-code builder) |
| Demo Data Policy | 100% synthetic data only (no real patient records) |

---

## 1. Product Summary

**Kaidah** is a pre-submission audit layer that helps **casemix teams and medical coders at Type C/D private hospitals** check the completeness and consistency of BPJS Kesehatan claim packages **before** submission to E-Klaim or VEDIKA.

Rather than relying on a general-purpose LLM to evaluate claims, Kaidah splits the workflow between work that must stay deterministic and work that genuinely needs language extraction:

- **Deterministic Engineering (~70%):** Local PII de-identification, ICD-10/ICD-9-CM lookup and *includes/excludes* checks, age/gender/length-of-stay validation, repeat-visit detection (`< 7 days`), mandatory attachment checklists, and a coder review audit trail.
- **Targeted AI (~30%, IBM Langflow + IBM Bob):** Structured clinical evidence extraction from free-text discharge summaries (including Indonesian clinical abbreviations) with exact sentence citations, plus a **Living Rule-as-Code** pipeline that converts new Kemenkes/BPJS *Berita Acara* PDF excerpts into tested Python rule modules.

Kaidah never alters diagnosis or procedure codes automatically. Every finding links to an explicit rule reference or clinical quote and requires a human decision (*approve*, *reject*, or note).

---

## 2. Problem, Evidence, and Competitive Position

### 2.1 Operational Context and Pain Points
- According to **ARSSI and BPJS Kesehatan reports (2025 to 2026)**, national pending claim rates sit around **2.5% to 4%**, while **initial verification pending rates at private hospitals** can reach **15% to 20%**.
- Pending claims stall hospital cash flow. Even after the Indonesian government injected **Rp20 trillion** in APBN liquidity support (October to November 2026), BPJS stated that pending claims remain the hospital's responsibility to fix.
- Primary pending triggers documented by DJSN and BPJS include:
  1. Mismatches between diagnosis/procedure codes (**ICD-10 / ICD-9-CM**) and the medical record.
  2. Incomplete or inconsistent clinical documentation and missing supporting attachments.
  3. Unconfirmed repeat visits (*readmission* checks).
  4. Delayed adoption of rule updates from **Berita Acara Kesepakatan Bersama Kemenkes/BPJS** and readiness gaps for the transition from **INA-CBGs to iDRG**.
- Manual pre-audits by small casemix teams typically inspect only a sample of claims before locking submission files.

### 2.2 Position Relative to Existing Solutions
Claim audit tools already exist in Indonesia. Kaidah does not claim the market is empty:
- **VEDIKA** operates on the BPJS Kesehatan verification side.
- **MedMinutes (BPJScan / Claim Manager AI)** offers standalone SaaS claim audits over E-Klaim exports.
- **ZiCare** targets upstream EMR consistency integrated with SATUSEHAT/FHIR.

**Where Kaidah differentiates:**
1. **Privacy-first local boundary (UU PDP No. 27/2022 and Permenkes No. 24/2022):** Personally identifiable fields are scrubbed locally before any text reaches an LLM or Langflow endpoint.
2. **Living Rule-as-Code maintenance:** When a new regulation PDF arrives, **Langflow (RAG)** extracts a structured JSON rule specification and **IBM Bob** (connected via MCP) compiles it into a Python rule function with `pytest` unit tests. Rules stay versioned and auditable instead of buried inside static prompts.
3. **Zero SIMRS lock-in and evidence links:** Works on exported claim files (`.json`/`.csv`) plus discharge summary PDFs/text. Every flag cites the rule ID, regulatory reference, exact quote, and a draft clarification question for the attending physician (DPJP).

---

## 3. Target Users

### Primary User: Casemix Coder (Type C/D Private Hospital)
- Processes high daily claim volumes with limited IT budget and a standard/local SIMRS.
- Needs a fast answer to three questions per claim: *Which claims risk pending? Why (rule and evidence quote)? What specific action fixes it?*
- Cannot accept silent or black-box code changes; every decision must remain defensible during internal SPI or BPJS audits.

### Secondary User: Hospital IT / Regulation Maintainer
- Maintains validation logic whenever Kemenkes and BPJS issue updated coding agreements (*Berita Acara*).
- Wants rule changes delivered as readable, unit-tested code ready for human review before activation.

---

## 4. Non-Goals (Out of Scope for MVP)

To stay focused, safe, and honest during judging, the MVP explicitly does **not**:
1. Process real patient data (synthetic fixtures only).
2. Edit or submit ICD-10/ICD-9-CM codes autonomously without human confirmation.
3. Replace official Kemenkes **INA-CBGs / iDRG** grouper software or tariff calculation.
4. Integrate directly into production SIMRS, V-Claim, or SATUSEHAT APIs.
5. Provide clinical diagnosis or override DPJP judgment.

---

## 5. MVP Feature Scope

| ID | Feature | Mode | Acceptance Criteria |
|---|---|---|---|
| **F1** | **Hybrid Claim Intake** | Deterministic | Accepts 1 structured claim file (`JSON` or `CSV` mirroring E-Klaim export fields) plus 1 synthetic discharge summary (`PDF` or `.txt`). |
| **F2** | **Local PII De-Identifier** | Deterministic | Masks `patient_name`, `nik`, `bpjs_number`, `medical_record_no`, `phone`, and `address` locally into tokens (`[NAME_1]`, `[NIK_1]`, etc.) before outbound AI calls. Displays a before/after preview and scrubbed count. |
| **F3** | **Deterministic Pre-Audit Engine (5 Core Categories)** | Deterministic | Evaluates:<br>1. ICD-10/ICD-9-CM validity and *includes/excludes* conflicts<br>2. Age, gender, and length-of-stay (LOS) consistency<br>3. Repeat-visit / readmission check (`< 7 days`)<br>4. Resume-to-code evidence check (consumes F4 output)<br>5. Mandatory attachment checklist per *Berita Acara* rules |
| **F4** | **Clinical Evidence Extractor** | AI (Langflow) | Reads scrubbed clinical notes (including Indonesian abbreviations such as `obs febris`, `susp. BP`, `DM tipe 2 + HT`) and returns structured facts, verbatim sentence quotes, and a status (`supported`, `insufficient`, or `contradicted`). |
| **F5** | **Living Rule-as-Code Pipeline** | AI (Langflow + Bob via MCP) | Ingests a regulation PDF excerpt into Langflow RAG, exposes structured rule specs over MCP, and lets **IBM Bob** generate `backend/rules/ba_*.py` plus `tests/test_ba_*.py`. Rules stay marked `needs_review` until tests pass and a human approves. |
| **F6** | **Coder Review Dashboard** | Web UI | Shows claim status (`Clean`, `Needs Review`, `High Pending Risk`), finding details with severity, rule reference, evidence quote, coder decision buttons (`Approve`, `Reject`, note input), and `JSON`/`HTML` report export. |
| **F7** | **DPJP Clarification Draft** | AI (Langflow) | For `insufficient` clinical documentation findings, generates a brief, neutral clarification question addressed to the DPJP without inventing clinical facts. |

---

## 6. Architecture and IBM Langflow / IBM Bob Integration

### 6.1 System Flow

```mermaid
flowchart LR
    U["Casemix Coder (Web UI)"] --> API["FastAPI Backend (Local)"]
    API --> PII["Local PII De-Identifier"]
    PII --> RE["Deterministic Rule Engine (Python + pytest)"]
    PII -- "Anonymized text only" --> LF["IBM Langflow (MCP Server + RAG)"]
    BA["Berita Acara PDF Excerpt"] --> LF
    LF -- "MCP tools: rule spec & evidence JSON" --> BOB["IBM Bob (MCP Client + Builder)"]
    BOB -- "Generated Python rules + pytest" --> RE
    RE --> API
    LF -- "DPJP query draft" --> API
    API --> OUT["Review Dashboard (Approve/Reject + Export)"]
```

### 6.2 Component Responsibilities and Data Flow

| Component | Role | Input | Output |
|---|---|---|---|
| **Local PII De-Identifier** | Enforces local privacy boundary prior to AI calls | Raw synthetic claim JSON/CSV + resume text/PDF | Anonymized JSON/text + count of masked items |
| **IBM Langflow (MCP Server)** | Runs RAG over regulation PDFs and extracts clinical evidence; exposes workflows via MCP (`lfx-mcp`) | (1) Anonymized discharge summary<br>(2) Regulation PDF excerpt<br>(3) Insufficient-evidence finding | (1) Clinical evidence JSON with verbatim quotes<br>(2) Rule specification JSON with source citation<br>(3) Neutral DPJP question draft |
| **IBM Bob (MCP Client)** | Connects to Langflow via MCP (`Settings -> Langflow MCP Client -> Bob (IBM)`) to turn rule specs into tested code and verify schema/PII hygiene | Rule spec JSON from Langflow MCP tool | (1) `backend/rules/ba_*.py`<br>(2) `tests/test_ba_*.py`<br>(3) `pytest` run report and review summary |
| **Deterministic Rule Engine** | Single authority for objective pass/fail rule checks | Anonymized claim JSON + clinical evidence JSON + active Python rule modules | Structured findings list with `rule_id`, `severity`, `source_type`, `source_ref`, `evidence_quote`, and `coder_decision` |

---

## 7. Data Contracts

Detailed example payloads live in `CONTEXT.md`. Core schemas:
- **Claim Input (`claim_sample.json`):** `claim_id`, `patient_pseudo_id`, PII fields (`patient_name`, `nik`, `bpjs_number`, `medical_record_no`, `phone`, `address`), demographics (`age_years`, `gender`), encounter dates (`admission_date`, `discharge_date`, `previous_discharge_date`), codes (`primary_icd10`, `secondary_icd10`, `procedures_icd9`), and `attachments`.
- **Audit Output (`audit_finding.json`):** `claim_id`, `overall_risk` (`LOW` | `MEDIUM` | `HIGH`), `pii_scrubbed_count`, `analysis_mode` (`langflow_live` | `deterministic_fallback`), and `findings[]` containing `rule_id`, `category`, `severity`, `source_type` (`DETERMINISTIC` | `AI_EXTRACTED`), `message`, `source_ref`, `evidence_quote`, `recommended_action`, `dpjp_query`, and `coder_decision`.
- **Rule Spec (`rule_spec.json`):** `rule_id`, `title`, `regulation_ref`, `page_quote`, `applies_to`, `condition_summary`, `required_attachments`, `severity`, and `review_status`.

---

## 8. Demo Scenarios (Synthetic Dataset)

1. **Case 1 (`LOW` / Clean):** Valid ICD codes, consistent age/gender/LOS, no recent readmission, required attachments present, discharge summary supports diagnosis.
2. **Case 2 (`HIGH` / Deterministic Failures):** Includes an *excludes* or demographic mismatch, a repeat visit (`3 days` since prior discharge, `< 7 days`), and a missing mandatory attachment.
3. **Case 3 (`MEDIUM/HIGH` / Evidence Gap + Live Rule-as-Code):** Discharge note lacks supporting lab/imaging detail for the coded diagnosis (Langflow returns verbatim quote + DPJP clarification draft). Then IBM Bob calls Langflow MCP (`Kaidah_Regulation_RAG`) to generate a new rule module and passing `pytest` suite from a PDF regulation excerpt.

---

## 9. Target Folder Structure (`d:\IBM\Kaidah`)

```text
d:\IBM\Kaidah\
├── PRD.md
├── AGENTS.md
├── CONTEXT.md
├── DESIGN.md
├── .bob/
│   └── mcp.json                  # Local only, gitignored if containing API keys
├── .env.example
├── backend/
│   ├── main.py                   # FastAPI: /health, /audit, /rules, /export
│   ├── pii_scrubber.py           # Local PII masking before any AI call
│   ├── rule_engine.py            # Runs deterministic + approved rules
│   ├── langflow_client.py        # Calls Langflow API with graceful fallback
│   ├── rules/                    # Rule modules (static + Bob-generated)
│   └── data/                     # Mini ICD lookup tables + 3 synthetic cases + PDF excerpt
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── langflow/                     # Exported Langflow JSON flows (NO API keys)
├── tests/                        # pytest suites for PII scrubber & rules
└── docs/                         # Screenshots (01..04) & pitch deck notes
```

---

## 10. Evaluation Targets (MVP Benchmarks, Not Yet Measured)

These are **engineering targets** to measure during testing, not claimed live results:

| Metric | Target | Measurement Method |
|---|---|---|
| Pre-audit latency per claim | `< 15 s` (online Langflow) / `< 1 s` (deterministic fallback) | Backend elapsed timer |
| Local PII masking on test fixtures | `100%` of seeded patterns (`NIK`, `BPJS`, `RM`, phone, structured name/address) | `pytest` PII scrubber suite |
| Deterministic rule accuracy on synthetic fixtures | `100%` pass rate across positive and negative cases | `pytest` rule suite |
| Explainability coverage | `100%` of findings include `rule_id`, `source_ref`, and `evidence_quote` | Schema assertion test |
| Rule addition workflow (PDF excerpt to tested rule) | `< 10 min` via Langflow MCP to IBM Bob + `pytest` | Timed hackathon demo run |
| User validation *(optional before semifinal)* | `2 to 3` interviews with medical coding/RMIK students or hospital admins | Interview notes in `docs/` |

---

## 11. Risks, Mitigations, and Honest Limitations

- **LLM hallucination on clinical notes:** Require verbatim quote extraction; never allow automatic code edits.
- **Patient privacy leakage:** Synthetic data only in demo; mandatory local PII scrubbing prior to outbound calls.
- **Misinterpreted regulation updates:** Generated Python rules default to `needs_review` and must pass `pytest` plus human inspection.
- **LLM latency or quota limits during live demo:** Deterministic rules operate offline in `< 1 s` with an explicit UI indicator when Langflow is unavailable (`deterministic_fallback`).
- **Scope boundary:** The MVP covers a curated subset of ICD codes and sample regulation excerpts to prove architecture viability, not all 14,000+ ICD codes or official Kemenkes grouping tariffs.

---

## 12. Scalability Roadmap

1. **Phase 1 (Hackathon MVP):** 5 core rule categories, 3 synthetic cases, local web UI, Langflow MCP to IBM Bob rule-generation flow.
2. **Phase 2 (Hospital Pilot, Type C/D):** Batch `.txt`/`.csv` E-Klaim import, expanded Indonesian medical abbreviation dictionary, role-based login, persistent audit logs, validation with a partner casemix team.
3. **Phase 3 (Enterprise and iDRG Readiness):** Expanded Rule-as-Code packs for **iDRG** transition, **HL7 FHIR SATUSEHAT** schema validation, on-premise model deployment so no clinical text leaves hospital servers, and SIMRS connector APIs.
