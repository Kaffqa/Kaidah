"""Runs all deterministic rule modules and merges clinical evidence findings."""
import importlib
import time
from pathlib import Path
from types import ModuleType

# Explicit ordered list ensures consistent evaluation order.
_RULE_MODULE_NAMES = [
    "backend.rules.icd_validity",
    "backend.rules.age_gender_los",
    "backend.rules.repeat_visit",
    "backend.rules.required_attachments",
    "backend.rules.clinical_evidence",
]

# Cache loaded modules so each request does not re-import.
_LOADED: dict[str, ModuleType] = {}


def _load_modules() -> list[ModuleType]:
    modules = []
    for name in _RULE_MODULE_NAMES:
        if name not in _LOADED:
            _LOADED[name] = importlib.import_module(name)
        modules.append(_LOADED[name])
    # Also discover any ba_*.py modules added by the Rule-as-Code pipeline.
    rules_dir = Path(__file__).parent / "rules"
    for path in sorted(rules_dir.glob("ba_*.py")):
        mod_name = f"backend.rules.{path.stem}"
        if mod_name not in _LOADED:
            _LOADED[mod_name] = importlib.import_module(mod_name)
        if _LOADED[mod_name] not in modules:
            modules.append(_LOADED[mod_name])
    return modules


def _severity_rank(sev: str) -> int:
    return {"HIGH": 2, "MEDIUM": 1, "LOW": 0}.get(sev, 0)


def _overall_risk(findings: list[dict]) -> str:
    if any(f["severity"] == "HIGH" for f in findings):
        return "HIGH"
    if any(f["severity"] == "MEDIUM" for f in findings):
        return "MEDIUM"
    return "LOW"


def _deduplicate(findings: list[dict]) -> list[dict]:
    """Remove generic ATTACH-001b findings superseded by a richer ba_*.py finding.

    When a Rule-as-Code module (e.g. BA-REHAB-001) already flags the exact same
    (procedure_code, required_attachment) pair that ATTACH-001b would flag, keep
    the ba_*.py finding (which carries the regulation page_quote and needs_review
    label) and drop the duplicate generic entry.

    Token comparison uses only the message field (not evidence_quote) to avoid
    spurious matches from the claim's existing attachment list in evidence_quote.
    """
    ba_tokens: set[str] = set()

    for f in findings:
        if not f.get("rule_id", "").startswith("BA-"):
            continue
        for token in _extract_code_tokens(f.get("message", "")):
            ba_tokens.add(token)

    if not ba_tokens:
        return findings

    deduped = []
    for f in findings:
        if f.get("rule_id") != "ATTACH-001b":
            deduped.append(f)
            continue
        # Tokens that identify what ATTACH-001b is flagging (message field only).
        tokens = _extract_code_tokens(f.get("message", ""))
        # Drop if every token is already covered by a ba_*.py finding.
        if tokens and tokens.issubset(ba_tokens):
            continue
        deduped.append(f)
    return deduped


def _extract_code_tokens(text: str) -> set[str]:
    """Return a set of ICD-9-CM codes and attachment filenames found in text."""
    import re
    tokens: set[str] = set()
    # ICD-9-CM codes like 93.39, 93.11
    tokens.update(re.findall(r"\b\d{2}\.\d{1,2}\b", text))
    # Attachment filenames like protokol_rehab.pdf
    tokens.update(re.findall(r"\b[\w-]+\.pdf\b", text))
    return tokens


def run(claim: dict, evidence: dict | None = None) -> dict:
    """Run all loaded rules against claim + optional Langflow evidence output.

    Returns the standard audit result dict matching audit_finding.json schema.
    """
    start = time.monotonic()
    findings: list[dict] = []

    for module in _load_modules():
        try:
            results = module.evaluate(claim, evidence)
            if results:
                findings.extend(results)
        except Exception as exc:
            # Rule failure should not crash the audit; surface as a LOW meta-finding.
            findings.append({
                "rule_id": "ENGINE-ERROR",
                "category": "Engine",
                "severity": "LOW",
                "source_type": "DETERMINISTIC",
                "message": f"Kesalahan internal pada modul {module.__name__}: {exc}",
                "source_ref": "Internal Rule Engine",
                "evidence_quote": "",
                "recommended_action": "Laporkan ke tim teknis.",
                "dpjp_query": None,
                "coder_decision": "PENDING_REVIEW",
                "coder_note": "",
            })

    findings = _deduplicate(findings)

    # Sort: HIGH first, then MEDIUM, then LOW.
    findings.sort(key=lambda f: _severity_rank(f.get("severity", "LOW")), reverse=True)

    elapsed_ms = round((time.monotonic() - start) * 1000)
    return {
        "overall_risk": _overall_risk(findings),
        "findings": findings,
        "elapsed_ms": elapsed_ms,
    }


def list_rules() -> list[dict]:
    """Return RULE_META from every loaded rule module for the /rules endpoint."""
    rules = []
    for module in _load_modules():
        meta = getattr(module, "RULE_META", None)
        if meta:
            rules.append(meta)
    return rules


def reload_modules() -> None:
    """Force a reload of all cached modules (useful after Bob adds new ba_*.py files)."""
    _LOADED.clear()
