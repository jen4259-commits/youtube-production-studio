"""The Other Side editorial review: fail-closed checklist, not an automated fact checker.

Run: python diamond_editorial_integrity.py template
     python diamond_editorial_integrity.py check review.json final.mp4

Standalone review tool. Does not publish or modify files. An approval is tied
to the bytes of the reviewed render; external changes in case status must
also trigger a new review. Existing publication and technical gates remain.
"""
import argparse
import hashlib
import json
from pathlib import Path

CHECKS = {
    "prosecution_position": "Material prosecution arguments fairly represented",
    "defense_position": "Material defense arguments fairly represented; missing records disclosed",
    "legal_accuracy": "Jurisdiction, law, burden, rights and procedural posture verified",
    "law_at_incident_date": "Applicable historical law, effective dates and controlling authority verified",
    "current_law_and_precedent": "Current statutes, later rulings and subsequent treatment checked immediately before release",
    "material_changes_and_interpretations": "Material changes reconciled with final cut; binding authority, disputed interpretations and public opinion distinguished",
    "victim_dignity": "Victims and families treated respectfully",
    "claim_classification": "Allegations, arguments, evidence, findings and inferences distinguished",
    "evidence_context": "Evidence context, contradictions and admissibility reviewed",
    "edit_integrity": "No misleading edits; reconstructions and fictional hosts labeled",
    "citations": "Original sources and legal citations verified with locators",
    "case_status": "Outcome, appeal and current case status verified",
    "attorney_respect": "Counsel assessed without ridicule or guilt by association",
    "corrections": "Subsequent developments and required corrections reviewed",
    "rights_privacy": "Rights, redaction and sensitive information reviewed",
    "marketing_context": "Titles, descriptions, thumbnails and derivative clips separately reviewed",
    "final_playback": "Exact final cut inspected by a human",
}

def template():
    return {
        "policy_version": "2026-12-06",
        "case_id": "",
        "render_sha256": "",
        "case_status_as_of": "",
        "checks": {key: {"status": "pending", "reviewer": "", "rationale": "",
                         "source_refs": []} for key in CHECKS},
        "producer_approval": {"approved": False, "reviewer": "", "render_sha256": ""}
    }

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def validate(review, render_sha256):
    """Check completeness and render binding; never certify factual truth."""
    if not isinstance(review, dict):
        return ["Review must be a JSON object."]
    errors = []
    if review.get("policy_version") != "2026-12-06":
        errors.append("Missing or unsupported policy version.")
    if not nonempty(review.get("case_id")) or not nonempty(review.get("case_status_as_of")):
        errors.append("Case ID and case-status as-of date required.")
    if review.get("render_sha256") != render_sha256:
        errors.append("Review does not match the exact render.")
    checks = review.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    for key, label in CHECKS.items():
        item = checks.get(key)
        if not isinstance(item, dict):
            errors.append(f"{key}: missing review — {label}")
            continue
        refs = item.get("source_refs")
        if (item.get("status") != "passed" or not nonempty(item.get("reviewer"))
                or not nonempty(item.get("rationale"))
                or not isinstance(refs, list) or not refs
                or not all(nonempty(ref) for ref in refs)):
            errors.append(f"{key}: requires human-reviewed pass, rationale and references — {label}")
    approval = review.get("producer_approval")
    if (not isinstance(approval, dict) or approval.get("approved") is not True
            or not nonempty(approval.get("reviewer"))
            or approval.get("render_sha256") != render_sha256):
        errors.append("Executive producer approval for this exact render is required.")
    return errors

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("template")
    check = commands.add_parser("check")
    check.add_argument("review")
    check.add_argument("render")
    args = parser.parse_args()
    if args.command == "template":
        print(json.dumps(template(), indent=2))
        return 0
    try:
        review = json.loads(Path(args.review).read_text(encoding="utf-8"))
        errors = validate(review, file_sha256(args.render))
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    print(json.dumps({"review_complete": not errors, "blockers": errors,
                      "publication_authorized": False,
                      "note": "Completeness only; existing publication gates and human judgment remain mandatory."}, indent=2))
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
