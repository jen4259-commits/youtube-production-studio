from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any
from uuid import uuid4


def new_id() -> str:
    return str(uuid4())


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    BLOCKING = "blocking"


class ReviewStatus(StrEnum):
    NOT_REVIEWED = "not_reviewed"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    TRACKING_FAILED = "tracking_failed"
    NOT_APPLICABLE = "not_applicable"


class WarningType(StrEnum):
    GRAPHIC_INJURY = "graphic_injury"
    DEATH = "death"
    PHYSICAL_VIOLENCE = "physical_violence"
    DISTRESSING_BODYCAM = "distressing_bodycam"
    PROFANITY = "profanity"
    SEXUAL_CONTENT = "sexual_content"
    CHILD_ABUSE_DISCUSSION = "child_abuse_discussion"
    SELF_HARM_DISCUSSION = "self_harm_discussion"
    DRUG_USE = "drug_use"
    EMERGENCY_CALL = "emergency_call"
    FLASHING_LIGHTS = "flashing_lights"
    SUDDEN_LOUD_AUDIO = "sudden_loud_audio"
    UNVERIFIED_ALLEGATION = "unverified_allegation"
    PLACEHOLDER_CONTENT = "placeholder_content"
    RIGHTS_UNRESOLVED = "rights_unresolved"
    MISSING_CITATION = "missing_citation"


class RedactionType(StrEnum):
    FACE_BLUR = "face_blur"
    FACE_PIXELATE = "face_pixelate"
    LICENSE_PLATE_BLUR = "license_plate_blur"
    OPAQUE_BOX = "opaque_box"
    DOCUMENT_FLATTENED_BOX = "document_flattened_box"
    AUDIO_MUTE = "audio_mute"
    AUDIO_BLEEP = "audio_bleep"
    NAME_REPLACEMENT = "name_replacement"
    METADATA_REMOVAL = "metadata_removal"


class RedactionReason(StrEnum):
    MINOR = "minor"
    VICTIM_PRIVACY = "victim_privacy"
    WITNESS_PROTECTION = "witness_protection"
    UNINVOLVED_THIRD_PARTY = "uninvolved_third_party"
    HOME_ADDRESS = "home_address"
    PHONE = "phone"
    EMAIL = "email"
    DATE_OF_BIRTH = "date_of_birth"
    GOVERNMENT_ID = "government_id"
    FINANCIAL_INFORMATION = "financial_information"
    MEDICAL_INFORMATION = "medical_information"
    LICENSE_PLATE = "license_plate"
    SEALED_INFORMATION = "sealed_information"
    GRAPHIC_INJURY = "graphic_injury"
    EDITORIAL_PRECAUTION = "editorial_precaution"


class TrackingMode(StrEnum):
    STATIC = "static"
    KEYFRAMED = "keyframed"
    AUTOMATIC = "automatic"
    NOT_APPLICABLE = "not_applicable"


class ExportMode(StrEnum):
    REVIEW = "review"
    PUBLICATION = "publication"


@dataclass(slots=True)
class TimeRange:
    start_ms: int
    end_ms: int

    def validate(self) -> list[str]:
        errors = []
        if self.start_ms < 0:
            errors.append("start_ms cannot be negative")
        if self.end_ms <= self.start_ms:
            errors.append("end_ms must be greater than start_ms")
        return errors


@dataclass(slots=True)
class NormalizedRegion:
    x: float
    y: float
    width: float
    height: float

    def validate(self) -> list[str]:
        errors = []
        for name, value in asdict(self).items():
            if not 0.0 <= value <= 1.0:
                errors.append(f"region.{name} must be between 0 and 1")
        if self.width <= 0 or self.height <= 0:
            errors.append("region width and height must be positive")
        if self.x + self.width > 1.0 or self.y + self.height > 1.0:
            errors.append("region must fit inside the frame")
        return errors


@dataclass(slots=True)
class WarningRecord:
    id: str = field(default_factory=new_id)
    warning_type: str = WarningType.PHYSICAL_VIOLENCE.value
    severity: str = Severity.WARNING.value
    scene_id: str | None = None
    asset_id: str | None = None
    claim_id: str | None = None
    time_range: TimeRange | None = None
    public_message: str = ""
    internal_note: str = ""
    review_status: str = ReviewStatus.NEEDS_REVIEW.value
    reviewer: str = ""
    reviewed_at: str | None = None
    source_rule: str = "manual"


@dataclass(slots=True)
class RedactionKeyframe:
    at_ms: int
    region: NormalizedRegion
    confidence: float | None = None


@dataclass(slots=True)
class RedactionRecord:
    id: str = field(default_factory=new_id)
    asset_id: str = ""
    scene_id: str | None = None
    redaction_type: str = RedactionType.FACE_BLUR.value
    reason: str = RedactionReason.EDITORIAL_PRECAUTION.value
    time_range: TimeRange = field(default_factory=lambda: TimeRange(0, 1))
    region: NormalizedRegion | None = None
    tracking_mode: str = TrackingMode.STATIC.value
    keyframes: list[RedactionKeyframe] = field(default_factory=list)
    tracking_confidence_min: float | None = None
    review_status: str = ReviewStatus.NEEDS_REVIEW.value
    approved_by: str = ""
    approved_at: str | None = None
    notes: str = ""
    preserve_original: bool = True

    def validate(self) -> list[str]:
        errors = self.time_range.validate()
        visual_types = {
            RedactionType.FACE_BLUR.value, RedactionType.FACE_PIXELATE.value,
            RedactionType.LICENSE_PLATE_BLUR.value, RedactionType.OPAQUE_BOX.value,
            RedactionType.DOCUMENT_FLATTENED_BOX.value,
        }
        if self.redaction_type in visual_types and self.region is None and not self.keyframes:
            errors.append("visual redaction requires a region or keyframes")
        if self.region:
            errors.extend(self.region.validate())
        for keyframe in self.keyframes:
            if not self.time_range.start_ms <= keyframe.at_ms <= self.time_range.end_ms:
                errors.append("keyframe timestamp falls outside the redaction time range")
            errors.extend(keyframe.region.validate())
            if keyframe.confidence is not None and not 0 <= keyframe.confidence <= 1:
                errors.append("keyframe confidence must be between 0 and 1")
        if not self.preserve_original:
            errors.append("preserve_original must remain true")
        return errors


@dataclass(slots=True)
class SafetyReview:
    schema_version: int = 1
    warnings: list[WarningRecord] = field(default_factory=list)
    redactions: list[RedactionRecord] = field(default_factory=list)
    reviewer_notes: str = ""
    last_reviewed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
