"""Explicit private tracker sync. No public site deployment or source case edits."""
from __future__ import annotations
import json
import re

MASTER_TRACKER_ID="1m5Z-gsgmLP514_95qfeLba8kc-PrjzzwB9LrRRxkUfw"
TAB="V13 Diamond Status"
HEADER=["Episode ID","Production state","Master","Archive","Shorts","Podcast","Destinations","Publication confirmed"]

def sync_private_status(sheets, drive, snapshot, spreadsheet_id=MASTER_TRACKER_ID):
    if spreadsheet_id!=MASTER_TRACKER_ID:
        raise ValueError("Refusing to write a different spreadsheet.")
    if snapshot.get("schema")!=1 or snapshot.get("visibility")!="private":
        raise ValueError("Expected private tracker snapshot.")
    rows=snapshot.get("episodes",[])
    expected=[f"EP-{i:02d}" for i in range(1,201)]
    if [r.get("episode_id") for r in rows]!=expected:
        raise ValueError("Expected complete and unique 200-episode projection.")
    # Check all permissions, including pagination. Do not sync to publicly shared sheets.
    token=None
    while True:
        result=drive.permissions().list(fileId=spreadsheet_id,fields="nextPageToken,permissions(type,role)",
                                        pageToken=token,supportsAllDrives=True).execute()
        if any(p.get("type") in {"anyone","domain"} for p in result.get("permissions",[])):
            raise ValueError("Tracker has public/domain-wide access; use a private destination.")
        token=result.get("nextPageToken")
        if not token:
            break
    metadata=sheets.spreadsheets().get(spreadsheetId=spreadsheet_id,
        fields="sheets(properties(sheetId,title,gridProperties(rowCount,columnCount))").execute()
    existing=next((s["properties"] for s in metadata.get("sheets",[]) if s["properties"]["title"]==TAB),None)
    if existing is None:
        sheets.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id,body={"requests":[{"addSheet":{
            "properties":{"title":TAB,"gridProperties":{"rowCount":201,"columnCount":8,"frozenRowCount":1}}}}]}).execute()
    else:
        # Never overwrite an unrelated same-name sheet.
        head=sheets.spreadsheets().values().get(spreadsheetId=spreadsheet_id,range=f"'{TAB}'!A1:H1").execute().get("values",[])
        if head and head!=[HEADER]:
            raise ValueError("Existing status tab has a different schema; no changes made.")
        grid=existing.get("gridProperties",{})
        if grid.get("rowCount",0)<201 or grid.get("columnCount",0)<8:
            raise ValueError("Existing status tab must have at least 201 rows and 8 columns.")
    values=[HEADER]
    for r in rows:
        # Exclude case text, local paths, source leads and remote private video URLs.
        destinations=", ".join(str(x.get("destination"))+": "+str(x.get("status")) for x in r.get("destinations",[]))
        values.append([r["episode_id"],r.get("state","unconfirmed"),r.get("master","unconfirmed"),
                       r.get("archive","unconfirmed"),r.get("shorts_count",0),
                       bool(r.get("podcast",False)),destinations,False])
    response=sheets.spreadsheets().values().update(spreadsheetId=spreadsheet_id,
        range=f"'{TAB}'!A1:H201",valueInputOption="RAW",body={"values":values}).execute()
    observed=sheets.spreadsheets().values().get(spreadsheetId=spreadsheet_id,
        range=f"'{TAB}'!A1:H201",valueRenderOption="UNFORMATTED_VALUE").execute().get("values",[])
    if observed!=values:
        raise ValueError("Tracker write readback did not match; reconcile before retry.")
    return {"spreadsheet_id":spreadsheet_id,"tab":TAB,"episodes":200,"status":"verified_private_status_sync"}
