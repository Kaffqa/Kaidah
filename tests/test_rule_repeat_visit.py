"""Tests for backend/rules/repeat_visit.py."""
from backend.rules import repeat_visit as rule


def test_passes_no_previous_discharge():
    claim = {"admission_date": "2026-12-01", "previous_discharge_date": None}
    findings = rule.evaluate(claim)
    assert findings == []


def test_passes_gap_exactly_7_days():
    # Threshold is < 7 days; exactly 7 days should not flag.
    claim = {
        "admission_date": "2026-12-07",
        "previous_discharge_date": "2026-11-30",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "READM-001" not in ids


def test_passes_gap_more_than_7_days():
    claim = {
        "admission_date": "2026-12-15",
        "previous_discharge_date": "2026-11-28",
    }
    findings = rule.evaluate(claim)
    assert findings == []


def test_flags_gap_3_days():
    claim = {
        "admission_date": "2026-12-01",
        "previous_discharge_date": "2026-11-28",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "READM-001" in ids


def test_flags_gap_0_days_same_day_readmit():
    claim = {
        "admission_date": "2026-12-01",
        "previous_discharge_date": "2026-12-01",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "READM-001" in ids


def test_flags_gap_6_days():
    claim = {
        "admission_date": "2026-12-07",
        "previous_discharge_date": "2026-12-01",
    }
    findings = rule.evaluate(claim)
    ids = [f["rule_id"] for f in findings]
    assert "READM-001" in ids


def test_all_findings_have_required_schema_fields():
    claim = {
        "admission_date": "2026-12-01",
        "previous_discharge_date": "2026-11-28",
    }
    findings = rule.evaluate(claim)
    required_keys = {"rule_id", "category", "severity", "source_type", "message", "source_ref", "evidence_quote"}
    for f in findings:
        missing = required_keys - f.keys()
        assert not missing, f"Finding {f.get('rule_id')} missing keys: {missing}"
