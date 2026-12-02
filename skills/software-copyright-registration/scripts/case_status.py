"""Initialize a private case record or verify its next action and QA bindings."""

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path


REQUIRED_FACTS = ("name", "version", "rights_holder", "development", "acquisition",
                  "completion_date", "publication")
REQUIRED_MATERIALS = ("source_pdf", "manual_pdf", "form_draft")
ROUNDS = ("facts", "rendering", "handoff")
PORTAL_STATES = ("unknown", "not-submitted", "draft", "submitted", "accepted", "supplement", "certified")
RULE_STATES = ("unknown", "audit-only", "preparation-allowed")


def new_case():
    return {
        "facts": dict.fromkeys((*REQUIRED_FACTS, "publication_date"), ""),
        "facts_evidence": "",
        "baseline_evidence": "",
        "rules": {"mode": "unknown", "evidence": "", "tool_use_compatible": False},
        "materials": dict.fromkeys(REQUIRED_MATERIALS, ""),
        "signature_evidence": "",
        "qa": {},
        "portal": {"state": "unknown", "evidence": "", "supplement_due": ""},
    }


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def verified_path(root, value):
    if isinstance(value, str) and value.strip():
        path = root / value
        if path.is_file() and path.stat().st_size:
            return path
    return None


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def check(case, root, today):
    facts = case["facts"]
    rules = case["rules"]
    portal = case["portal"]
    state = portal["state"]
    mode = rules["mode"]
    if state not in PORTAL_STATES or mode not in RULE_STATES:
        raise ValueError("invalid status")

    gaps = []

    def require_file(label, value):
        path = verified_path(root, value)
        if path is None:
            gaps.append(label)
        return path

    facts_gaps = [
        f"facts.{key}" for key in REQUIRED_FACTS
        if not isinstance(facts.get(key), str) or not facts[key].strip()
    ]
    completed = iso_date(facts.get("completion_date"))
    publication = facts.get("publication")
    published = iso_date(facts.get("publication_date"))
    if not completed or completed > today:
        facts_gaps.append("completion_date_invalid")
    if publication == "published":
        if not published or published > today or (completed and published < completed):
            facts_gaps.append("publication_date_invalid")
    elif publication != "unpublished" or facts.get("publication_date"):
        facts_gaps.append("publication_state_invalid")
    gaps.extend(facts_gaps)
    fact_note = require_file("facts_evidence", case.get("facts_evidence"))
    baseline = require_file("baseline_evidence", case.get("baseline_evidence"))

    rule_note = require_file("rules.evidence", rules.get("evidence"))
    compatible = (mode != "unknown" and rule_note is not None
                  and rules.get("tool_use_compatible") is True)
    if not compatible:
        gaps.append("rules.declaration_not_verified_or_incompatible")

    materials = case["materials"]
    hashes = {}
    for key in sorted(set(materials) | set(REQUIRED_MATERIALS)):
        file = require_file(f"materials.{key}", materials.get(key))
        if file is not None:
            hashes[key] = digest(file)

    fingerprint = None
    if compatible and not facts_gaps and fact_note and baseline and len(hashes) == len(materials) and all(
        key in hashes for key in REQUIRED_MATERIALS
    ):
        payload = {
            "facts": facts,
            "facts_evidence": digest(fact_note),
            "baseline_evidence": digest(baseline),
            "rules_evidence": digest(rule_note),
            "materials": hashes,
        }
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        fingerprint = hashlib.sha256(canonical).hexdigest()

    signature = require_file("signature_evidence", case.get("signature_evidence"))
    signatures_payload = f"{fingerprint}:{digest(signature)}" if fingerprint and signature else None
    handoff_fingerprint = (
        hashlib.sha256(signatures_payload.encode("ascii")).hexdigest() if signatures_payload else None
    )

    qa = {}
    for round_id in ROUNDS:
        result = case["qa"].get(round_id, {})
        expected = handoff_fingerprint if round_id == "handoff" else fingerprint
        passed = (expected is not None and result.get("result") == "pass"
                  and result.get("fingerprint") == expected
                  and verified_path(root, result.get("evidence")) is not None)
        qa[round_id] = "pass" if passed else "pending"
        if not passed:
            gaps.append(f"qa.{round_id}")

    portal_verified = state != "unknown" and require_file("portal.evidence", portal.get("evidence")) is not None
    if state == "unknown":
        gaps.append("portal.state_unverified")
    due = iso_date(portal.get("supplement_due")) if state == "supplement" else None
    if state == "supplement" and due is None:
        gaps.append("portal.supplement_due")

    if portal_verified and state in ("submitted", "accepted", "supplement", "certified"):
        next_action = {
            "submitted": "check_acceptance", "accepted": "check_review",
            "supplement": "verify_notice_and_prepare_correction", "certified": "verify_certificate",
        }[state]
    elif state != "unknown" and not portal_verified:
        next_action = "verify_portal_status"
    elif not compatible:
        next_action = "verify_portal_declaration" if portal_verified else "verify_portal_declaration_and_status"
    elif facts_gaps or not fact_note or not baseline:
        next_action = "verify_facts_and_baseline"
    elif fingerprint is None:
        next_action = "prepare_or_recover_materials"
    elif qa["facts"] != "pass" or qa["rendering"] != "pass":
        next_action = "review_facts" if qa["facts"] != "pass" else "review_rendering"
    elif not signature:
        next_action = "confirm_portal_then_prepare_signature"
    elif qa["handoff"] != "pass":
        next_action = "review_handoff"
    else:
        next_action = "confirm_portal_then_submit"

    return {
        "next_action": next_action,
        "portal_state": state if portal_verified else "unverified",
        "rules_mode": mode,
        "supplement_due": due.isoformat() if due else None,
        "supplement_deadline_passed": due < today if due else None,
        "gaps": sorted(set(gaps)),
        "fingerprint": fingerprint,
        "handoff_fingerprint": handoff_fingerprint,
        "qa": qa,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "check"))
    parser.add_argument("case", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    parser.add_argument("--offline", action="store_true",
                        help="Keep portal or applicant actions pending while preparing locally.")
    args = parser.parse_args()
    try:
        if args.action == "init":
            with args.case.open("x", encoding="utf-8") as stream:
                json.dump(new_case(), stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            return 0
        case = json.loads(args.case.read_text(encoding="utf-8-sig"))
        result = check(case, args.case.resolve().parent, args.as_of)
        if args.offline or case.get("intake", {}).get("user_portal_actions_deferred") is True:
            result["normal_workflow_action"] = result["next_action"]
            result["next_action"] = "review_local_evidence_only"
            result["portal_actions_deferred"] = True
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 1 if result["gaps"] else 0
    except (OSError, TypeError, KeyError, ValueError, AttributeError):
        print("Cannot read or create case record. Check schema, path and existing destination.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
