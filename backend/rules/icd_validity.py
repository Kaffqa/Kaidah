"""ICD-10/ICD-9-CM validity, mutual-exclusion, and demographic restriction checks."""
import json
from pathlib import Path

RULE_META = {
    "rule_id": "ICD-VAL-001",
    "category": "ICD Validity",
    "source_type": "DETERMINISTIC",
    "source_ref": "BPJS Kesehatan ICD-10/ICD-9-CM coding guidelines + internal demo lookup",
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

    all_icd10 = [claim.get("primary_icd10")] + list(claim.get("secondary_icd10") or [])
    all_icd10 = [c for c in all_icd10 if c]

    # Validity check: each code must exist in lookup.
    for code in all_icd10:
        if code not in lookup.get("icd10", {}):
            findings.append({
                "rule_id": "ICD-VAL-001a",
                "category": "ICD Validity",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": f"ICD-10 code '{code}' tidak ditemukan dalam tabel referensi.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"Kode tercatat: {code}",
                "recommended_action": "Verifikasi kode ICD-10 dengan buku koding resmi.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    for code in list(claim.get("procedures_icd9") or []):
        if code not in lookup.get("icd9cm", {}):
            findings.append({
                "rule_id": "ICD-VAL-001b",
                "category": "ICD Validity",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": f"Kode prosedur ICD-9-CM '{code}' tidak ditemukan dalam tabel referensi.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"Kode prosedur tercatat: {code}",
                "recommended_action": "Verifikasi kode ICD-9-CM dengan buku koding resmi.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    # Mutual exclusion check.
    for rule in lookup.get("mutual_exclusions", []):
        pair = rule["pair"]
        if all(c in all_icd10 for c in pair):
            findings.append({
                "rule_id": "ICD-EXC-002",
                "category": "ICD Excludes",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": f"Kode {pair[0]} dan {pair[1]} tidak boleh dikodekan bersamaan: {rule['reason']}",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"secondary_icd10={claim.get('secondary_icd10')}, primary_icd10={claim.get('primary_icd10')}",
                "recommended_action": "Hapus salah satu kode yang tidak sesuai episode klinis.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    # Gender restriction check for ICD-10 codes.
    gender = claim.get("gender")
    for code in all_icd10:
        code_def = lookup["icd10"].get(code, {})
        restriction = code_def.get("gender_restriction")
        if restriction and gender and gender != restriction:
            findings.append({
                "rule_id": "ICD-GEN-003",
                "category": "Demographic Mismatch",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": f"Kode {code} hanya berlaku untuk pasien {restriction}, tetapi gender pasien adalah {gender}.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"gender={gender}, kode={code}",
                "recommended_action": "Periksa ulang identitas pasien dan ketepatan kode diagnosis.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    return findings
