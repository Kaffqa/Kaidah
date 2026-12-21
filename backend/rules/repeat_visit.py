"""Repeat visit / readmission check: flag if gap from previous discharge < 7 days."""
from datetime import date

RULE_META = {
    "rule_id": "READM-001",
    "category": "Repeat Visit",
    "source_type": "DETERMINISTIC",
    "source_ref": "Internal Demo Rule: Repeat Visit Confirmation (threshold: < 7 days)",
    "review_status": "approved",
}

THRESHOLD_DAYS = 7


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val))
    except ValueError:
        return None


def evaluate(claim: dict, evidence: dict | None = None) -> list[dict]:
    findings: list[dict] = []
    admission = _parse_date(claim.get("admission_date"))
    prev_discharge = _parse_date(claim.get("previous_discharge_date"))

    if admission and prev_discharge:
        gap = (admission - prev_discharge).days
        if 0 <= gap < THRESHOLD_DAYS:
            findings.append({
                "rule_id": "READM-001",
                "category": "Repeat Visit",
                "severity": "HIGH",
                "source_type": "DETERMINISTIC",
                "message": (
                    f"Readmisi terdeteksi: selang waktu {gap} hari sejak pulang sebelumnya "
                    f"(threshold: < {THRESHOLD_DAYS} hari)."
                ),
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": (
                    f"previous_discharge_date={claim.get('previous_discharge_date')}, "
                    f"admission_date={claim.get('admission_date')}"
                ),
                "recommended_action": (
                    "Lampirkan justifikasi klinis yang menyatakan apakah ini episode baru "
                    "atau kelanjutan dari rawat inap sebelumnya."
                ),
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })
        elif gap < 0:
            findings.append({
                "rule_id": "READM-001b",
                "category": "Repeat Visit",
                "severity": "MEDIUM",
                "source_type": "DETERMINISTIC",
                "message": "Tanggal rawat sebelumnya lebih baru dari tanggal masuk saat ini. Periksa data.",
                "source_ref": RULE_META["source_ref"],
                "evidence_quote": (
                    f"previous_discharge_date={claim.get('previous_discharge_date')}, "
                    f"admission_date={claim.get('admission_date')}"
                ),
                "recommended_action": "Verifikasi tanggal MRS dan tanggal pulang rawat sebelumnya.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    return findings
