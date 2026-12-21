"""Age, gender, and LOS consistency checks."""
from datetime import date

RULE_META = {
    "rule_id": "DEMO-LOS-001",
    "category": "Age/Gender/LOS",
    "source_type": "DETERMINISTIC",
    "source_ref": "Internal Demo Rule: Age, Gender & LOS Consistency",
    "review_status": "approved",
}


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val))
    except ValueError:
        return None


def evaluate(claim: dict, evidence: dict | None = None) -> list[dict]:
    findings: list[dict] = []

    # Age plausibility check.
    age = claim.get("age_years")
    if age is not None:
        try:
            age_int = int(age)
        except (ValueError, TypeError):
            age_int = None
        if age_int is not None and (age_int < 0 or age_int > 120):
            findings.append({
                "rule_id": "AGE-001a",
                "category": "Age/Gender/LOS",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": f"Usia pasien {age_int} tahun tidak plausibel (harus antara 0 dan 120).",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"age_years={age_int}",
                "recommended_action": "Periksa ulang tanggal lahir dan usia pasien.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    admission = _parse_date(claim.get("admission_date"))
    discharge = _parse_date(claim.get("discharge_date"))

    # LOS calculation and validation.
    if admission and discharge:
        los = (discharge - admission).days
        if los < 0:
            findings.append({
                "rule_id": "LOS-001a",
                "category": "Age/Gender/LOS",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": "Tanggal keluar lebih awal dari tanggal masuk (LOS negatif).",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"admission_date={claim.get('admission_date')}, discharge_date={claim.get('discharge_date')}",
                "recommended_action": "Periksa dan perbaiki tanggal MRS/KRS.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })
        # Flag inpatient LOS=0 (same-day admission and discharge without outpatient flag).
        elif los == 0 and claim.get("encounter_type") == "INPATIENT":
            findings.append({
                "rule_id": "LOS-001b",
                "category": "Age/Gender/LOS",
                "severity": "MEDIUM",
                "source_type": "DETERMINISTIC",
                "message": "LOS = 0 hari untuk rawat inap. Pastikan jenis kunjungan sudah benar.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"admission_date={claim.get('admission_date')}, discharge_date={claim.get('discharge_date')}, encounter_type={claim.get('encounter_type')}",
                "recommended_action": "Konfirmasi apakah kunjungan ini rawat inap atau rawat jalan.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })
        # Flag implausibly long LOS (>= 365 days) as a data quality check.
        elif los >= 365:
            findings.append({
                "rule_id": "LOS-001c",
                "category": "Age/Gender/LOS",
                "severity": "MEDIUM",
                "source_type": "DETERMINISTIC",
                "message": f"LOS {los} hari tampak tidak wajar (>= 365 hari). Verifikasi tanggal.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": f"LOS={los}, admission_date={claim.get('admission_date')}, discharge_date={claim.get('discharge_date')}",
                "recommended_action": "Periksa ulang tanggal MRS/KRS.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    return findings
