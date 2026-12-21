"""Clinical evidence check: consumes Langflow clinical evidence output when available."""

RULE_META = {
    "rule_id": "EVID-001",
    "category": "Clinical Evidence",
    "source_type": "AI_EXTRACTED",
    "source_ref": "Langflow Clinical Evidence Extractor (Kaidah_Clinical_Evidence flow)",
    "review_status": "approved",
}


def evaluate(claim: dict, evidence: dict | None = None) -> list[dict]:
    """Return findings only when Langflow evidence output is present and not 'supported'."""
    if not evidence:
        return []

    status = evidence.get("status", "")
    findings: list[dict] = []

    if status == "insufficient":
        # Surface the verbatim quote and DPJP question from the AI extractor.
        quote_parts = [f["quote"] for f in evidence.get("facts", []) if f.get("quote")]
        quote = " | ".join(quote_parts) if quote_parts else "Tidak ada kutipan tersedia."
        missing = "; ".join(evidence.get("missing_evidence", []))
        findings.append({
            "rule_id": "EVID-001a",
            "category": "Clinical Evidence",
            "severity": "MEDIUM",
            "source_type": "AI_EXTRACTED",
            "message": (
                f"Dokumentasi klinis kurang mendukung kode "
                f"{evidence.get('coded_primary_icd10', claim.get('primary_icd10', ''))}. "
                f"Bukti tidak mencukupi: {missing}"
            ),
            "source_ref": RULE_META["source_ref"],
            "evidence_quote": quote,
            "recommended_action": "Minta konfirmasi kepada DPJP atau lengkapi resume medis.",
            "dpjp_query": evidence.get("dpjp_query"),
            "coder_decision": "PENDING_REVIEW",
            "coder_note": "",
        })

    elif status == "contradicted":
        quote_parts = [f["quote"] for f in evidence.get("facts", []) if f.get("quote")]
        quote = " | ".join(quote_parts) if quote_parts else "Tidak ada kutipan tersedia."
        findings.append({
            "rule_id": "EVID-001b",
            "category": "Clinical Evidence",
            "severity": "HIGH",
            "source_type": "AI_EXTRACTED",
            "message": (
                f"Dokumentasi klinis bertentangan dengan kode "
                f"{evidence.get('coded_primary_icd10', claim.get('primary_icd10', ''))}."
            ),
            "source_ref": RULE_META["source_ref"],
            "evidence_quote": quote,
            "recommended_action": "Verifikasi ulang ketepatan kode dengan DPJP sebelum pengajuan.",
            "dpjp_query": evidence.get("dpjp_query"),
            "coder_decision": "PENDING_REVIEW",
            "coder_note": "",
        })

    return findings
