"""Optional official python-muckrock adapter. Never file requests or spend credits."""
from __future__ import annotations
import getpass
from datetime import date, datetime
import itertools
import json
import logging
import sys
import threading

SERVICE = "JiN-Xd Diamond Studio"
ACCOUNT = "MuckRock read-only login"
FIELDS = {
    "requests": ("id","title","requested_docs","slug","status","embargo_status","absolute_url","url","datetime_submitted","datetime_updated","datetime_done"),
    "communications": ("id","foia","response","files","datetime"),
    "files": ("id","ffile","title","datetime"),
}
_LOCK = threading.RLock()
_CLIENT = None

def _vault():
    # Use only the native macOS keychain, never a plaintext keyring fallback.
    if sys.platform != "darwin":
        raise RuntimeError("MuckRock enrollment requires the Mac Keychain.")
    from keyring.backends.macOS import Keyring
    return Keyring()

def _new_client(username, password):
    try:
        from muckrock import MuckRock
    except ImportError:
        raise RuntimeError("Install the official python-muckrock package first.") from None
    return MuckRock(username, password, loglevel=logging.CRITICAL)

def _client():
    global _CLIENT
    if sys.platform != "darwin":
        return None
    with _LOCK:
        if _CLIENT is not None:
            return _CLIENT
        saved = _vault().get_password(SERVICE, ACCOUNT)
        if not saved:
            return None
        pair = json.loads(saved)
        _CLIENT = _new_client(pair["username"], pair["password"])
        return _CLIENT

def _rows(client, endpoint, params, limit):
    if endpoint not in FIELDS:
        raise ValueError("Read-only endpoint not allowed.")
    if endpoint == "requests" and params.get("embargo_status") != "public":
        raise ValueError("Only public requests may be searched.")
    params = dict(params)
    params.pop("format", None)
    params["page_size"] = min(limit, 25)
    if endpoint == "communications":
        if not str(params.get("foia","")).isdigit() or params.get("response") not in (True,"true"):
            raise ValueError("Only responses to a selected request may be searched.")
        params["response"] = True
    if endpoint == "files" and not str(params.get("communication","")).isdigit():
        raise ValueError("A selected communication is required.")
    from research import reserve_muckrock_read
    reserve_muckrock_read()
    try:
        # No create/update/delete calls, no unbounded iteration.
        results = getattr(client, endpoint).list(**params)
        out = []
        for record in itertools.islice(results, limit):
            row = {}
            for key in FIELDS[endpoint]:
                value = record.get(key) if isinstance(record, dict) else getattr(record, key, None)
                if value is not None:
                    row[key] = value.isoformat() if isinstance(value, (date, datetime)) else value
            if endpoint == "requests" and row.get("embargo_status") != "public":
                continue
            out.append(row)
        return out
    except Exception as exc:
        # Provider exception text could contain authentication data. Never log it.
        raise RuntimeError("MuckRock SDK read failed ("+type(exc).__name__+"). Check account access and rate limits.") from None

def configured_rows(endpoint, params, limit=10):
    """Return None when no SDK login was enrolled; otherwise return public rows."""
    with _LOCK:
        client = _client()
        if client is None:
            return None
        return _rows(client, endpoint, params, max(1,min(int(limit),25)))

def enroll():
    if not sys.stdin.isatty():
        raise SystemExit("Run enrollment in your own Mac Terminal.")
    vault = _vault()
    username = input("MuckRock account username: ").strip()
    password = getpass.getpass("MuckRock password (hidden): ")
    if not username or not password:
        raise SystemExit("No credentials saved.")
    try:
        client = _new_client(username,password)
        _rows(client,"requests",{"search":"public records","embargo_status":"public"},1)
    except Exception:
        raise SystemExit("MuckRock login/search could not be verified. No credentials saved.") from None
    vault.set_password(SERVICE, ACCOUNT, json.dumps({"username":username,"password":password}))
    print("MuckRock SDK public search succeeded. Login saved in your Mac Keychain. No requests filed.")

if __name__ == "__main__":
    enroll()
