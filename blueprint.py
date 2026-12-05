from __future__ import annotations
import re
from html import escape
from pathlib import Path
from urllib.parse import urlparse

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _safe_stem(value: str) -> str:
    stem = re.sub(r"[^\w .-]", "", value, flags=re.UNICODE).strip(" .")
    return stem or "episode"


def _paragraph(value, style):
    return Paragraph(escape(str(value or "")).replace("\n", "<br/>"), style)


def _format_duration(seconds):
    seconds = max(0, int(float(seconds or 0)))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _source_link(source, style):
    url = str(source.get("url", ""))
    parsed = urlparse(url)
    label = escape(url or "No URL")
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        label = f'<link href="{escape(url, quote=True)}" color="blue">{label}</link>'
    return Paragraph(label, style)


def export_blueprint(project, output_path: str | None = None) -> str:
    """Write a cited, rights-aware episode production blueprint PDF."""
    episode_name = str(project.case_info.get("episode_name") or project.name)
    if output_path is None:
        output_path = str(project.root / f"{_safe_stem(episode_name)}.blueprint.pdf")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="BlueprintTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#171717"),
        spaceAfter=14,
    ))
    styles.add(ParagraphStyle(
        name="BlueprintSection",
        parent=styles["Heading2"],
        textColor=colors.HexColor("#243b53"),
        spaceBefore=12,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="BlueprintBody",
        parent=styles["BodyText"],
        leading=14,
        spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="BlueprintSmall",
        parent=styles["BodyText"],
        fontSize=8,
        leading=10,
        wordWrap="CJK",
    ))

    body = styles["BlueprintBody"]
    small = styles["BlueprintSmall"]
    story = [
        Paragraph(escape(episode_name), styles["BlueprintTitle"]),
        Paragraph("JiN:X'd Documentary Episode Blueprint", styles["Heading2"]),
        Spacer(1, 0.1 * inch),
    ]

    case_info = project.case_info
    metadata = [
        ["Case", str(case_info.get("case_name") or project.name)],
        ["Target runtime", _format_duration(project.target_duration)],
        ["Planned scene runtime", _format_duration(
            sum(float(scene.get("duration", 0) or 0) for scene in project.scenes)
        )],
        ["Case status", str(case_info.get("case_status") or "Not specified")],
        ["Outcome / sentencing", str(case_info.get("outcome") or "Not verified / not entered")],
    ]
    metadata_table = Table(
        [[_paragraph(label, body), _paragraph(value, body)] for label, value in metadata],
        colWidths=[1.6 * inch, 4.9 * inch],
    )
    metadata_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf2f7")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([metadata_table, Spacer(1, 0.1 * inch)])

    story.append(Paragraph("Research notes and verification", styles["BlueprintSection"]))
    story.append(_paragraph(case_info.get("research_notes") or "No research notes entered.", body))
    story.append(_paragraph(
        "Verify all claims against the cited source. Distinguish allegations, court findings, "
        "convictions, and sentencing; AI-generated material is a draft, not a verified fact.",
        body,
    ))

    story.append(Paragraph("Sources", styles["BlueprintSection"]))
    if project.sources:
        for source in project.sources:
            title = source.get("title") or source.get("url") or "Untitled source"
            status = (
                "Claims fact-checked"
                if source.get("verified")
                else "Claims need fact-check"
            )
            details = " | ".join(
                item for item in [
                    source.get("publisher", ""),
                    source.get("source_type", ""),
                    status,
                    f"Link: {source.get('link_check_status', 'unchecked')}",
                ] if item
            )
            story.extend([
                _paragraph(f"{title} - {details}", body),
                _paragraph(source.get("notes") or "", body),
                _source_link(source, small),
                Spacer(1, 0.08 * inch),
            ])
    else:
        story.append(_paragraph("No sources entered.", body))

    story.append(Paragraph("Scene outline and timing", styles["BlueprintSection"]))
    if project.scenes:
        cursor = 0.0
        assets_by_id = {asset["id"]: asset for asset in project.assets}
        sources_by_id = {source["id"]: source for source in project.sources}
        for number, scene in enumerate(project.scenes, 1):
            duration = float(scene.get("duration", 0) or 0)
            end = cursor + duration
            story.append(Paragraph(
                f"Scene {number}: {escape(str(scene.get('title') or 'Untitled'))} "
                f"({_format_duration(cursor)}-{_format_duration(end)}; "
                f"{_format_duration(duration)})",
                styles["Heading3"],
            ))
            story.append(_paragraph(f"Segment: {scene.get('section_type', 'case_breakdown')}", small))
            if scene.get("dialogue"):
                for turn in scene["dialogue"]:
                    story.append(_paragraph(f"{str(turn.get('speaker', '')).title()}: {turn.get('text', '')}", body))
            elif scene.get("narration"):
                story.append(_paragraph(f"Narration: {scene['narration']}", body))
            if scene.get("cue"):
                story.append(_paragraph(f"Evidence / pause cue: {scene['cue']}", body))
            if scene.get("notes"):
                story.append(_paragraph(f"Notes: {scene['notes']}", body))
            asset = assets_by_id.get(scene.get("asset_id"))
            if asset:
                story.append(_paragraph(
                    f"Asset: {Path(asset.get('path', '')).name} | Source start: {float(scene.get('source_start', 0.0)):.3f}s | "
                    f"Rights: {asset.get('rights_status', 'unverified')} | "
                    f"Attribution: {asset.get('attribution') or 'not entered'}",
                    body,
                ))
            linked_sources = [
                sources_by_id[source_id]
                for source_id in scene.get("source_ids", [])
                if source_id in sources_by_id
            ]
            for source in linked_sources:
                story.append(_source_link(source, small))
            cursor = end
    else:
        story.append(_paragraph("No scenes entered.", body))

    story.append(Paragraph("Asset and rights inventory", styles["BlueprintSection"]))
    if project.assets:
        for asset in project.assets:
            status = "Working copy removed" if asset.get("local_copy_deleted") else "Working copy retained"
            story.append(_paragraph(
                f"{Path(asset.get('path', '')).name} ({asset.get('type', 'asset')}) - "
                f"rights: {asset.get('rights_status', 'unverified')}; {status}. "
                f"Attribution: {asset.get('attribution') or 'not entered'}. "
                f"Notes: {asset.get('rights_notes') or 'none'}",
                body,
            ))
            if asset.get("source_url"):
                story.append(_source_link({"url": asset["source_url"]}, small))
    else:
        story.append(_paragraph("No local assets registered.", body))

    story.append(Paragraph("Narration and edit direction", styles["BlueprintSection"]))
    story.append(_paragraph(
        "Editorial format: host-led investigative talk show. The sourced host dialogue is the narrative "
        "spine; evidence clips, records, HUDs and relevant illustrative B-roll support the precise point "
        "being discussed. Preserve meaningful original evidence audio and natural host handoffs. "
        "Use verified case references to connect the viewer to the JiN-Xd Tracker and explain the "
        "Terminal without inventing features or public links. Narration delivery: conversational, "
        "warm and measured, with natural pauses. Preserve "
        "the user's requested /// pause notation where useful. Let cited raw evidence play "
        "without narration when the scene cue calls for it. Apply the JiN:X'd mark consistently. "
        "Use CapCut TTS externally if desired; this app does not generate a CapCut voice.",
        body,
    ))
    story.append(Paragraph("AI production prompt", styles["BlueprintSection"]))
    research_prompt = str(case_info.get("research_prompt") or "").strip()
    if research_prompt:
        story.append(Paragraph("Research and drafting prompt", styles["Heading3"]))
        story.append(_paragraph(research_prompt, body))

    prompt = (
        "Build a documentary episode from this blueprint and only the authorized local assets. "
        "Treat every source link as a citation, not as permission to reuse linked media. Do not "
        "invent facts or present allegations as findings. Assemble around the recorded host dialogue, "
        "align visual cues to the actual spoken words, and use only relevant authorized excerpts. "
        "Exclude unrelated third-party presenter segments and advertisements; preserve attribution. "
        "Preserve evidence playback and narration "
        "pause cues; do not talk over evidence when a cue requests clean audio. Keep JiN:X'd "
        "branding consistent. Flag missing rights, unsupported claims, and timing gaps for human "
        "review. Do not publish, upload, or delete source material without explicit approval."
    )
    story.append(_paragraph(prompt, body))

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#52606d"))
        canvas.drawString(0.75 * inch, 0.45 * inch, "JiN:X'd | Production blueprint")
        canvas.drawRightString(7.75 * inch, 0.45 * inch, f"Page {doc.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(output),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=episode_name,
        author="YouTube Production Studio",
    )
    document.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    return str(output)
