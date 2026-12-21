# DESIGN.md: Kaidah Visual Direction & UI Specification

**Design Read:** Utilitarian clinical pre-audit workspace for hospital casemix coders, styled like a crisp medical ledger and structured review desk (calm, scannable, trustworthy), dial `ENERGY 1 / RHYTHM 2 / MOTION 1`.

**Dial Declarations:**
- `ENERGY 1` (Calm): Coders review dozens of claims per shift. Quiet surfaces and crisp hierarchy keep fatigue low and risk flags unmistakable.
- `RHYTHM 2` (Consistent with deliberate breaks): The workspace follows a predictable intake-to-review sequence, while the active claim verdict and evidence quote panel visually break from dense table rows.
- `MOTION 1` (Hover, focus, and state transitions only): No decorative fades, loops, pulsing dots, or floating cards. All non-essential transitions stop under `prefers-reduced-motion: reduce`.

**Identity Motif:** Left-aligned tabular **Rule Reference Stamps** (`[READM-001]`, `[ICD-EXC-02]`, `[BA-REHAB-001]`) paired with verbatim shaded evidence excerpts, echoing structured hospital audit sheets and code linters.

---

## 1. Color System (Verified WCAG AA via Python Formula)

Active palette cap (R-29): **1 neutral base (paper/ink) + 1 deliberate accent (Clinical Teal)**, plus strictly functional semantic risk states (always paired with text labels, never color alone).

Light mode is the default because coders read dense clinical text in bright hospital offices (R-21). A working **Light / Dark toggle** must be shipped and verified in both modes (R-34).

### Light Mode Tokens (`:root`)
```css
:root {
  --bg-page: #F7F8F6;
  --bg-surface: #FFFFFF;
  --bg-excerpt: #EEF1EF;
  --ink-primary: #162024;
  --ink-muted: #4A5960;
  --ink-subtle: #5B6B73;
  --border-ui: #7A8B92;
  --border-hairline: #D4DCDA;

  --accent: #0E5A56;
  --accent-hover: #0A4340;
  --on-accent: #FFFFFF;

  --risk-high-fg: #A61B1B;
  --risk-high-bg: #FDF2F2;
  --risk-med-fg: #8A4B08;
  --risk-med-bg: #FDF6EC;
  --risk-low-fg: #145E3E;
  --risk-low-bg: #EFF8F3;

  --radius-sm: 4px;
  --radius-md: 6px;
  --radius-lg: 8px;
}
```

### Dark Mode Tokens (`[data-theme="dark"]`)
```css
[data-theme="dark"] {
  --bg-page: #0F171A;
  --bg-surface: #172226;
  --bg-excerpt: #1F2D32;
  --ink-primary: #F0F3F2;
  --ink-muted: #A6B5BA;
  --ink-subtle: #A6B5BA;
  --border-ui: #5C727A;
  --border-hairline: #2C3D42;

  --accent: #5CC2BC;
  --accent-hover: #7BD3CE;
  --on-accent: #0F171A;

  --risk-high-fg: #FF9494;
  --risk-high-bg: #331818;
  --risk-med-fg: #F2C078;
  --risk-med-bg: #2E2212;
  --risk-low-fg: #7CD9A6;
  --risk-low-bg: #12291E;
}
```

### Verified Contrast Ratios
Every pairing below was computed against the WCAG 2.x luminance formula (normal text requires `>= 4.5:1`, UI borders/boundaries require `>= 3.0:1`):
- `#162024` on `#F7F8F6` = `15.57:1` (PASS) | on `#FFFFFF` = `16.59:1` (PASS)
- `#4A5960` on `#F7F8F6` = `6.82:1` (PASS) | on `#FFFFFF` = `7.27:1` (PASS)
- `#5B6B73` on `#FFFFFF` = `5.53:1` (PASS)
- `#7A8B92` UI border on `#F7F8F6` = `3.32:1` (PASS 3:1) | on `#FFFFFF` = `3.54:1` (PASS 3:1)
- `#FFFFFF` on `#0E5A56` = `8.03:1` (PASS) | `#0E5A56` on `#F7F8F6` = `7.54:1` (PASS)
- `#A61B1B` on `#FDF2F2` = `6.86:1` (PASS) | `#8A4B08` on `#FDF6EC` = `6.33:1` (PASS) | `#145E3E` on `#EFF8F3` = `7.18:1` (PASS)
- Dark `#F0F3F2` on `#0F171A` = `16.24:1` (PASS) | on `#172226` = `14.54:1` (PASS)
- Dark `#A6B5BA` on `#0F171A` = `8.59:1` (PASS)
- Dark `#5CC2BC` on `#0F171A` = `8.55:1` (PASS)
- Dark `#5C727A` UI border on `#172226` = `3.20:1` (PASS 3:1)
- Dark risk tags: `#FF9494` on `#331818` = `7.72:1`, `#F2C078` on `#2E2212` = `9.30:1`, `#7CD9A6` on `#12291E` = `9.06:1` (all PASS)

*(Note: `--border-hairline` is used only for decorative row dividers, never as the sole boundary of an interactive control. Inputs, buttons, and selects use `--border-ui` for `>= 3:1` contrast.)*

---

## 2. Typography (R-06, Brand-Reasoned)

- **Primary UI & Reading Font:** `IBM Plex Sans` (fallback: `system-ui, -apple-system, sans-serif`). Reason: matches the IBM ecosystem, engineered for high legibility in dense tables and bilingual Indonesian/English text, and distinguishes digits cleanly (`0`/`O`, `1`/`l`).
- **Technical Data Font:** `IBM Plex Mono` (fallback: `ui-monospace, SFMono-Regular, monospace`). Restricted strictly to ICD codes (`J18.9`), rule stamps (`READM-001`), masked PII tokens (`[NIK_1]`), and raw JSON previews. Never used for hero titles or marketing labels.
- **Scale (fluid with `clamp()`):**
  - App title (`h1`): `clamp(1.25rem, 1.8vw, 1.5rem)`, weight `600`, tight tracking `-0.015em`.
  - Section headings (`h2`): `clamp(1rem, 1.3vw, 1.125rem)`, weight `600`.
  - Body / findings copy: `0.9375rem` (15px), line-height `1.55`.
  - Table metadata / rule stamps: `0.8125rem` (13px), `tabular-nums`.
- Load fonts cleanly without render-blocking scripts (`<link rel="preconnect">` + `display=swap`, or pure system fallback if offline during demo).

---

## 3. Screen Structure (Decision-Driven, No Template Shell)

The screen exists for one job: **review a claim package, confirm the evidence, and decide whether it is safe to submit.** No generic 4-stat-card row, no charts without a question, no bento grid, no fake activity feed, no marketing hero.

### Header (compact, single row)
- Wordmark text **`Kaidah`** (no generated logo asset; honest text mark per R-23) + plain caption `Pre-audit klaim BPJS (data sintetis)`.
- Working view tabs (`Audit Berkas`, `Aturan Aktif`) using native `<button>`/`role="tab"` with keyboard support.
- Working **Light / Dark theme toggle** with visible text label and `aria-pressed`.

### View 1: `Audit Berkas`
1. **Intake Strip (top, clean two-column form on desktop, stacked on mobile):**
   - Upload Claim File (`JSON` / `CSV`) with visible `<label for>` + Upload Resume (`PDF` / `TXT`) with visible `<label for>`.
   - Quick sample loader buttons (`Kasus 1: Bersih`, `Kasus 2: Risiko Tinggi`, `Kasus 3: Bukti Kurang`) so judges/coders can test real bundled fixtures immediately.
   - Single primary action button: **`Jalankan Pre-Audit`** (no decorative arrow, specific action copy per R-08/R-15).
2. **Claim Verdict Banner (single focal point once audited):**
   - Plain verdict (`Risiko Tinggi Pending`, `Perlu Review`, or `Bersih`), claim ID, analysis mode indicator (`Langflow Live` or `Mode Deterministik Lokal`, real state only per R-09/R-31), and count of masked PII fields.
   - Action button: **`Export Laporan JSON`** (downloads real audit report).
3. **PII Scrubbing Preview (collapsible `<details>`):**
   - Shows masked anonymized text sent to Langflow vs raw synthetic input field names so privacy compliance is visually provable, not just claimed.
4. **Findings Review List (core workspace):**
   - Not generic `Name / Status / Date` columns. Built around the coder's actual decision: **Severity + Rule Stamp**, **Finding & Regulation Reference**, **Verbatim Evidence Quote**, **Recommended Action / DPJP Draft** (with working `Salin Pertanyaan` button), and **Decision Controls** (`Approve`, `Reject`, note field).
5. **DPJP Query Draft Block (shown only when `dpjp_query` exists):**
   - Copy-ready neutral question in Bahasa Indonesia inside a tinted excerpt box with real clipboard feedback (`Tersalin`).

### View 2: `Aturan Aktif`
- Lists loaded rules from `/rules` (rule ID, category, source type `DETERMINISTIC` / `AI_EXTRACTED`, regulation citation, `review_status`: `approved` or `needs_review`).
- Allows inspecting each rule's source reference clearly, making **Living Rule-as-Code** from IBM Bob visible to judges.

---

## 4. Required UI States (R-27)
- **Empty state:** Explains what is missing and gives the exact next action: *"Belum ada berkas yang diaudit. Unggah JSON/CSV klaim dan resume medis, atau pilih salah satu kasus sintetis di atas lalu klik Jalankan Pre-Audit."*
- **Loading state:** Explicit text (`"Menyamarkan PII lokal dan menjalankan 5 kategori aturan..."` or `"Meminta ekstraksi bukti ke Langflow..."`) with button disabled (`cursor: not-allowed`) to prevent duplicate submissions.
- **Error state:** Names the real cause and next step (e.g., invalid JSON schema, unsupported file type, or Langflow offline notice explaining that deterministic checks still completed).

---

## 5. Responsive Layout, Touch & Accessibility (R-03, R-32, R-39)
- **Three breakpoints placed where content needs them:**
  - Narrow phone (`< 640px`): single-column stack, full-width buttons, finding rows reflow into structured vertical blocks (zero horizontal scroll leak).
  - Tablet (`640px to 1023px`): intake inputs side-by-side (`1fr 1fr`), finding details stacked comfortably with `min-width: 0`.
  - Desktop (`>= 1024px`): max container width `1160px`, centered with generous structural whitespace (`24px` to `32px`), findings in scannable full-width horizontal strips.
- **Tap targets:** Minimum `44px` height on all buttons, tabs, file triggers, and decision controls, with at least `8px` gap between adjacent targets.
- **Keyboard & focus:** Logical DOM order matching visual order; never `outline: none` without a `2px solid var(--accent)` `:focus-visible` ring + `2px` offset (`>= 3:1`).
- **Base cursor rule:** Enabled interactive elements (`button`, `a[href]`, `summary`, `select`, `label[for]`, inputs) get `cursor: pointer` where appropriate; disabled controls get `cursor: not-allowed`.
- **Semantics:** `<html lang="id">`, unique `<title>`, `<header>`, `<nav>`, `<main>`, one `<h1>`, no skipped heading levels, no `user-scalable=no`.
- **Motion:** Only `120ms` color/border hover transitions wrapped in `@media (prefers-reduced-motion: no-preference)`. Zero endless animations.

---

## 6. Design Decision Reasons (Antislop R-31)

| Decision | One-Line Reason |
|---|---|
| Light paper `#F7F8F6` default + Dark toggle | Casemix coders work in bright hospital offices on dense text; dark toggle accommodates low-light preference. |
| Clinical Teal `#0E5A56` as sole accent | Evokes healthcare reliability without resorting to generic AI blue-purple gradients or neon cyan. |
| `IBM Plex Sans` + `IBM Plex Mono` (codes only) | High Indonesian/English legibility and tabular numerals; mono separates structured ICD/rule IDs from clinical prose. |
| Radii `4px / 6px / 8px` (no pill-everything) | Crisp ledger geometry keeps inputs, buttons, and cards visually distinct instead of uniform pills. |
| Flat matte surfaces, hairline borders, no glass/glow | Zero blur or floating shadows keeps visual noise low during multi-hour claim review sessions. |
| No icons unless functional (text labels first) | Words like `Approve`, `Reject`, and `Risiko Tinggi` are faster and clearer than generic sparkle/shield icons. |
| Verdict banner as single focal point | Immediately answers the coder's primary question ("safe to submit or not?") before detail rows. |
| Rule stamps (`[READM-001]`) + shaded quotes | Repeated identity motif reinforcing deterministic auditability and evidence-linked findings. |
| Functional mode badge only (`Langflow Live` / `Mode Lokal`) | Marks real backend execution state rather than decorative "AI Powered" claims. |
| Plain honest sample labels | Marks all names, NIKs, and fixtures clearly as synthetic demo data (R-17, R-38). |

---

## 7. Copywriting & Code Comment Hygiene (`antislop-copywriting` + `antislop-code`)
- **UI language:** Clear, calm Bahasa Indonesia (keeping standard medical/technical terms like `ICD-10`, `LOS`, `PII`, `Rule-as-Code`, `Approve`, `Reject`).
- **Forbidden characters & words:** No em dashes, no decorative emojis in headings/buttons, no buzzwords (`AI Powered`, `Seamless`, `Revolutionary`, `Next Generation`, `Effortless`).
- **Specific CTAs:** `Jalankan Pre-Audit`, `Export Laporan JSON`, `Salin Pertanyaan`, `Muat Kasus 2`. Never `Get Started` or `Learn More`.
- **Code comments:** Explain constraints, privacy invariants, or non-obvious medical rules in 1 concise sentence-case line (e.g., `# Mask NIK before sending text to Langflow to satisfy UU PDP boundary.`). No banner separators, no step narration, no obvious restatements, no emoji comments.
