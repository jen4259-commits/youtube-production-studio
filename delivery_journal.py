"""Persistent delivery receipts. No platform is marked delivered from local export."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sqlite3
from datetime import datetime, timezone

DESTINATIONS = ("youtube_full", "youtube_shorts", "tiktok", "instagram_reels",
                "facebook_reels", "rumble", "podcast")

def _now():
    return datetime.now(timezone.utc).isoformat()

class DeliveryJournal:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS deliveries (
                destination TEXT NOT NULL, account TEXT NOT NULL,
                asset_hash TEXT NOT NULL, metadata_hash TEXT NOT NULL,
                state TEXT NOT NULL, remote_id TEXT, caption_id TEXT,
                thumbnail_verified INTEGER NOT NULL DEFAULT 0,
                updated TEXT NOT NULL,
                PRIMARY KEY(destination, account, asset_hash))""")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def key(destination, account, asset_hash):
        if destination not in DESTINATIONS or not account.strip():
            raise ValueError("Configure an explicit destination account.")
        if len(asset_hash)!=64 or any(c not in "0123456789abcdef" for c in asset_hash):
            raise ValueError("Expected a SHA-256 asset identity.")
        return destination, account, asset_hash

    def get(self, destination, account, asset_hash):
        key = self.key(destination, account, asset_hash)
        with self.connect() as db:
            row = db.execute("SELECT * FROM deliveries WHERE destination=? AND account=? AND asset_hash=?",key).fetchone()
        return dict(row) if row else None

    def claim(self, destination, account, asset_hash, metadata):
        key = self.key(destination, account, asset_hash)
        meta = hashlib.sha256(json.dumps(metadata,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM deliveries WHERE destination=? AND account=? AND asset_hash=?",key).fetchone()
            if row:
                if row["metadata_hash"] != meta:
                    raise ValueError("Existing delivery has different metadata. Reconcile it; do not duplicate upload.")
                if row["state"] == "uploading" or not row["remote_id"]:
                    raise ValueError("Previous upload may have succeeded. Reconcile with the platform before retrying.")
                return dict(row)
            db.execute("INSERT INTO deliveries VALUES(?,?,?,?,?,NULL,NULL,0,?)",
                       (*key,meta,"uploading",_now()))
        return None

    def submitted(self, destination, account, asset_hash, remote_id):
        if not isinstance(remote_id,str) or not remote_id.strip():
            raise ValueError("Remote upload ID required.")
        with self.connect() as db:
            result=db.execute("UPDATE deliveries SET state='submitted',remote_id=?,updated=? WHERE destination=? AND account=? AND asset_hash=? AND state='uploading'",
                              (remote_id,_now(),*self.key(destination,account,asset_hash)))
            if result.rowcount!=1:
                raise ValueError("No matching pending upload.")

    def claim_caption(self, destination, account, asset_hash):
        with self.connect() as db:
            result=db.execute("UPDATE deliveries SET state='caption_uploading',updated=? WHERE destination=? AND account=? AND asset_hash=? AND state='submitted' AND caption_id IS NULL",
                              (_now(),*self.key(destination,account,asset_hash)))
            if result.rowcount!=1:
                raise ValueError("Caption insertion may already have happened. Reconcile remote tracks before retrying.")

    def caption(self, destination, account, asset_hash, caption_id):
        if not isinstance(caption_id,str) or not caption_id.strip():
            raise ValueError("Remote caption ID required.")
        with self.connect() as db:
            result=db.execute("UPDATE deliveries SET caption_id=?,state=CASE WHEN state='private_verified' THEN state ELSE 'submitted' END,updated=? WHERE destination=? AND account=? AND asset_hash=? AND remote_id IS NOT NULL",
                              (caption_id,_now(),*self.key(destination,account,asset_hash)))
            if result.rowcount!=1:
                raise ValueError("No submitted upload.")

    def thumbnail(self, destination, account, asset_hash):
        with self.connect() as db:
            result=db.execute("UPDATE deliveries SET thumbnail_verified=1,updated=? WHERE destination=? AND account=? AND asset_hash=? AND remote_id IS NOT NULL",
                              (_now(),*self.key(destination,account,asset_hash)))
            if result.rowcount!=1:
                raise ValueError("No submitted upload.")

    def verify_private(self, destination, account, asset_hash):
        with self.connect() as db:
            result=db.execute("UPDATE deliveries SET state='private_verified',updated=? WHERE destination=? AND account=? AND asset_hash=? AND remote_id IS NOT NULL",
                              (_now(),*self.key(destination,account,asset_hash)))
            if result.rowcount!=1:
                raise ValueError("No submitted upload to verify.")

    def rows(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM deliveries ORDER BY updated DESC")]
