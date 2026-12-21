"""Tests for backend/rules/ba_rehab.py (generated via Langflow MCP, BA-REHAB-001).

rule_spec source: Kaidah_Regulation_RAG flow (aa6b25cd-a4cb-46d0-8c00-7c0ef6e1dc00)
page_quote: "Tindakan rehabilitasi medik wajib melampirkan lembar protokol terapi dan
             reassessment dari dokter spesialis terkait sebelum klaim diajukan."
"""
from backend.rules import ba_rehab as rule


# --- Positive tests: missing protokol_rehab.pdf triggers HIGH ---

def test_flags_high_9339_missing_attachment():
    claim = {
        "procedures_icd9": ["93.39"],
        "attachments": ["resume_medis.pdf"],
    }
    findings = rule.evaluate(claim)
    assert len(findings) == 1
    assert findings[0]["rule_id"] == "BA-REHAB-001"
    assert findings[0]["severity"] == "HIGH"


def test_flags_high_9311_missing_attachment():
    claim = {
        "procedures_icd9": ["93.11"],
        "attachments": ["resume_medis.pdf"],
    }
    findings = rule.evaluate(claim)
    assert len(findings) == 1
    assert findings[0]["rule_id"] == "BA-REHAB-001"
    assert findings[0]["severity"] == "HIGH"


def test_flags_high_both_rehab_codes_missing_attachment():
    # Both 93.39 and 93.11 present; both should produce a finding each.
    claim = {
        "procedures_icd9": ["93.39", "93.11"],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    assert len(findings) == 2
    ids = [f["rule_id"] for f in findings]
    assert ids == ["BA-REHAB-001", "BA-REHAB-001"]


def test_flags_high_no_attachments_at_all():
    claim = {
        "procedures_icd9": ["93.39"],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    assert len(findings) == 1
    assert findings[0]["severity"] == "HIGH"


def test_finding_evidence_quote_matches_page_quote():
    claim = {
        "procedures_icd9": ["93.39"],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    assert findings[0]["evidence_quote"] == rule.RULE_META["page_quote"]


# --- Negative tests: attachment present or unrelated procedure passes ---

def test_passes_9339_with_protokol_rehab():
    claim = {
        "procedures_icd9": ["93.39"],
        "attachments": ["resume_medis.pdf", "protokol_rehab.pdf"],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_passes_9311_with_protokol_rehab():
    claim = {
        "procedures_icd9": ["93.11"],
        "attachments": ["protokol_rehab.pdf"],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_passes_unrelated_procedure_no_attachment():
    # 87.44 (chest X-ray) has no rehab requirement.
    claim = {
        "procedures_icd9": ["87.44"],
        "attachments": ["resume_medis.pdf"],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_passes_no_procedures():
    claim = {
        "procedures_icd9": [],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_passes_missing_procedures_key():
    claim = {"attachments": ["resume_medis.pdf"]}
    findings = rule.evaluate(claim)
    assert findings == []


# --- Schema validation ---

def test_all_findings_have_required_schema_fields():
    claim = {
        "procedures_icd9": ["93.39"],
        "attachments": [],
    }
    findings = rule.evaluate(claim)
    required_keys = {
        "rule_id", "category", "severity", "source_type",
        "message", "source_ref", "evidence_quote",
        "recommended_action", "dpjp_query", "coder_decision",
    }
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding missing keys: {missing}"
        assert f["coder_decision"] == "PENDING_REVIEW"
        assert f["source_type"] == "DETERMINISTIC"


def test_rule_meta_has_needs_review_status():
    assert rule.RULE_META["review_status"] == "needs_review"
    assert rule.REVIEW_STATUS == "needs_review"


def test_rule_meta_has_all_required_fields():
    required = {
        "rule_id", "title", "category", "source_type", "source_ref",
        "regulation_ref", "page_quote", "applies_to",
        "required_attachments", "severity", "review_status",
    }
    missing = required - rule.RULE_META.keys()
    assert not missing, f"RULE_META missing fields: {missing}"
