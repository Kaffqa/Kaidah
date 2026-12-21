"""Tests for backend/pii_scrubber.py."""
import backend.pii_scrubber as ps


SAMPLE_PAYLOAD = {
    "claim_id": "CLM-001",
    "patient_name": "Budi Santoso",
    "nik": "3201000000000001",
    "bpjs_number": "0001000000001",
    "medical_record_no": "RM-001024",
    "phone": "081200000001",
    "address": "Jl. Contoh No. 10, Bandung",
    "age_years": 58,
    "gender": "M",
}

SAMPLE_RESUME = "Pasien Budi Santoso, NIK 3201000000000001, BPJS 0001000000001. MRS dengan keluhan sesak."


def test_scrub_masks_all_pii_fields():
    result = ps.scrub(SAMPLE_PAYLOAD)
    mp = result["masked_payload"]
    assert mp["patient_name"] == "[NAME_1]"
    assert mp["nik"] == "[NIK_1]"
    assert mp["bpjs_number"] == "[BPJS_1]"
    assert mp["medical_record_no"] == "[MRN_1]"
    assert mp["phone"] == "[PHONE_1]"
    assert mp["address"] == "[ADDRESS_1]"


def test_scrub_preserves_non_pii_fields():
    result = ps.scrub(SAMPLE_PAYLOAD)
    mp = result["masked_payload"]
    assert mp["claim_id"] == "CLM-001"
    assert mp["age_years"] == 58
    assert mp["gender"] == "M"


def test_scrub_count_matches_fields_present():
    result = ps.scrub(SAMPLE_PAYLOAD)
    # 6 PII fields: name, nik, bpjs, mrn, phone, address.
    assert result["pii_scrubbed_count"] == 6


def test_scrub_types_masked_contains_all_types():
    result = ps.scrub(SAMPLE_PAYLOAD)
    types = result["pii_types_masked"]
    for t in ["NAME", "NIK", "BPJS", "MRN", "PHONE", "ADDRESS"]:
        assert t in types, f"{t} missing from pii_types_masked"


def test_scrub_does_not_mutate_original():
    import copy
    original = copy.deepcopy(SAMPLE_PAYLOAD)
    ps.scrub(SAMPLE_PAYLOAD)
    assert SAMPLE_PAYLOAD == original


def test_scrub_text_masks_nik_in_resume():
    result = ps.scrub(SAMPLE_PAYLOAD, SAMPLE_RESUME)
    masked = result["masked_text"]
    assert "3201000000000001" not in masked
    assert "[NIK_" in masked


def test_scrub_text_masks_bpjs_in_resume():
    result = ps.scrub(SAMPLE_PAYLOAD, SAMPLE_RESUME)
    masked = result["masked_text"]
    assert "0001000000001" not in masked


def test_scrub_empty_payload_returns_zero_count():
    result = ps.scrub({})
    assert result["pii_scrubbed_count"] == 0
    assert result["pii_types_masked"] == []


def test_scrub_text_only_masks_phone():
    result = ps.scrub_text_only("Hubungi kami di 081200000099 untuk informasi.")
    assert "081200000099" not in result["masked_text"]
    assert result["pii_scrubbed_count"] >= 1


def test_scrub_partial_pii_fields():
    # Only name and nik present; others absent or empty.
    partial = {"patient_name": "Wati Rahayu", "nik": "3201000000000033", "age_years": 54}
    result = ps.scrub(partial)
    assert result["pii_scrubbed_count"] == 2
    assert result["masked_payload"]["patient_name"] == "[NAME_1]"
    assert result["masked_payload"]["nik"] == "[NIK_1]"
    assert result["masked_payload"]["age_years"] == 54


def test_scrub_patient_name_in_resume_text_is_masked():
    """Patient name from the payload must be replaced in resume_text before leaving the scrubber."""
    payload = {
        "patient_name": "Budi Santoso",
        "nik": "3201000000000022",
        "age_years": 58,
    }
    resume = "Pasien Budi Santoso masuk dengan keluhan sesak napas."
    result = ps.scrub(payload, resume)
    assert "Budi Santoso" not in result["masked_text"]
    assert "[NAME_1]" in result["masked_text"]


def test_scrub_medical_record_no_in_resume_text_is_masked():
    """Medical record number from the payload must be replaced in resume_text."""
    payload = {
        "patient_name": "Wati Rahayu",
        "medical_record_no": "RM-001003",
        "age_years": 54,
    }
    resume = "No. RM RM-001003. Keluhan utama demam."
    result = ps.scrub(payload, resume)
    assert "RM-001003" not in result["masked_text"]
    assert "[MRN_1]" in result["masked_text"]


def test_scrub_address_in_resume_text_is_masked():
    """Address from the payload must be replaced in resume_text."""
    payload = {
        "patient_name": "Contoh Pasien",
        "address": "Jl. Contoh No. 1 Bogor",
        "age_years": 40,
    }
    resume = "Pasien beralamat di Jl. Contoh No. 1 Bogor, datang ke IGD."
    result = ps.scrub(payload, resume)
    assert "Jl. Contoh No. 1 Bogor" not in result["masked_text"]
    assert "[ADDRESS_1]" in result["masked_text"]


def test_scrub_free_text_rm_pattern_is_masked():
    """RM-XXXXXX pattern in free text must be masked by the MRN regex."""
    result = ps.scrub_text_only("No. RM RM-001024 kunjungan rawat inap.")
    assert "RM-001024" not in result["masked_text"]
    assert result["pii_scrubbed_count"] >= 1
