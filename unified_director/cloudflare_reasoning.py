"""Cloudflare inference adapter. Caller must authorize quota before each request."""
import json
import os
import re
import urllib.request

MODEL = "@cf/meta/llama-3.1-8b-instruct"
STUDIO = ("CrUsH-3D is the Autonomous Creative Engine of JiN-Xd Productions, "
          "a digital film, animation, television, documentary and game production studio. "
          "Never claim unverified work, invent evidence, grant permissions or authorize spending.")

def propose(worker, task, *, reserve, max_tokens=96):
    if type(max_tokens) is not int or max_tokens not in (96, 512, 1024):
        raise ValueError("Unsupported reasoning profile")
    account = os.environ["CF_ACCOUNT_ID"]
    token = os.environ["CF_API_TOKEN"]
    if not re.fullmatch(r"[a-f0-9]{32}", account):
        raise ValueError("Invalid account identifier")
    if not token or not callable(reserve):
        raise PermissionError("Missing credentials or quota authority")
    identity = {k: worker[k] for k in ("name", "role", "department")}
    messages = [{"role":"system","content":STUDIO + "\nAssigned identity: " + json.dumps(identity)},
                {"role":"user","content":task}]
    body = json.dumps({"messages":messages,"max_tokens":max_tokens,"temperature":0.2}).encode()
    if len(body)>4096:
        raise ValueError("Request exceeds commissioning bound")
    if reserve() is not True:
        raise PermissionError("Quota not authorized")
    req = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}",
        data=body, headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        result = json.load(response)
    if result.get("success") is not True:
        raise RuntimeError("Inference rejected")
    payload = result["result"]
    answer = payload.get("response")
    if not isinstance(answer,str) or not answer.strip():
        raise ValueError("Empty inference")
    return {"state":"PROPOSAL","text":answer,"provider":"cloudflare","model":MODEL,
            "usage":payload.get("usage",{})}
