"""Optional official python-muckrock adapter. Never file requests or spend credits."""
from __future__ import annotations
import getpass
from datetime import date, datetime
import itertools
import json
import logging
import sys
import threading
import subprocess
import time
from pathlib import Path

SERVICE = "JiN-Xd Diamond Studio"
ACCOUNT = "MuckRock read-only login"
SDK_PYTHON = Path.home() / "Library" / "Application Support" / "JiN-Xd Studio" / "muckrock-sdk" / "bin" / "python"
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

class SDKFailure(RuntimeError):
    def __init__(self, code):
        self.code=code
        super().__init__("MuckRock SDK: "+code)

def error_code(exc):
    # Only a fixed allowlist may cross the process boundary; never log raw
    # exception strings, response bodies, tokens, or Keychain data.
    current=exc
    for _ in range(5):
        if current is None:break
        response=getattr(current,"response",None)
        status=getattr(response,"status_code",None) or getattr(current,"code",None)
        if status in (401,403,429,500,502,503,504):return "http_"+str(status)
        name=type(current).__name__.lower()
        if "timeout" in name:return "timeout"
        if "connection" in name:return "connection"
        if "ratelimit" in name or "rate_limit" in name:return "http_429"
        if "keyring" in name:return "keychain_unavailable"
        current=current.__cause__ or current.__context__
    if isinstance(exc, (ValueError,TypeError,AttributeError)):return "unexpected_response"
    return "sdk_error"

SAFE_CODES={"http_401","http_403","http_429","http_500","http_502","http_503","http_504","timeout","connection","keychain_unavailable","unexpected_response","sdk_error"}
TRANSIENT={"http_500","http_502","http_503","http_504","timeout","connection"}

def _rows(client, endpoint, params, limit):
    if endpoint not in FIELDS:
        raise ValueError("Read-only endpoint not allowed.")
    if endpoint == "requests" and params.get("embargo_status") != "public":
        raise ValueError("Only public requests may be searched.")
    params = dict(params)
    request_id=params.pop("request_id",None)
    if request_id is not None and (endpoint!="requests" or not str(request_id).isdigit()):
        raise ValueError("Invalid public request identifier.")
    params.pop("format", None)
    params["page_size"] = min(limit, 25)
    if endpoint == "communications":
        if not str(params.get("foia","")).isdigit() or params.get("response") not in (True,"true"):
            raise ValueError("Only responses to a selected request may be searched.")
        params["response"] = True
    if endpoint == "files" and not str(params.get("communication","")).isdigit():
        raise ValueError("A selected communication is required.")
    try:
        # No create/update/delete calls, no unbounded iteration.
        results = [client.requests.retrieve(int(request_id))] if request_id is not None else getattr(client, endpoint).list(**params)
        out = []
        for record in itertools.islice(results, limit):
            row = {}
            for key in FIELDS[endpoint]:
                value = record.get(key) if isinstance(record, dict) else getattr(record, key, None)
                if value is not None:
                    if isinstance(value,(date,datetime)):value=value.isoformat()
                    if isinstance(value,(str,int,float,bool,list,dict)):
                        row[key]=value
            if endpoint == "requests" and row.get("embargo_status") != "public":
                continue
            out.append(row)
        return out
    except Exception as exc:
        # Provider exception text could contain authentication data. Never log it.
        raise SDKFailure(error_code(exc)) from None

def configured_rows(endpoint, params, limit=10):
    """Use a compatible isolated interpreter; never change studio dependencies."""
    if sys.platform != "darwin":
        return None
    limit = max(1, min(int(limit), 25))
    with _LOCK:
        if SDK_PYTHON.is_file():
            from research import reserve_muckrock_read
            for attempt in range(2):
                reserve_muckrock_read()
                try:
                    result = subprocess.run(
                        [str(SDK_PYTHON), str(Path(__file__).resolve()), "--read"],
                        input=json.dumps({"endpoint": endpoint, "params": params, "limit": limit}),
                        text=True, capture_output=True, timeout=60, check=False,
                    )
                    if result.returncode:
                        raw=(getattr(result,"stdout","") or "").strip().splitlines()
                        raw=raw[-1] if raw else ""
                        try:code=json.loads(raw).get("error","sdk_error")
                        except (ValueError,AttributeError):code="sdk_error"
                        if code not in SAFE_CODES:code="sdk_error"
                        raise SDKFailure(code)
                    lines=result.stdout.strip().splitlines()
                    if not lines:raise SDKFailure("unexpected_response")
                    rows = json.loads(lines[-1])
                    if rows is not None and not isinstance(rows,list):
                        raise SDKFailure("unexpected_response")
                    return rows
                except subprocess.TimeoutExpired:
                    failure=SDKFailure("timeout")
                except OSError:
                    failure=SDKFailure("connection")
                except ValueError:
                    failure=SDKFailure("unexpected_response")
                except SDKFailure as exc:
                    failure=exc
                if attempt==0 and failure.code in TRANSIENT:
                    time.sleep(2)
                    continue
                raise failure from None
        # Older studios can still use the SDK in their own compatible environment.
        if sys.version_info >= (3, 13):
            return None
        client = _client()
        if client is None:
            return None
        from research import reserve_muckrock_read
        reserve_muckrock_read()
        return _rows(client, endpoint, params, limit)

def worker_read():
    # stdin carries query arguments only, never account secrets.
    try:
        request = json.load(sys.stdin)
        limit = max(1, min(int(request["limit"]), 25))
        client = _client()
        rows = None if client is None else _rows(client, request["endpoint"], request["params"], limit)
        print(json.dumps(rows))
    except Exception as exc:
        code=exc.code if isinstance(exc,SDKFailure) else error_code(exc)
        print(json.dumps({"error":code if code in SAFE_CODES else "sdk_error"}))
        raise SystemExit(2) from None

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
    if sys.argv[1:] == ["--read"]:
        worker_read()
    elif not sys.argv[1:]:
        enroll()
    else:
        raise SystemExit("Unknown option.")
