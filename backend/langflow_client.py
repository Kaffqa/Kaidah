"""Langflow clinical evidence extractor client with 20s timeout and offline fallback."""
import json
import os
from urllib import request, error as urllib_error

# Loaded at import time so tests can monkeypatch os.environ without side effects.
_DEFAULT_TIMEOUT = 20  # seconds; per AGENTS.md hard limit


def _env(key: str) -> str:
    return os.environ.get(key, "").strip()


def _headers(api_key: str) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
    return headers


def call_clinical_flow(masked_text: str, claim: dict) -> dict:
    """Send anonymized resume text to the Langflow clinical evidence flow.

    Returns clinical_evidence dict on success, or fallback dict when offline/unconfigured.
    Timeout is capped at 20s per AGENTS.md.
    """
    server_url = _env("LANGFLOW_SERVER_URL") or "http://127.0.0.1:7860"
    api_key = _env("LANGFLOW_API_KEY")
    flow_id = _env("LANGFLOW_CLINICAL_FLOW_ID")

    if not flow_id:
        return _fallback("LANGFLOW_CLINICAL_FLOW_ID not configured.")

    # Build input that excludes raw PII; masked_text has already been scrubbed.
    secondary = ", ".join(claim.get("secondary_icd10", []) or []) or "none"
    procedures = ", ".join(claim.get("procedures_icd9", []) or []) or "none"
    formatted_input = (
        f"coded_primary_icd10: {claim.get('primary_icd10', '')}\n"
        f"secondary_icd10: {secondary}\n"
        f"procedures_icd9: {procedures}\n"
        f"discharge_summary:\n{masked_text or ''}"
    )
    payload = {
        "input_value": formatted_input,
        "output_type": "chat",
        "input_type": "chat",
    }

    url = f"{server_url}/api/v1/run/{flow_id}?stream=false"
    data = json.dumps(payload).encode("utf-8")

    try:
        req = request.Request(url, data=data, headers=_headers(api_key), method="POST")
        with request.urlopen(req, timeout=_DEFAULT_TIMEOUT) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return _parse_response(body)
    except urllib_error.URLError as exc:
        return _fallback(f"Langflow tidak dapat dijangkau: {exc}")
    except TimeoutError:
        return _fallback("Langflow timeout setelah 20 detik.")
    except Exception as exc:
        return _fallback(f"Kesalahan tak terduga: {exc}")


def _parse_response(body: dict) -> dict:
    """Extract the structured clinical evidence JSON from Langflow response envelope."""
    try:
        # Langflow /run response: outputs[0].outputs[0].results.message.text
        text = (
            body["outputs"][0]["outputs"][0]["results"]["message"]["text"]
        ).strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()
        evidence = json.loads(text)
        evidence["analysis_mode"] = "langflow_live"
        return evidence
    except (KeyError, IndexError, json.JSONDecodeError, TypeError):
        # Return raw text as a fallback rather than crashing the audit.
        return _fallback("Langflow response format tidak dikenali.")


def _fallback(reason: str) -> dict:
    """Standard deterministic_fallback payload when Langflow is unavailable."""
    return {
        "analysis_mode": "deterministic_fallback",
        "status": "unavailable",
        "fallback_reason": reason,
        "facts": [],
        "missing_evidence": [],
        "dpjp_query": None,
    }
