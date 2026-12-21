# CONTEXT.md: Domain Knowledge, Data Contracts & Boundaries

This document gives coding agents (including IBM Bob) the exact domain context needed to build **Kaidah** without guessing Indonesian healthcare rules or inventing facts.

## 1. Domain Background: BPJS Kesehatan Claims in Indonesia
- Hospitals claim reimbursement from **BPJS Kesehatan** using coded diagnoses (**ICD-10**) and procedures (**ICD-9-CM**) grouped via **INA-CBGs** (with an ongoing national transition toward **iDRG**, which requires finer clinical documentation).
- **VEDIKA** (*Verifikasi Digital Klaim*) screens submitted claims digitally on the BPJS side.
- Based on ARSSI and BPJS reports (2025 to 2026):
  - National pending claim ratio: ~2.5% to 4%.
  - Initial pending claim ratio at private hospitals (ARSSI): ~15% to 20%.
  - Liquidity injection: Rp20 trillion APBN (October to November 2026) did not waive hospital responsibility to fix pending claims.
- Main documented causes of pending claims:
  1. ICD-10 / ICD-9-CM mismatches against the medical record or *includes/excludes* rule violations.
  2. Incomplete or inconsistent clinical documentation and missing mandatory attachments.
  3. Repeat visits / readmissions requiring clinical justification.
  4. Coding rule updates published in **Berita Acara Kesepakatan Bersama Kemenkes and BPJS Kesehatan** (issued periodically, e.g., 2018, 2019, 2023, 2024).

## 2. Privacy and Legal Context
- **UU PDP No. 27/2022** (Personal Data Protection Law) classifies health and medical record data as specific/sensitive personal data.
- **Permenkes No. 24/2022** mandates electronic medical records (*RME*) aligned with **SATUSEHAT** (**HL7 FHIR** interoperability standard).
- Engineering implication:
  - Demo and development use **100% synthetic data** only.
  - `backend/pii_scrubber.py` must mask `patient_name`, `nik` (16 digits), `bpjs_number` (13 digits), `medical_record_no`, `phone` (`+62`/`08...`), and `address` **before** any text leaves the local backend toward Langflow or an LLM.

## 3. Common Indonesian Clinical Abbreviations (For Extractor Prompts & Test Notes)
Keep these in mind when authoring Langflow prompts and synthetic discharge summaries:
- `MRS` / `KRS`: *Masuk Rumah Sakit* / *Keluar Rumah Sakit* (admission / discharge)
- `DPJP`: *Dokter Penanggung Jawab Pasien* (attending physician)
- `CPPT` / `SOAP`: *Catatan Perkembangan Pasien Terintegrasi* / Subjective, Objective, Assessment, Plan
- `obs febris`: fever under observation (e.g., `H3` = day 3)
- `susp.`: suspected / provisional diagnosis (not yet confirmed)
- `BP`: bronchopneumonia (context-dependent; can also mean blood pressure / *tensi*, so AI must check surrounding wording and quote it)
- `DM tipe 2`: Type 2 diabetes mellitus (`E11.x`)
- `HT`: hypertension (`I10`)
- `ISPA`: upper respiratory tract infection (`J06.9`)
- `GEA`: acute gastroenteritis (`A09`)
- `SC`: *sectio caesarea* (cesarean section)
- `LOS`: length of stay (days between `admission_date` and `discharge_date`)

## 4. The 5 Core Pre-Audit Rule Categories (MVP)
1. **ICD-10 / ICD-9-CM Validity & Excludes (`DETERMINISTIC`):** Verify codes exist in `backend/data/icd_lookup.json` and check configured mutually exclusive pairs / combination requirements.
2. **Age, Gender & LOS Consistency (`DETERMINISTIC`):** Flag obstetric/male-only/female-only mismatches, pediatric/adult code mismatches, negative or implausible LOS (e.g., discharge before admission, inpatient `LOS == 0` without outpatient flag).
3. **Repeat Visit / Readmission (`DETERMINISTIC`):** Flag when `admission_date - previous_discharge_date < 7 days` (configurable threshold), prompting clinical explanation of new vs continued episode.
4. **Clinical Evidence vs ICD Code (`AI_EXTRACTED` + `DETERMINISTIC` check):** Langflow extracts supporting/contradicting facts and verbatim sentence quotes from the scrubbed discharge note. If `status == "insufficient"` or `"contradicted"`, surface the quote and a neutral DPJP clarification question draft.
5. **Mandatory Attachments per Regulation (`DETERMINISTIC` + `Rule-as-Code`):** Check `claim["attachments"]` against required supporting documents (e.g., chest X-ray / lab report for pneumonia code, rehab protocol/reassessment sheet for medical rehabilitation procedures).

## 5. Exact JSON Data Contracts

### 5.1 Claim Input (`claim_sample.json`)
```json
{
  "claim_id": "CLM-2026-0001",
  "hospital_label": "RS Harapan Demo (Synthetic)",
  "patient_pseudo_id": "PT-DEMO-101",
  "patient_name": "Budi Santoso",
  "nik": "3201000000000001",
  "bpjs_number": "0001000000001",
  "medical_record_no": "RM-001024",
  "phone": "081200000001",
  "address": "Jl. Contoh No. 10, Bandung",
  "age_years": 58,
  "gender": "M",
  "encounter_type": "INPATIENT",
  "admission_date": "2026-12-01",
  "discharge_date": "2026-12-03",
  "previous_discharge_date": "2026-11-28",
  "primary_icd10": "J18.9",
  "secondary_icd10": ["E11.9", "I10"],
  "procedures_icd9": ["87.44"],
  "attachments": ["resume_medis.pdf"]
}
```

### 5.2 Audit Output (`audit_finding.json`)
```json
{
  "claim_id": "CLM-2026-0001",
  "overall_risk": "HIGH",
  "analysis_mode": "deterministic_fallback",
  "pii_scrubbed_count": 6,
  "pii_types_masked": ["patient_name", "nik", "bpjs_number", "medical_record_no", "phone", "address"],
  "elapsed_ms": 42,
  "findings": [
    {
      "rule_id": "READM-001",
      "category": "Repeat Visit",
      "severity": "HIGH",
      "source_type": "DETERMINISTIC",
      "message": "Readmission occurred 3 days after previous discharge (threshold: < 7 days).",
      "source_ref": "Internal Demo Rule: Repeat Visit Confirmation",
      "evidence_quote": "previous_discharge_date=2026-11-28, admission_date=2026-12-01",
      "recommended_action": "Attach clinical justification stating whether this is a new episode or continuation.",
      "dpjp_query": null,
      "coder_decision": "PENDING_REVIEW",
      "coder_note": ""
    }
  ]
}
```

### 5.3 Langflow Clinical Evidence Output (`clinical_evidence.json`)
```json
{
  "status": "insufficient",
  "coded_primary_icd10": "J18.9",
  "facts": [
    {
      "label": "diagnosis_mention",
      "value": "susp. BP",
      "quote": "Assesmen awal: obs febris H3, susp. BP."
    }
  ],
  "missing_evidence": [
    "No confirmed radiology (thorax X-ray) finding or leukocyte lab result recorded in summary."
  ],
  "dpjp_query": "Dok, pada resume medis tertulis 'susp. BP'. Mohon konfirmasi apakah diagnosis akhir pneumonia telah terkonfirmasi dan hasil foto thorax/lab tersedia untuk melengkapi berkas klaim?"
}
```

### 5.4 Langflow Regulation Rule Spec (`rule_spec.json`, exposed via MCP)
```json
{
  "rule_id": "BA-REHAB-001",
  "title": "Rehabilitation procedure requires protocol attachment",
  "regulation_ref": "Sample Excerpt: Berita Acara Kesepakatan Bersama (Demo PDF)",
  "page_quote": "Tindakan rehabilitasi medik wajib melampirkan lembar protokol terapi dan reassessment.",
  "applies_to": {
    "procedures_icd9": ["93.39", "93.11"]
  },
  "condition_summary": "Flag HIGH if any listed rehabilitation procedure code is present without protokol_rehab attachment.",
  "required_attachments": ["protokol_rehab.pdf"],
  "severity": "HIGH",
  "review_status": "needs_review"
}
```

## 6. Three Synthetic Demo Cases to Seed in `backend/data/`
1. **`case_01_clean`**: Female 42, inpatient 3 days, `J06.9` or `A09`, no repeat visit, valid attachments, clear resume note supporting the diagnosis. Expected risk: `LOW` (0 HIGH/MEDIUM flags).
2. **`case_02_deterministic_high`**: Male 58, repeat visit `3 days` after prior discharge (`< 7 days`), includes an ICD conflict or demographic mismatch (e.g., obstetric code `O80` on male patient or mutually exclusive pair), missing required supporting attachment (`hasil_thorax.pdf`). Expected risk: `HIGH`.
3. **`case_03_evidence_gap`**: Female 54, coded `J18.9` with discharge note containing only `"obs febris H3, susp. BP"` and no lab/radiology findings, plus a rehabilitation procedure code (`93.39`) missing `protokol_rehab.pdf` (ideal to demonstrate **Rule-as-Code** from Langflow MCP -> IBM Bob!). Expected risk: `MEDIUM` or `HIGH` with verbatim quote + DPJP clarification draft.

## 7. Langflow Integration Endpoints (Two Flows)
- **Flow 1: `Kaidah_Clinical_Evidence`**
  - Used by `backend/langflow_client.py` during `/audit`.
  - Input: anonymized resume text + claim ICD codes.
  - Output: strict JSON matching `clinical_evidence.json`.
- **Flow 2: `Kaidah_Regulation_RAG`**
  - Exposed via Langflow's built-in **MCP Server** (`Settings -> Langflow MCP Client -> Bob (IBM)`).
  - Ingestion: sample regulation PDF excerpt -> `Split Text` -> `Astra DB` (or local vector store, `3072` dimensions if using `models/gemini-embedding-001`).
  - Query: question about a rule/procedure -> RAG retrieval -> `Parser (Stringify)` -> `Prompt Template` -> Gemini (`gemini-3.5-flash-lite` or available flash-lite model) -> strict JSON matching `rule_spec.json`.
- **Note on Langflow Gemini models:** As of December 2026, `gemini-2.5-flash-lite` returns `404 NOT_FOUND` for new Google AI Studio keys; use `gemini-3.5-flash-lite` (or the current available `flash-lite` model) via `Model Name Override` if needed.

## 8. Shared Rule Module Signature
Every module in `backend/rules/` exposes:
```python
RULE_META = {
    "rule_id": "EXAMPLE-001",
    "category": "Attachments",
    "source_type": "DETERMINISTIC",
    "source_ref": "Source reference string",
    "review_status": "approved",  # Bob-generated rules MUST start as "needs_review"
}

def evaluate(claim: dict, evidence: dict | None = None) -> list[dict]:
    ...
```
