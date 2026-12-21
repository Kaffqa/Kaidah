"""Schema validation tests: every finding from rule_engine must have required fields."""
import json
from pathlib import Path

import pytest
from backend import rule_engine

DATA_DIR = Path(__file__).parent.parent / "backend" / "data"

REQUIRED_FINDING_KEYS = {
    "rule_id",
    "category",
    "severity",
    "source_type",
    "message",
    "source_ref",
    "evidence_quote",
    "recommended_action",
    "dpjp_query",
    "coder_decision",
}

VALID_SEVERITIES = {"HIGH", "MEDIUM", "LOW"}
VALID_SOURCE_TYPES = {"DETERMINISTIC", "AI_EXTRACTED"}
VALID_DECISIONS = {"PENDING_REVIEW", "APPROVED", "REJECTED"}


def _load_case(filename: str) -> dict:
    with open(DATA_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("case_file", [
    "case_01_clean.json",
    "case_02_deterministic_high.json",
    "case_03_evidence_gap.json",
])
def test_all_findings_schema_valid(case_file):
    claim = _load_case(case_file)
    result = rule_engine.run(claim, evidence=None)
    findings = result["findings"]
    for f in findings:
        missing = REQUIRED_FINDING_KEYS - f.keys()
        assert not missing, f"[{case_file}] Finding {f.get('rule_id')} missing keys: {missing}"
        assert f["severity"] in VALID_SEVERITIES, f"Invalid severity: {f['severity']}"
        assert f["source_type"] in VALID_SOURCE_TYPES, f"Invalid source_type: {f['source_type']}"
        assert f["coder_decision"] in VALID_DECISIONS, f"Invalid coder_decision: {f['coder_decision']}"


def test_case_01_expected_low_risk():
    """Case 1 (clean) should produce LOW overall risk with no HIGH/MEDIUM findings."""
    claim = _load_case("case_01_clean.json")
    result = rule_engine.run(claim, evidence=None)
    high_or_medium = [f for f in result["findings"] if f["severity"] in {"HIGH", "MEDIUM"}]
    assert result["overall_risk"] == "LOW", f"Expected LOW, got {result['overall_risk']}. Findings: {high_or_medium}"


def test_case_02_expected_high_risk():
    """Case 2 must produce HIGH overall risk (repeat visit + ICD conflict + missing attachment)."""
    claim = _load_case("case_02_deterministic_high.json")
    result = rule_engine.run(claim, evidence=None)
    assert result["overall_risk"] == "HIGH", f"Expected HIGH, got {result['overall_risk']}. Findings: {result['findings']}"


def test_case_02_has_readmission_finding():
    claim = _load_case("case_02_deterministic_high.json")
    result = rule_engine.run(claim, evidence=None)
    ids = [f["rule_id"] for f in result["findings"]]
    assert "READM-001" in ids, f"READM-001 not found. Findings: {ids}"


def test_case_02_has_gender_mismatch_or_excludes_finding():
    claim = _load_case("case_02_deterministic_high.json")
    result = rule_engine.run(claim, evidence=None)
    ids = [f["rule_id"] for f in result["findings"]]
    # Case 02 has O80 on a male patient (ICD-GEN-003) and J18.9 missing attachment (ATTACH-001a).
    assert "ICD-GEN-003" in ids or "ICD-EXC-002" in ids, f"Expected demographic or excludes finding. Findings: {ids}"


def test_case_02_has_missing_attachment_finding():
    claim = _load_case("case_02_deterministic_high.json")
    result = rule_engine.run(claim, evidence=None)
    ids = [f["rule_id"] for f in result["findings"]]
    assert "ATTACH-001a" in ids, f"ATTACH-001a not found. Findings: {ids}"


def test_case_03_has_missing_rehab_attachment():
    """BA-REHAB-001 (not ATTACH-001b) should appear for case_03 after dedup."""
    claim = _load_case("case_03_evidence_gap.json")
    result = rule_engine.run(claim, evidence=None)
    ids = [f["rule_id"] for f in result["findings"]]
    assert "BA-REHAB-001" in ids, f"BA-REHAB-001 not found. Findings: {ids}"
    assert "ATTACH-001b" not in ids, f"Duplicate ATTACH-001b should be deduped. Findings: {ids}"


def test_rule_engine_returns_elapsed_ms():
    claim = _load_case("case_01_clean.json")
    result = rule_engine.run(claim, evidence=None)
    assert "elapsed_ms" in result
    assert isinstance(result["elapsed_ms"], int)
    assert result["elapsed_ms"] >= 0
