# LANGFLOW_PROMPTS.md: Setup & Copy-Paste Prompts for IBM Langflow

Use this guide to build the two **Kaidah** flows in Langflow (`http://127.0.0.1:7860`) inside a new project named **`Kaidah`**.

Keep these rules in mind:
- Use **`gemini-3.5-flash-lite`** (via `Model Name Override` if not listed in the dropdown), because `gemini-2.5-flash-lite` returns `404 NOT_FOUND` for new Google AI Studio keys.
- Use global variables **`GOOGLE_API_KEY`** and **`ASTRA_TOKEN`** (already configured in your Langflow Settings).
- Never check **`Save with my API keys`** when exporting JSON flows to `d:\IBM\Kaidah\langflow\`.

---

## Flow 1: `Kaidah_Clinical_Evidence`

**Purpose:** Called by the FastAPI backend (`/audit`) with an **already PII-scrubbed** discharge summary plus the coded ICD diagnoses. Extracts supporting or missing clinical facts with exact verbatim quotes and a neutral DPJP question draft.

### Nodes & Connections
1. **`Chat Input`** -> `Prompt Template` (`clinical_input`)
2. **`Prompt Template`** (`Prompt`) -> `Language Model` (`Input`)
3. **`Language Model`** (`Model Response`) -> `Chat Output` (`Input`)

*(This flow does not need Astra DB or Read File because FastAPI sends the scrubbed text directly.)*

### Language Model Settings
- Model: `gemini-3.5-flash-lite` (use **`Model Name Override`** if needed)
- Temperature: `0.1` (keep extraction deterministic and grounded)

### Prompt Template (copy everything inside the code block)
```text
You are a clinical documentation evidence extractor for a hospital casemix pre-audit assistant.
You receive an anonymized discharge summary (PII already masked) and coded ICD diagnoses.

Rules:
- Use ONLY facts explicitly written in the input text. Never invent lab values, imaging results, or diagnoses.
- Every item in "facts" must contain a verbatim quote copied exactly from the input text.
- Understand common Indonesian clinical abbreviations in context (for example: obs febris = fever under observation, susp. = suspected, BP = bronchopneumonia or blood pressure depending on context, DM tipe 2 = Type 2 diabetes, HT = hypertension, ISPA = upper respiratory tract infection, GEA = acute gastroenteritis).
- Do NOT suggest changing ICD codes automatically. If evidence is missing or tentative (like "susp."), mark status as "insufficient" and write one brief, polite clarification question in Bahasa Indonesia for the DPJP.
- Return valid JSON ONLY. No markdown fences, no commentary before or after the JSON.

Required JSON schema:
{{
  "status": "supported | insufficient | contradicted",
  "coded_primary_icd10": "<code from input>",
  "facts": [
    {{
      "label": "diagnosis_mention | lab_finding | radiology_finding | procedure_mention | clinical_note",
      "value": "<short extracted fact>",
      "quote": "<exact sentence copied from input>"
    }}
  ],
  "missing_evidence": ["<specific missing evidence item>"],
  "dpjp_query": "<short neutral question in Bahasa Indonesia, or null if status is supported>"
}}

Input claim and anonymized discharge summary:
{clinical_input}
```

*(Note: double curly braces `{{` and `}}` are required in Langflow's Prompt Template so Langflow treats them as literal JSON braces and only creates one variable: `clinical_input`.)*

### Quick Test Input (in Flow 1 Playground)
```text
coded_primary_icd10: J18.9
secondary_icd10: E11.9, I10
procedures_icd9: 87.44
discharge_summary:
Pasien [NAME_1] (NIK [NIK_1]) masuk ruang rawat inap tanggal 2026-12-01.
Keluhan utama: demam sejak 3 hari sebelum MRS dan batuk ringan.
Assesmen awal: obs febris H3, susp. BP, DM tipe 2, HT terkontrol.
Belum ada hasil foto thorax maupun nilai leukosit yang dicatat pada resume ini.
```

---

## Flow 2: `Kaidah_Regulation_RAG`

**Purpose:** Exposed to **IBM Bob** via Langflow's built-in **MCP Server**. Ingests the sample regulation PDF excerpt (`backend/data/sample_berita_acara_excerpt.pdf`) and returns a structured `rule_spec` JSON plus exact page quote so IBM Bob can generate a Python rule module and `pytest` suite.

**Fastest way to build:** Duplicate your existing **`Onboarding Buddy System`** flow in Langflow, rename it **`Kaidah_Regulation_RAG`**, change the Astra DB collection name to **`kaidah_rules`**, upload `sample_berita_acara_excerpt.pdf`, and replace the Prompt Template below!

### Part A: Data Ingestion (Run Once)
1. **`Read File`**: upload `d:\IBM\Kaidah\backend\data\sample_berita_acara_excerpt.pdf`
2. **`Split Text`**: `Chunk Size = 1000`, `Chunk Overlap = 200`
3. **`Astra DB`**:
   - Token: `ASTRA_TOKEN`
   - Database: `company_documents`
   - Collection: **Create new collection** named **`kaidah_rules`**
   - Embedding generation method: **`Bring your own`**
   - Dimensions: **`3072`**
   - Embedding Model: **`models/gemini-embedding-001`**
   - API Key: `GOOGLE_API_KEY`
4. Click **Play** on Astra DB (Flow 2 Part A) **once** and verify green status.

### Part B: Query & MCP Tool
1. **`Chat Input`** -> **`Astra DB`** (`Search Query`) AND **`Prompt Template`** (`question`)
2. **`Astra DB`** (`kaidah_rules`, `Vector Search`, `Similarity`, `Number of Search Results = 4`) -> **`Parser`** (`Mode: Stringify`)
3. **`Parser`** (`Parsed Text`) -> **`Prompt Template`** (`context`)
4. **`Prompt Template`** (`Prompt`) -> **`Language Model`** (`gemini-3.5-flash-lite`, Temperature `0.1`)
5. **`Language Model`** (`Model Response`) -> **`Chat Output`** (`Input`)

### Prompt Template (copy everything inside the code block)
```text
You are a healthcare coding rule extractor for Kaidah.
Extract ONE structured rule specification strictly from the retrieved regulation context below.

Rules:
- Use ONLY text present in the context. Never invent rule IDs, citations, codes, or attachments.
- Copy the exact supporting sentence into "page_quote".
- Always set "review_status" to "needs_review".
- If the context does not contain a matching rule, set "rule_id" to "NOT_FOUND" and explain briefly in "condition_summary".
- Return valid JSON ONLY. No markdown fences, no extra prose.

Required JSON schema:
{{
  "rule_id": "<rule code from context or NOT_FOUND>",
  "title": "<short rule title>",
  "regulation_ref": "<document title and section from context>",
  "page_quote": "<exact sentence copied from context>",
  "applies_to": {{
    "primary_icd10": [],
    "secondary_icd10": [],
    "procedures_icd9": []
  }},
  "condition_summary": "<clear deterministic trigger condition>",
  "required_attachments": [],
  "severity": "HIGH | MEDIUM | LOW",
  "review_status": "needs_review"
}}

Context:
{context}

Question:
{question}
```

### Quick Test Input (in Flow 2 Playground)
```text
Extract the rule specification for rehabilitation procedure attachments (ICD-9-CM 93.39 or 93.11).
```

---

## Enabling MCP Server for IBM Bob
1. In Langflow, create an API key: **Settings -> Langflow API Keys -> Add New** and copy it.
2. Open **Settings -> Langflow MCP Client -> Bob (IBM)** and copy the generated JSON snippet (uses `uvx lfx-mcp`).
3. Make sure your **`Kaidah`** project MCP Server exposes **`Kaidah_Regulation_RAG`** (you can rename the tool description clearly so IBM Bob picks it immediately).
4. In **IBM Bob IDE**, click the **gear icon** (top-right of Bob chat panel) -> **MCP** tab -> **Add MCP server** -> paste the JSON snippet (`"args": ["--from", "lfx", "lfx-mcp"]`) into `d:\IBM\Kaidah\.bob\mcp.json` (already gitignored).
5. Replace `LANGFLOW_API_KEY` with your real Langflow API key and confirm `LANGFLOW_SERVER_URL` is `http://127.0.0.1:7860`.
