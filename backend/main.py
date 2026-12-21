"""FastAPI application: /health, /samples, /audit, /rules, /export endpoints."""
import csv
import io
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

try:
    from pypdf import PdfReader
    _PYPDF_AVAILABLE = True
except ImportError:  # pragma: no cover
    _PYPDF_AVAILABLE = False

# Load .env if present (python-dotenv optional; fall back to raw os.environ).
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env", override=False)
except ImportError:
    pass

import backend.pii_scrubber as pii_scrubber
import backend.rule_engine as rule_engine
import backend.langflow_client as langflow_client

app = FastAPI(
    title="Kaidah Pre-Audit API",
    description="Privacy-first BPJS claim pre-audit engine (synthetic data only).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_DATA_DIR = Path(__file__).parent / "data"
_FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

# Serve frontend static files if the directory exists.
if _FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(_FRONTEND_DIR)), name="static")


@app.get("/")
def root():
    index = _FRONTEND_DIR / "index.html"
    if index.is_file():
        return FileResponse(str(index))
    return JSONResponse({"service": "Kaidah Pre-Audit API", "docs": "/docs"})


@app.get("/health")
def health():
    return {
        "status": "ok",
        "langflow_url": os.environ.get("LANGFLOW_SERVER_URL", "not set"),
        "clinical_flow_id": os.environ.get("LANGFLOW_CLINICAL_FLOW_ID", "not set"),
    }


@app.get("/samples")
def samples():
    """Return list of available synthetic sample cases."""
    cases = []
    for i in (1, 2, 3):
        prefix_map = {
            1: ("case_01_clean", "Kasus 1: Bersih (LOW)"),
            2: ("case_02_deterministic_high", "Kasus 2: Risiko Tinggi (HIGH)"),
            3: ("case_03_evidence_gap", "Kasus 3: Bukti Kurang (MEDIUM/HIGH)"),
        }
        slug, label = prefix_map[i]
        claim_path = _DATA_DIR / f"{slug}.json"
        resume_path = _DATA_DIR / f"case_0{i}_resume.txt"
        if claim_path.is_file():
            with open(claim_path, encoding="utf-8") as f:
                claim_data = json.load(f)
            resume_text = resume_path.read_text(encoding="utf-8") if resume_path.is_file() else ""
            cases.append({
                "id": slug,
                "label": label,
                "claim": claim_data,
                "resume_text": resume_text,
            })
    return {"samples": cases}


@app.post("/audit")
async def audit(
    request: Request,
    claim_file: Optional[UploadFile] = File(None),
    resume_file: Optional[UploadFile] = File(None),
    claim_json: Optional[str] = Form(None),
    resume_text: Optional[str] = Form(None),
):
    """Run pre-audit on a claim. Accepts multipart upload or JSON body."""
    # Allow raw JSON body as an alternative to multipart for API clients.
    if claim_file is None and claim_json is None:
        body = await request.body()
        if body:
            try:
                payload = json.loads(body)
                claim_data = payload.get("claim") or payload
                resume_text = payload.get("resume_text") or resume_text
                return _run_audit(claim_data, resume_text)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Payload JSON tidak valid.")
        raise HTTPException(status_code=400, detail="Tidak ada data klaim yang dikirim.")

    # Parse claim from uploaded file or inline JSON string.
    csv_notice: str | None = None
    if claim_file is not None:
        raw = await claim_file.read()
        if len(raw) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=400,
                detail="Ukuran file klaim melebihi batas 10 MB. Kurangi ukuran file dan coba lagi.",
            )
        fname = (claim_file.filename or "").lower()
        if fname.endswith(".csv"):
            try:
                claim_data, csv_row_count = _parse_csv_claim(raw)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            if csv_row_count > 1:
                csv_notice = (
                    f"CSV berisi {csv_row_count} baris; demo MVP hanya memproses baris pertama."
                )
        else:
            try:
                claim_data = json.loads(raw)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="File klaim bukan JSON valid.")
    else:
        try:
            claim_data = json.loads(claim_json)
        except (json.JSONDecodeError, TypeError):
            raise HTTPException(status_code=400, detail="claim_json bukan JSON valid.")

    # Parse optional resume from uploaded file or inline text.
    if resume_file is not None:
        resume_bytes = await resume_file.read()
        if len(resume_bytes) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=400,
                detail="Ukuran file resume melebihi batas 10 MB. Kurangi ukuran file dan coba lagi.",
            )
        fname_r = (resume_file.filename or "").lower()
        if fname_r.endswith(".pdf"):
            resume_text = _extract_pdf_text(resume_bytes)
            if resume_text is None:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "File PDF resume tidak dapat diekstrak teksnya. "
                        "Pastikan PDF mengandung teks yang dapat dipilih (bukan gambar saja), "
                        "dan file tidak rusak."
                    ),
                )
        else:
            try:
                resume_text = resume_bytes.decode("utf-8")
            except UnicodeDecodeError:
                resume_text = resume_bytes.decode("latin-1", errors="replace")
    elif resume_text is None:
        resume_text = ""

    return _run_audit(claim_data, resume_text, csv_notice=csv_notice)


# CSV and PDF helpers

# Fields that may contain semicolon- or comma-separated lists in CSV cells.
_LIST_FIELDS = {"secondary_icd10", "procedures_icd9", "attachments"}
# Fields that must be cast to int.
_INT_FIELDS = {"age_years"}


def _parse_csv_claim(raw: bytes) -> tuple[dict, int]:
    """Parse first data row of a CSV file into a claim dict.

    Returns a tuple of (claim_dict, total_data_row_count).
    Separates list fields (secondary_icd10, procedures_icd9, attachments) on
    semicolon first, then comma if no semicolons present.
    Raises ValueError with a Bahasa Indonesia message on bad input.
    """
    try:
        text = raw.decode("utf-8-sig")  # strip BOM if present
    except UnicodeDecodeError:
        text = raw.decode("latin-1", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("File CSV tidak memiliki baris data. Pastikan CSV minimal memiliki baris header dan satu baris data.")

    row = rows[0]  # use first data row
    claim: dict = {}
    for key, value in row.items():
        if key is None:
            continue
        key = key.strip()
        value = (value or "").strip()
        if key in _LIST_FIELDS:
            if ";" in value:
                items = [v.strip() for v in value.split(";") if v.strip()]
            else:
                items = [v.strip() for v in value.split(",") if v.strip()]
            claim[key] = items
        elif key in _INT_FIELDS:
            try:
                claim[key] = int(value) if value else None
            except ValueError:
                claim[key] = None
        else:
            claim[key] = value if value else None

    if not claim.get("claim_id") and not claim.get("primary_icd10"):
        raise ValueError(
            "File CSV tidak mengandung kolom 'claim_id' atau 'primary_icd10'. "
            "Periksa format header CSV."
        )
    return claim, len(rows)


def _extract_pdf_text(pdf_bytes: bytes) -> str | None:
    """Extract selectable text from PDF bytes using pypdf.

    Returns the extracted text string on success.
    Returns None when pypdf is unavailable, PDF is corrupted, or no text found.
    """
    if not _PYPDF_AVAILABLE:
        return None  # pragma: no cover
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        parts = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                parts.append(page_text)
        if not parts:
            return None  # image-only or empty PDF
        return "\n".join(parts)
    except Exception:
        return None


# Non-PII demographic and coding fields safe to surface in the UI claim snapshot.
_SUMMARY_FIELDS = [
    "age_years", "gender", "encounter_type",
    "admission_date", "discharge_date", "previous_discharge_date",
    "primary_icd10", "secondary_icd10", "procedures_icd9", "attachments",
]


def _build_claim_summary(claim: dict) -> dict:
    """Return only non-PII fields for the UI claim snapshot. Never includes PII."""
    return {k: claim.get(k) for k in _SUMMARY_FIELDS}


def _run_audit(
    claim: dict,
    resume_text: str,
    csv_notice: str | None = None,
) -> JSONResponse:
    """Core audit logic: PII scrub, Langflow call (if available), deterministic rules."""
    start = time.monotonic()

    # PII scrubbing must happen before any text leaves toward Langflow.
    scrub_result = pii_scrubber.scrub(claim, resume_text)
    masked_claim = scrub_result["masked_payload"]
    masked_text = scrub_result["masked_text"] or ""

    # Attempt Langflow clinical evidence extraction with graceful fallback.
    evidence = langflow_client.call_clinical_flow(masked_text, masked_claim)
    analysis_mode = evidence.get("analysis_mode", "deterministic_fallback")

    # Run all deterministic rules plus the evidence rule if Langflow responded.
    engine_result = rule_engine.run(claim, evidence if analysis_mode == "langflow_live" else None)

    elapsed_ms = round((time.monotonic() - start) * 1000)

    result: dict = {
        "claim_id": claim.get("claim_id", "UNKNOWN"),
        "overall_risk": engine_result["overall_risk"],
        "analysis_mode": analysis_mode,
        "pii_scrubbed_count": scrub_result["pii_scrubbed_count"],
        "pii_types_masked": scrub_result["pii_types_masked"],
        "masked_text_preview": masked_text[:2000] if masked_text else None,
        "elapsed_ms": elapsed_ms,
        "findings": engine_result["findings"],
        "sanitized_claim_summary": _build_claim_summary(claim),
    }
    if csv_notice:
        result["csv_notice"] = csv_notice

    return JSONResponse(result)


@app.get("/rules")
def rules():
    """List all active rule modules with their metadata."""
    return {"rules": rule_engine.list_rules()}


@app.post("/export")
async def export_report(request: Request):
    """Return audit result as downloadable JSON (re-runs audit or accepts cached result)."""
    body = await request.body()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Payload JSON tidak valid.")

    # If body is an audit_result dict (has claim_id + findings), return it as-is.
    if "claim_id" in data and "findings" in data:
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", str(data.get("claim_id", ""))) or "export"
        return JSONResponse(
            content=data,
            headers={"Content-Disposition": f"attachment; filename=audit_{safe_id}.json"},
        )

    # Otherwise, treat body as a claim and run a fresh audit.
    claim = data.get("claim") or data
    resume_text = data.get("resume_text", "")
    return _run_audit(claim, resume_text)
