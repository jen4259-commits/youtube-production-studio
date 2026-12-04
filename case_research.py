"""Research-first materials for importing tracker cases into production projects."""

from __future__ import annotations

from case_tracker import CaseRecord

CHECKLIST_ITEMS = (
    ("primary_sources", "Locate original court filings, docket entries, and official records"),
    ("footage_provenance", "Confirm footage source, date, completeness, and chain of custody"),
    ("claim_verification", "Check each tracker claim against primary evidence"),
    ("allegations_vs_findings", "Separate allegations, testimony, court findings, and established facts"),
    ("response", "Seek and record relevant subject or agency responses"),
    ("context", "Check timeline, jurisdiction, legal context, and omitted context"),
    ("rights", "Confirm footage, music, image, and document reuse rights"),
    ("final_review", "Complete editorial, accuracy, and fairness review before publication"),
)

TRACKER_CLAIM_FIELDS = (
    ("category", "Category"),
    ("jurisdiction", "Jurisdiction"),
    ("footage_type", "Primary footage type"),
    ("footage_leads", "Footage / court-cam lead"),
    ("records_leads", "Paper-trail / FOIA lead"),
    ("plot_twist", "Plot twist / contradiction"),
    ("narration_setup", "Narration setup suggestion"),
    ("production_status", "Production status"),
)


def tracker_claims(case: CaseRecord) -> list[dict[str, str]]:
    """Return non-empty tracker fields, explicitly unverified until sourced."""
    return [
        {
            "claim_id": field,
            "field": label,
            "text": value,
            "status": "unverified",
            "source": "",
        }
        for field, label in TRACKER_CLAIM_FIELDS
        if (value := getattr(case, field, "").strip())
    ]


def build_episode_script(case: CaseRecord) -> str:
    """Build a curated intro/body/outro with explicit source and fact-check guardrails."""
    return "\n".join([
        f"EPISODE: {case.name}",
        f"CASE ID: {case.case_id}",
        f"JURISDICTION: {case.jurisdiction or '[confirm jurisdiction]'}",
        "",
        "EDITORIAL STATUS: UNVERIFIED RESEARCH DRAFT — tracker content is unverified. Replace bracketed notes only after checking primary sources.",
        "",
        "CURATED INTRO (record only after replacing the source placeholders)",
        f"Today's episode examines {case.name}, a case associated in the tracker with {case.jurisdiction or '[jurisdiction to confirm]'}.",
        "We will follow the original records and available footage, distinguish claims from findings, and note what the evidence cannot establish.",
        "[Cite the first verified source, date, and page or timestamp. Do not use the tracker summary as proof.]",
        "",
        "1. THE DOCUMENTED TIMELINE",
        "[Build a dated timeline from court records and primary documents. Attribute allegations and testimony to their sources.]",
        "",
        "2. THE RECORD AND THE FOOTAGE",
        f"Tracker footage lead (unverified): {case.footage_leads or '[locate original footage]'}",
        f"Tracker records lead (unverified): {case.records_leads or '[locate primary records]'}",
        "[Confirm provenance, date, completeness, context, and reuse rights. Add source citations and clip timestamps.]",
        "",
        "3. THE QUESTION TO TEST",
        f"Tracker description (unverified; do not narrate as fact): {case.plot_twist or '[formulate a question from verified sources]'}",
        "[Compare accounts fairly. Explain which evidence supports, contradicts, or does not resolve the question.]",
        "",
        "4. CONTEXT AND RESPONSES",
        f"Tracker's optional narration angle (unverified): {case.narration_setup or '[develop after research]'}",
        "[Include relevant legal context and responses from involved parties where available.]",
        "",
        "5. VERIFIED OUTCOME",
        "[Describe only outcomes confirmed by primary records; identify unresolved questions and uncertainty.]",
        "",
        "CURATED OUTRO",
        "The record supports what we have cited here—and no more. Any unresolved details remain unresolved unless primary evidence answers them.",
        "[State the verified outcome and cite the controlling record. Invite viewers to consult the linked primary sources.]",
        "If new records materially change this account, we will update the description and note the correction.",
        "",
        "SOURCE / FACT-CHECK LOG",
        "- Primary record, date, and page / docket reference: [add source]",
        "- Footage source, provenance, and timestamp: [add source]",
        "- Subject / agency response and date: [add source or note no response]",
        "- Reuse permission / license status: [confirm]",
        "- Editor / fact-checker and review date: [complete]",
    ])
