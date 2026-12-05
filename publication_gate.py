from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from safety_schema import ExportMode, ReviewStatus, SafetyReview, Severity


class GateCode(StrEnum):
    PROJECT_INVALID = "project_invalid"
    MISSING_MEDIA = "missing_media"
    RESTRICTED_ASSET = "restricted_asset"
    RIGHTS_UNRESOLVED = "rights_unresolved"
    MISSING_CITATION = "missing_citation"
    UNLABELED_UNVERIFIED_CLAIM = "unlabeled_unverified_claim"
    PLACEHOLDER_CONTENT = "placeholder_content"
    REDACTION_UNRESOLVED = "redaction_unresolved"
    REDACTION_INVALID = "redaction_invalid"
    TRACKING_FAILED = "tracking_failed"
    MISSING_ATTRIBUTION = "missing_attribution"
    TIMING_ESTIMATED = "timing_estimated"
    NARRATION_NOT_MIXED = "narration_not_mixed"
    CAPTION_QC_FAILED = "caption_qc_failed"
    AUDIO_QC_FAILED = "audio_qc_failed"
    VIDEO_QC_FAILED = "video_qc_failed"


@dataclass(slots=True)
class GateIssue:
    code: str
    severity: str
    area: str
    message: str
    record_id: str | None = None
    remediation: str = ""


@dataclass(slots=True)
class GateResult:
    mode: str
    allowed: bool
    issues: list[GateIssue] = field(default_factory=list)
    required_watermark: str | None = None

    @property
    def blockers(self) -> list[GateIssue]:
        return [x for x in self.issues if x.severity == Severity.BLOCKING.value]


class PublicationGate:
    """Validates a project-like dict. It does not mutate project data."""

    CLEARED_RIGHTS = {"user_owned", "licensed", "public_domain", "permission_obtained"}
    PROHIBITED_RIGHTS = {"restricted", "do_not_use"}
    VERIFIED_CLAIMS = {"verified"}
    LABELED_NONFINAL_CLAIMS = {"partially_verified", "disputed", "unverified"}

    def validate(self, project: dict[str, Any], safety: SafetyReview, mode: ExportMode) -> GateResult:
        issues: list[GateIssue] = []
        self._validate_assets(project, mode, issues)
        self._validate_claims(project, mode, issues)
        self._validate_content(project, mode, issues)
        self._validate_redactions(safety, mode, issues)
        self._validate_warnings(safety, mode, issues)
        self._validate_qc(project, mode, issues)
        blockers = [x for x in issues if x.severity == Severity.BLOCKING.value]
        return GateResult(
            mode=mode.value,
            allowed=not blockers,
            issues=issues,
            required_watermark="INTERNAL REVIEW - NOT FOR PUBLICATION" if mode == ExportMode.REVIEW else None,
        )

    def _severity(self, mode: ExportMode, publication_blocking: bool = True) -> str:
        if mode == ExportMode.PUBLICATION and publication_blocking:
            return Severity.BLOCKING.value
        return Severity.WARNING.value

    def _validate_assets(self, project, mode, issues):
        for asset in project.get("assets", []):
            aid = asset.get("id")
            path = asset.get("managed_copy_path") or asset.get("external_original_path")
            if path and not Path(path).expanduser().exists():
                issues.append(GateIssue(GateCode.MISSING_MEDIA.value, Severity.BLOCKING.value, "asset", f"Media file is missing: {path}", aid, "Relink the asset or remove it from approved scenes."))
            rights = asset.get("rights_status", "unknown")
            if rights in self.PROHIBITED_RIGHTS:
                issues.append(GateIssue(GateCode.RESTRICTED_ASSET.value, Severity.BLOCKING.value, "rights", f"Asset is prohibited for production: {asset.get('display_name', aid)}", aid, "Replace the asset or document a valid authorization change."))
            elif rights not in self.CLEARED_RIGHTS:
                issues.append(GateIssue(GateCode.RIGHTS_UNRESOLVED.value, self._severity(mode), "rights", f"Asset rights are unresolved: {asset.get('display_name', aid)}", aid, "Record ownership, license, public-domain basis, or permission."))
            if rights in self.CLEARED_RIGHTS and asset.get("requires_attribution") and not asset.get("attribution_text"):
                issues.append(GateIssue(GateCode.MISSING_ATTRIBUTION.value, self._severity(mode), "rights", "Required attribution is missing.", aid, "Add the exact attribution required by the license or permission."))

    def _validate_claims(self, project, mode, issues):
        for claim in project.get("claims", []):
            cid = claim.get("id")
            refs = claim.get("source_refs", [])
            if not refs:
                issues.append(GateIssue(GateCode.MISSING_CITATION.value, self._severity(mode), "claim", "Claim has no linked source.", cid, "Link a source and add a page, paragraph, docket, or timestamp locator."))
            status = claim.get("verification_status", "unverified")
            used_as_fact = claim.get("used_as_fact", False)
            has_visible_label = bool(claim.get("visible_status_label"))
            if status not in self.VERIFIED_CLAIMS and used_as_fact and not has_visible_label:
                issues.append(GateIssue(GateCode.UNLABELED_UNVERIFIED_CLAIM.value, self._severity(mode), "claim", "A non-verified claim is presented as established fact without a visible status label.", cid, "Verify it or label it as allegation, disputed, or unverified in narration and graphics."))

    def _validate_content(self, project, mode, issues):
        for item in project.get("content_items", []):
            if item.get("placeholder"):
                issues.append(GateIssue(GateCode.PLACEHOLDER_CONTENT.value, self._severity(mode), "content", f"Placeholder content remains: {item.get('name', item.get('id'))}", item.get("id"), "Replace or delete the placeholder."))
        if project.get("narration_expected") and not project.get("narration_mixed"):
            issues.append(GateIssue(GateCode.NARRATION_NOT_MIXED.value, self._severity(mode), "audio", "Narration is expected but is not mapped into the final audio graph.", remediation="Add narration tracks and rerun audio preflight."))
        if project.get("timing_status") == "estimated":
            issues.append(GateIssue(GateCode.TIMING_ESTIMATED.value, Severity.WARNING.value, "timing", "Timeline still contains estimated timing.", remediation="Measure narration and lock cue durations before final delivery."))

    def _validate_redactions(self, safety, mode, issues):
        for redaction in safety.redactions:
            for error in redaction.validate():
                issues.append(GateIssue(GateCode.REDACTION_INVALID.value, self._severity(mode), "redaction", error, redaction.id, "Correct the redaction geometry, timing, or preservation setting."))
            if redaction.review_status == ReviewStatus.TRACKING_FAILED.value:
                issues.append(GateIssue(GateCode.TRACKING_FAILED.value, Severity.BLOCKING.value, "redaction", "Redaction tracking failed.", redaction.id, "Repair keyframes and review the affected frame range."))
            elif redaction.review_status != ReviewStatus.APPROVED.value:
                issues.append(GateIssue(GateCode.REDACTION_UNRESOLVED.value, self._severity(mode), "redaction", "Redaction has not been approved.", redaction.id, "Preview, adjust, and approve the redaction."))

    def _validate_warnings(self, safety, mode, issues):
        for warning in safety.warnings:
            if warning.review_status in {ReviewStatus.NOT_REVIEWED.value, ReviewStatus.NEEDS_REVIEW.value}:
                issues.append(GateIssue("warning_unreviewed", self._severity(mode), "warning", f"Warning has not been reviewed: {warning.warning_type}", warning.id, "Review wording, scope, and placement."))
            if warning.severity == Severity.BLOCKING.value and warning.review_status != ReviewStatus.APPROVED.value:
                issues.append(GateIssue("blocking_warning_unresolved", Severity.BLOCKING.value, "warning", f"Blocking warning is unresolved: {warning.warning_type}", warning.id, "Resolve and approve the warning before export."))

    def _validate_qc(self, project, mode, issues):
        qc = project.get("qc", {})
        for field, code, area in (
            ("caption_pass", GateCode.CAPTION_QC_FAILED, "captions"),
            ("audio_pass", GateCode.AUDIO_QC_FAILED, "audio"),
            ("video_pass", GateCode.VIDEO_QC_FAILED, "video"),
        ):
            if qc.get(field) is not True:
                issues.append(GateIssue(code.value, self._severity(mode), area, f"{area.title()} QC has not passed.", remediation=f"Run and pass {area} QC."))
