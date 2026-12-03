"""Generate non-destructive, unverified episode blueprint drafts from the master tracker."""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path
from urllib.request import Request, urlopen

SHEET_ID = "1m5Z-gsgmLP514_95qfeLba8kc-PrjzzwB9LrRRxkUfw"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
EPISODE_ROOT = PROJECT_ROOT / "data" / "episodes"
sys.path.insert(0, str(PROJECT_ROOT))

from episode_blueprint import write_master_tracker_blueprint


REQUIRED_COLUMNS = {
    "Episode_ID",
    "Case_Name_And_Title",
    "Primary_Video_Source",
    "Primary_Docket_Or_Report_Source",
}


def fetch_master_tracker_rows() -> list[dict[str, str]]:
    request = Request(CSV_URL, headers={"User-Agent": "YouTubeProductionStudio/1.0"})
    with urlopen(request, timeout=30) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        payload = response.read().decode(charset)
    if "<html" in payload[:500].casefold():
        raise ValueError("Google Sheets returned a page instead of CSV; confirm the tracker is shared for viewing.")
    reader = csv.DictReader(io.StringIO(payload.lstrip("\ufeff")))
    missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames or ())
    if missing_columns:
        raise ValueError(f"Master tracker is missing required columns: {', '.join(sorted(missing_columns))}")

    rows = [row for row in reader if (row.get("Episode_ID") or "").strip()]
    ids = [(row.get("Episode_ID") or "").strip() for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Master tracker contains duplicate episode IDs; no files were generated.")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Count new drafts without writing files.")
    args = parser.parse_args(argv)

    rows = fetch_master_tracker_rows()
    targets = [
        (row, EPISODE_ROOT / (row["Episode_ID"].strip()) / "episode_blueprint.md")
        for row in rows
    ]
    missing_titles = [row["Episode_ID"] for row, _ in targets if not (row.get("Case_Name_And_Title") or "").strip()]
    if missing_titles:
        raise ValueError(f"Master tracker has missing titles for: {', '.join(missing_titles)}")

    existing = [(row, path) for row, path in targets if path.exists()]
    pending = [(row, path) for row, path in targets if not path.exists()]
    if args.dry_run:
        print(f"Tracker rows: {len(rows)}; drafts to create: {len(pending)}; existing drafts preserved: {len(existing)}.")
        return 0

    for row, path in pending:
        write_master_tracker_blueprint(row, path)
    print(f"Created {len(pending)} episode draft(s); preserved {len(existing)} existing blueprint file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
