"""Local, dictation-friendly creative inbox. Notes are data, never commands."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

def vault_path():
    return Path.home() / "Library" / "Application Support" / "JiN-Xd Studio" / "crushd_idea_vault"

def capture(text, show="", root=None):
    text = text.strip()
    show = show.strip()
    if not text or len(text) > 24000 or len(show) > 200:
        raise ValueError("Enter an idea of 1-24000 characters and an optional short show name.")
    root = Path(root) if root is not None else vault_path()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Idea vault must be a local directory.")
    now = datetime.now(timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%S%fZ") + "_" + uuid4().hex
    row = {"id": ident, "created_at": now.isoformat(), "show": show or "Unsorted",
           "text": text, "status": "captured"}
    temporary = root / (ident + ".tmp")
    destination = root / (ident + ".json")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(row, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return row

def recent(limit=20, root=None):
    if not 1 <= limit <= 200:
        raise ValueError("Limit must be 1-200.")
    root = Path(root) if root is not None else vault_path()
    if root.is_symlink():
        raise ValueError("Idea vault must be a local directory.")
    rows = []
    for path in sorted(root.glob("*.json"), reverse=True):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 256000:
            continue
        row = json.loads(path.read_text(encoding="utf-8"))
        rows.append(row)
        if len(rows) >= limit:
            break
    return rows
