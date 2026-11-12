"""Read case records from the public YouTube Case Tracker Google Sheet."""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass
from urllib.request import Request, urlopen

SHEET_ID = "1KF8kocziMzkuBeWlexIpLFv25oXCdCgEiziFECTMYXc"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"


@dataclass(frozen=True)
class CaseRecord:
    case_id: str
    name: str
    category: str = ""
    jurisdiction: str = ""
    footage_type: str = ""
    footage_leads: str = ""
    records_leads: str = ""
    plot_twist: str = ""
    narration_setup: str = ""
    production_status: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def _clean(value: str | None) -> str:
    return " ".join((value or "").replace("\u00a0", " ").split())


def parse_cases(csv_text: str) -> list[CaseRecord]:
    """Parse the case table, finding its header even if the sheet has title rows."""
    rows = list(csv.reader(io.StringIO(csv_text)))
    header_index = next(
        (i for i, row in enumerate(rows) if row and _clean(row[0]).lstrip("\ufeff").casefold() == "case id"),
        None,
    )
    if header_index is None:
        raise ValueError("Could not find the 'Case ID' header in the tracker CSV.")

    headers = [_clean(cell).lstrip("\ufeff").casefold() for cell in rows[header_index]]
    aliases = {
        "case_id": "case id",
        "name": "case name",
        "category": "category",
        "jurisdiction": "jurisdiction",
        "footage_type": "primary footage type",
        "footage_leads": "raw video / court cam links",
        "records_leads": "paper trail & foia document links",
        "plot_twist": "key plot twist / contradiction",
        "narration_setup": "host narration setup angle",
        "production_status": "production status",
    }
    indexes = {field: headers.index(label) for field, label in aliases.items() if label in headers}
    if "case_id" not in indexes or "name" not in indexes:
        raise ValueError("The tracker needs 'Case ID' and 'Case Name' columns.")

    cases: list[CaseRecord] = []
    for row in rows[header_index + 1 :]:
        values = {field: _clean(row[index]) if index < len(row) else "" for field, index in indexes.items()}
        if not values.get("case_id") or not values.get("name"):
            continue
        cases.append(CaseRecord(**values))
    if not cases:
        raise ValueError("No case records were found in the tracker CSV.")
    return cases


def fetch_cases(timeout: float = 15) -> list[CaseRecord]:
    """Fetch and parse the published sheet; the sheet must be publicly readable."""
    request = Request(CSV_URL, headers={"User-Agent": "YouTubeProductionStudio/1.0"})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        payload = response.read().decode(charset)
    if "<html" in payload[:500].casefold():
        raise ValueError("Google Sheets returned a web page instead of CSV. Check that the sheet is shared for viewing.")
    return parse_cases(payload)
