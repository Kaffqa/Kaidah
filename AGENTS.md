# AGENTS.md: Instructions for IBM Bob & Coding Agents

You are working inside **Kaidah** (`d:\IBM\Kaidah`), a privacy-first BPJS Kesehatan claim pre-audit and Living Rule-as-Code prototype built with Python (`FastAPI`, `pytest`), lightweight vanilla web UI (`HTML/CSS/JS`), **IBM Langflow** (MCP Server + RAG), and **IBM Bob** (MCP Client + code builder).

## Required Reading Order
Before writing or changing code, read these files in order:
1. `PRD.md` for scope, non-goals, features, and evaluation targets.
2. `CONTEXT.md` for BPJS domain rules, Indonesian medical abbreviations, privacy boundaries, and JSON contracts.
3. `DESIGN.md` for visual direction, verified WCAG AA palette, layout, states, accessibility, and antislop rules (mandatory for any frontend, copy, or comment work).

## Hard Architectural Rules
- **No autonomous coding changes:** Never generate logic that silently edits, overwrites, or submits ICD-10 or ICD-9-CM codes. Findings are recommendations requiring human approval (`coder_decision`: `PENDING_REVIEW` | `APPROVED` | `REJECTED`).
- **Local PII scrubber first:** Every clinical note or claim payload MUST pass through `backend/pii_scrubber.py` before being sent to any Langflow or external LLM endpoint.
- **Deterministic before AI:** Rules for ICD validity, *includes/excludes*, age/gender/LOS, repeat visits (`< 7 days`), and required attachments belong in deterministic Python modules under `backend/rules/`, never inside an LLM prompt.
- **Rule-as-Code gate:** Any rule generated from Langflow MCP output must be placed in `backend/rules/ba_*.py`, marked with `REVIEW_STATUS = "needs_review"`, paired with positive and negative tests in `tests/test_ba_*.py`, and verified with `pytest`.
- **Graceful offline fallback:** `backend/langflow_client.py` must fall back cleanly to deterministic-only mode with an explicit `analysis_mode: "deterministic_fallback"` status if Langflow is unreachable or times out (timeout max 20s).
- **Zero secrets in repo or exports:** Never hardcode API keys, tokens, or credentials. Store local endpoints/keys in `.env` (gitignored) and provide `.env.example` with empty placeholders. Ensure `.bob/mcp.json` is listed in `.gitignore` if it contains `LANGFLOW_API_KEY`.
- **Synthetic data only:** All demo claims, names, NIKs, BPJS numbers, and medical records must be clearly synthetic (e.g., `NIK` starting with `320100000000...`, placeholder hospital name).

## MCP Workflow (IBM Langflow -> IBM Bob)
When connected to the Langflow MCP Server (configured in `.bob/mcp.json` or global Bob MCP settings):
1. Call the Langflow regulation tool (e.g., `Kaidah_Regulation_RAG`) to fetch a structured `rule_spec` JSON plus exact regulation page quote.
2. Validate every required field of `rule_spec` (`rule_id`, `title`, `regulation_ref`, `page_quote`, `applies_to`, `condition_summary`, `required_attachments`, `severity`). Do not invent missing clauses.
3. Generate or update the corresponding module in `backend/rules/ba_<slug>.py` matching the shared rule interface (`evaluate(claim, evidence) -> list[dict]`).
4. Generate at least two unit tests (`test_passes_...` and `test_flags_...`) in `tests/test_ba_<slug>.py`.
5. Run `pytest` and report the exact pass/fail output.

## UI, Copywriting & Comment Hygiene (Antislop Enforcement)
Apply these rules whenever editing `frontend/`, user-facing strings, docs, or code comments:
- Follow `DESIGN.md` tokens and component patterns directly. Do not replace the calm teal/paper clinical ledger theme with dark purple/blue neon defaults, glassmorphism, or bento-grid templates.
- Never use em dashes in UI copy or documentation; use commas, periods, colons, or parentheses.
- Do not write AI marketing buzzwords (`AI Powered`, `Seamless`, `Revolutionary`, `Cutting Edge`, `Next Generation`, `Effortless`, `Intelligent`, `Ultimate`, `Powerful`).
- Never invent statistics, testimonials, security certifications, or fake activity feeds. Mark demo figures clearly as synthetic demo data or unmeasured targets.
- Use native HTML elements (`<button type="button">`, `<a href>`, `<label for>`), visible `:focus-visible` outlines, `cursor: pointer` on enabled controls, minimum 44x44px touch targets, and `@media (prefers-reduced-motion: reduce)`.
- Provide explicit Empty, Loading, and Error states that name the cause and next action.
- Every color signal for risk (`LOW`, `MEDIUM`, `HIGH`) must include a text label, never color alone.
- Keep code comments short (1 line, max 2), sentence-case, explaining *why* (constraints, privacy, protocol rules), never restating obvious code, never using decorative `====` banners or emoji.

## Verification Checklist Before Finishing Any Task
1. Run `pytest` and verify all tests pass (do not claim pass without running).
2. Run the FastAPI server and verify `/health`, `/audit`, `/rules`, and `/export` respond as documented.
3. Check the browser console for errors when modifying `frontend/`.
4. Click through every button, file upload, theme toggle, tab, and export control in the UI, and verify reflow across mobile (`~390px`), tablet (`~768px`), and desktop (`>= 1280px`).
5. Confirm no secrets appear in tracked files or Langflow JSON exports.
