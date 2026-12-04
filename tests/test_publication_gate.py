from safety_schema import (
    ExportMode, NormalizedRegion, RedactionRecord, ReviewStatus,
    SafetyReview, TimeRange, WarningRecord,
)
from publication_gate import PublicationGate


def clean_project(tmp_path):
    media = tmp_path / "clip.mp4"; media.write_bytes(b"test")
    return {
        "assets": [{"id":"a1","display_name":"clip","managed_copy_path":str(media),"rights_status":"licensed","requires_attribution":False}],
        "claims": [{"id":"c1","verification_status":"verified","used_as_fact":True,"source_refs":[{"source_id":"s1","relationship":"supports","locator":"p. 1"}]}],
        "content_items": [], "narration_expected": True, "narration_mixed": True,
        "timing_status": "locked", "qc": {"caption_pass":True,"audio_pass":True,"video_pass":True},
    }


def approved_redaction():
    return RedactionRecord(asset_id="a1", time_range=TimeRange(1000,2000), region=NormalizedRegion(.1,.1,.2,.2), review_status=ReviewStatus.APPROVED.value, approved_by="editor")


def test_clean_publication_passes(tmp_path):
    result = PublicationGate().validate(clean_project(tmp_path), SafetyReview(redactions=[approved_redaction()]), ExportMode.PUBLICATION)
    assert result.allowed
    assert result.required_watermark is None


def test_review_requires_watermark(tmp_path):
    result = PublicationGate().validate(clean_project(tmp_path), SafetyReview(), ExportMode.REVIEW)
    assert result.allowed
    assert result.required_watermark == "INTERNAL REVIEW - NOT FOR PUBLICATION"


def test_unknown_rights_block_publication_but_not_review(tmp_path):
    project = clean_project(tmp_path); project["assets"][0]["rights_status"] = "unknown"
    publication = PublicationGate().validate(project, SafetyReview(), ExportMode.PUBLICATION)
    review = PublicationGate().validate(project, SafetyReview(), ExportMode.REVIEW)
    assert not publication.allowed
    assert review.allowed


def test_restricted_asset_always_blocks(tmp_path):
    project = clean_project(tmp_path); project["assets"][0]["rights_status"] = "restricted"
    assert not PublicationGate().validate(project, SafetyReview(), ExportMode.REVIEW).allowed


def test_unapproved_redaction_blocks_publication(tmp_path):
    redaction = approved_redaction(); redaction.review_status = ReviewStatus.NEEDS_REVIEW.value
    assert not PublicationGate().validate(clean_project(tmp_path), SafetyReview(redactions=[redaction]), ExportMode.PUBLICATION).allowed


def test_tracking_failure_always_blocks(tmp_path):
    redaction = approved_redaction(); redaction.review_status = ReviewStatus.TRACKING_FAILED.value
    assert not PublicationGate().validate(clean_project(tmp_path), SafetyReview(redactions=[redaction]), ExportMode.REVIEW).allowed


def test_unverified_fact_needs_visible_label(tmp_path):
    project = clean_project(tmp_path); project["claims"][0].update(verification_status="unverified", visible_status_label="")
    assert not PublicationGate().validate(project, SafetyReview(), ExportMode.PUBLICATION).allowed
    project["claims"][0]["visible_status_label"] = "UNVERIFIED"
    assert PublicationGate().validate(project, SafetyReview(), ExportMode.PUBLICATION).allowed


def test_placeholder_blocks_publication(tmp_path):
    project = clean_project(tmp_path); project["content_items"] = [{"id":"p1","name":"test caption","placeholder":True}]
    assert not PublicationGate().validate(project, SafetyReview(), ExportMode.PUBLICATION).allowed


def test_invalid_region_blocks_publication(tmp_path):
    redaction = approved_redaction(); redaction.region = NormalizedRegion(.9,.9,.2,.2)
    assert not PublicationGate().validate(clean_project(tmp_path), SafetyReview(redactions=[redaction]), ExportMode.PUBLICATION).allowed
