"""Tests for backend/rules/clinical_evidence.py."""
from backend.rules import clinical_evidence as rule

CLAIM = {"claim_id": "CLM-003", "primary_icd10": "J18.9"}


def test_passes_no_evidence():
    findings = rule.evaluate(CLAIM, evidence=None)
    assert findings == []


def test_passes_supported_evidence():
    evidence = {
        "status": "supported",
        "coded_primary_icd10": "J18.9",
        "facts": [{"label": "xray", "value": "infiltrat bilateral", "quote": "Foto thorax: infiltrat bilateral."}],
        "missing_evidence": [],
        "dpjp_query": None,
    }
    findings = rule.evaluate(CLAIM, evidence=evidence)
    assert findings == []


def test_flags_insufficient_evidence():
    evidence = {
        "status": "insufficient",
        "coded_primary_icd10": "J18.9",
        "facts": [{"label": "diagnosis_mention", "value": "susp. BP", "quote": "Assesmen awal: obs febris H3, susp. BP."}],
        "missing_evidence": ["No confirmed radiology finding."],
        "dpjp_query": "Dok, mohon konfirmasi apakah foto thorax tersedia?",
        "analysis_mode": "langflow_live",
    }
    findings = rule.evaluate(CLAIM, evidence=evidence)
    assert len(findings) == 1
    assert findings[0]["rule_id"] == "EVID-001a"
    assert findings[0]["severity"] == "MEDIUM"
    assert findings[0]["dpjp_query"] is not None


def test_flags_contradicted_evidence():
    evidence = {
        "status": "contradicted",
        "coded_primary_icd10": "J18.9",
        "facts": [{"label": "diagnosis", "value": "GEA", "quote": "Resume: GEA tidak spesifik."}],
        "missing_evidence": [],
        "dpjp_query": "Dok, resume menyebut GEA bukan pneumonia.",
        "analysis_mode": "langflow_live",
    }
    findings = rule.evaluate(CLAIM, evidence=evidence)
    assert len(findings) == 1
    assert findings[0]["rule_id"] == "EVID-001b"
    assert findings[0]["severity"] == "HIGH"


def test_all_findings_have_required_schema_fields():
    evidence = {
        "status": "insufficient",
        "coded_primary_icd10": "J18.9",
        "facts": [],
        "missing_evidence": ["No lab result."],
        "dpjp_query": None,
    }
    findings = rule.evaluate(CLAIM, evidence=evidence)
    required_keys = {"rule_id", "category", "severity", "source_type", "message", "source_ref", "evidence_quote"}
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding {f.get('rule_id')} missing keys: {missing}"
