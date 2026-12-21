"""Required attachment checklist based on ICD-10 and ICD-9-CM codes from icd_lookup.json."""
import json
from pathlib import Path

RULE_META = {
    "rule_id": "ATTACH-001",
    "category": "Attachments",
    "source_type": "DETERMINISTIC",
    "source_ref": "BPJS Kesehatan mandatory attachment rules (Berita Acara & koding guidelines)",
    "review_status": "approved",
}

_DATA_PATH = Path(__file__).parent.parent / "data" / "icd_lookup.json"
_LOOKUP: dict = {}


def _get_lookup() -> dict:
    global _LOOKUP
    if not _LOOKUP:
        with open(_DATA_PATH, encoding="utf-8") as f:
            _LOOKUP = json.load(f)
    return _LOOKUP


def evaluate(claim: dict, evidence: dict | None = None) -> list[dict]:
    lookup = _get_lookup()
    findings: list[dict] = []
    present = set(claim.get("attachments") or [])

    # Check required attachments for each ICD-10 code.
    all_icd10 = [claim.get("primary_icd10")] + list(claim.get("secondary_icd10") or [])
    for code in all_icd10:
        if not code:
            continue
        code_def = lookup["icd10"].get(code, {})
        for required in code_def.get("required_attachments", []):
            if required not in present:
                findings.append({
                    "rule_id": "ATTACH-001a",
                    "category": "Attachments",
                    "severity": "HIGH",
                    "source_type": "DETERMINISTIC",
                    "message": f"Lampiran wajib '{required}' tidak ditemukan untuk kode ICD-10 {code}.",
                    "source_ref": RULE_META["source_ref"],
                    "evidence_quote": f"ICD-10={code}, attachments={list(present)}",
                    "recommended_action": f"Tambahkan berkas '{required}' sebelum pengajuan klaim.",
                    "dpjp_query": None,
                    "coder_decision": "PENDING_REVIEW",
                    "coder_note": "",
                })

    # Check required attachments for each ICD-9-CM procedure code.
    for code in list(claim.get("procedures_icd9") or []):
        code_def = lookup["icd9cm"].get(code, {})
        for required in code_def.get("required_attachments", []):
            if required not in present:
                findings.append({
                    "rule_id": "ATTACH-001b",
                    "category": "Attachments",
                    "severity": "HIGH",
                    "source_type": "DETERMINISTIC",
                    "message": f"Lampiran wajib '{required}' tidak ditemukan untuk prosedur ICD-9-CM {code}.",
                    "source_ref": RULE_META["source_ref"],
                    "evidence_quote": f"ICD-9-CM={code}, attachments={list(present)}",
                    "recommended_action": f"Tambahkan berkas '{required}' sebelum pengajuan klaim.",
                    "dpjp_query": None,
                    "coder_decision": "PENDING_REVIEW",
                    "coder_note": "",
                })

    return findings
