"""FastAPI endpoint tests using TestClient."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app, raise_server_exceptions=True)

DATA_DIR = Path(__file__).parent.parent / "backend" / "data"


@pytest.fixture(autouse=True)
def _isolate_from_live_langflow(monkeypatch):
    # Keep endpoint tests fast and deterministic regardless of whether Langflow is running.
    monkeypatch.setenv("LANGFLOW_CLINICAL_FLOW_ID", "")


def _load_case(filename: str) -> dict:
    with open(DATA_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


# --- /health ---

def test_health_returns_ok():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"


# --- /samples ---

def test_samples_returns_three_cases():
    res = client.get("/samples")
    assert res.status_code == 200
    data = res.json()
    assert len(data["samples"]) == 3


def test_samples_contain_claim_and_resume():
    res = client.get("/samples")
    for sample in res.json()["samples"]:
        assert "claim" in sample
        assert "resume_text" in sample
        assert "id" in sample
        assert "label" in sample


# --- /rules ---

def test_rules_returns_list():
    res = client.get("/rules")
    assert res.status_code == 200
    data = res.json()
    assert "rules" in data
    assert isinstance(data["rules"], list)
    assert len(data["rules"]) >= 5


def test_rules_have_required_meta_fields():
    res = client.get("/rules")
    required = {"rule_id", "category", "source_type", "source_ref", "review_status"}
    for rule in res.json()["rules"]:
        missing = required - rule.keys()
        assert not missing, f"Rule {rule.get('rule_id')} missing meta fields: {missing}"


# --- /audit ---

def test_audit_case_01_returns_low_risk():
    claim = _load_case("case_01_clean.json")
    res = client.post("/audit", json={"claim": claim, "resume_text": ""})
    assert res.status_code == 200
    data = res.json()
    assert data["overall_risk"] == "LOW"
    assert data["pii_scrubbed_count"] > 0


def test_audit_case_02_returns_high_risk():
    claim = _load_case("case_02_deterministic_high.json")
    res = client.post("/audit", json={"claim": claim, "resume_text": ""})
    assert res.status_code == 200
    data = res.json()
    assert data["overall_risk"] == "HIGH"


def test_audit_response_has_required_fields():
    claim = _load_case("case_01_clean.json")
    res = client.post("/audit", json={"claim": claim})
    assert res.status_code == 200
    data = res.json()
    for key in ["claim_id", "overall_risk", "analysis_mode", "pii_scrubbed_count", "pii_types_masked", "findings"]:
        assert key in data, f"Missing key: {key}"


def test_audit_analysis_mode_is_fallback_when_langflow_down():
    # Langflow is not running in test environment.
    claim = _load_case("case_01_clean.json")
    res = client.post("/audit", json={"claim": claim})
    data = res.json()
    assert data["analysis_mode"] == "deterministic_fallback"


def test_audit_pii_fields_not_in_findings():
    # Findings should not contain raw PII from the claim.
    claim = _load_case("case_02_deterministic_high.json")
    res = client.post("/audit", json={"claim": claim})
    data = res.json()
    pii_values = ["Budi Santoso", "3201000000000022", "0001000000022", "RM-001002"]
    findings_text = json.dumps(data["findings"])
    for pii in pii_values:
        assert pii not in findings_text, f"PII value '{pii}' found in findings output"


def test_audit_bad_json_returns_400():
    res = client.post(
        "/audit",
        content=b"not json at all",
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == 400


def test_audit_case_03_flags_missing_rehab_attachment():
    """BA-REHAB-001 must appear; ATTACH-001b must be deduplicated away when covered."""
    claim = _load_case("case_03_evidence_gap.json")
    res = client.post("/audit", json={"claim": claim})
    data = res.json()
    ids = [f["rule_id"] for f in data["findings"]]
    assert "BA-REHAB-001" in ids, f"BA-REHAB-001 not found. findings: {ids}"
    # ATTACH-001b for the same procedure/attachment should be deduplicated.
    assert "ATTACH-001b" not in ids, (
        f"Duplicate ATTACH-001b present alongside BA-REHAB-001. findings: {ids}"
    )


def test_deduplication_keeps_ba_rule_not_attach_001b():
    """Engine dedup: BA-REHAB-001 supersedes ATTACH-001b for 93.39/protokol_rehab.pdf."""
    claim = _load_case("case_03_evidence_gap.json")
    res = client.post("/audit", json={"claim": claim})
    data = res.json()
    findings = data["findings"]
    ba_ids = [f["rule_id"] for f in findings if f["rule_id"].startswith("BA-")]
    generic_attach_b = [f for f in findings if f["rule_id"] == "ATTACH-001b"]
    # At least one BA rule must be present.
    assert ba_ids, "No BA-* rule findings found."
    # No ATTACH-001b covering the same procedure as any BA rule.
    assert not generic_attach_b, (
        f"ATTACH-001b found alongside BA rules. Dedup failed: {[f['rule_id'] for f in findings]}"
    )


# --- sanitized_claim_summary ---

def test_audit_includes_sanitized_claim_summary():
    """sanitized_claim_summary must be present and must not contain any raw PII fields."""
    claim = _load_case("case_02_deterministic_high.json")
    res = client.post("/audit", json={"claim": claim})
    assert res.status_code == 200
    data = res.json()
    assert "sanitized_claim_summary" in data, "sanitized_claim_summary missing from /audit response"

    summary = data["sanitized_claim_summary"]
    # Verify non-PII fields are present.
    assert "age_years" in summary
    assert "gender" in summary
    assert "primary_icd10" in summary

    # Verify PII fields are NEVER included.
    pii_fields = ["patient_name", "nik", "bpjs_number", "medical_record_no", "phone", "address"]
    for field in pii_fields:
        assert field not in summary, f"PII field '{field}' found in sanitized_claim_summary"

    # Verify raw PII values are not present anywhere in the summary JSON.
    summary_text = str(summary)
    pii_values = ["Budi Santoso", "3201000000000022", "0001000000022", "RM-001002"]
    for val in pii_values:
        assert val not in summary_text, f"PII value '{val}' leaked into sanitized_claim_summary"


# --- /export ---

def test_export_returns_json_with_findings():
    claim = _load_case("case_02_deterministic_high.json")
    # First audit, then export the result.
    audit_res = client.post("/audit", json={"claim": claim})
    audit_data = audit_res.json()
    export_res = client.post("/export", json=audit_data)
    assert export_res.status_code == 200
    exported = export_res.json()
    assert "findings" in exported
    assert "claim_id" in exported
