"""Explicit per-turn Orus for non-private sessions. Never sends history or audio."""
import base64, io, json, os, threading, time, urllib.request, wave
URL="https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL="gemini-3.8-flash-tts"
lock=threading.Lock()
last=0.
blocked_until=0.
def ready():
    return os.environ.get("JINX_ORUS_UNBILLED_PROJECT_VERIFIED")=="1" and bool(os.environ.get("GEMINI_API_KEY"))
def render(text, opener=urllib.request.urlopen):
    global last, blocked_until
    disabled={"voice_status":"ORUS_UNAVAILABLE_CAPTIONS"}
    if not ready() or not isinstance(text,str) or not 1<=len(text)<=2500:
        return disabled
    now=time.monotonic()
    with lock:
        if now < blocked_until or (last and now-last<5):
            return disabled
        last=now
    body={"model":MODEL,"store":False,"input":[{"type":"user_input","content":[{"type":"text","text":text,"annotations":[{"type":"speech_metadata","style":"warm, grounded, conversational"}]}]}],"response_format":{"type":"audio"},"generation_config":{"speech_config":[{"voice":"Orus"}]}}
    req=urllib.request.Request(URL,json.dumps(body).encode(),{"Content-Type":"application/json","x-goog-api-key":os.environ["GEMINI_API_KEY"]})
    try:
        with opener(req,timeout=20) as r:
            data=json.loads(r.read(4_000_001))
        if data.get("status")!="completed":
            return disabled
        for step in data.get("steps",[]):
            if step.get("type")!="model_output":
                continue
            for c in step.get("content",[]):
                if c.get("type")!="audio" or c.get("mime_type")!="audio/wav":
                    continue
                audio=base64.b64decode(c["data"],validate=True)
                with wave.open(io.BytesIO(audio),"rb") as w:
                    if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,24000):
                        continue
                    if not 2400<=len(w.readframes(w.getnframes()))<=2_880_000:
                        continue
                return {"voice_status":"ORUS_AUDIO_RETURNED","audio":c["data"]}
    except Exception as e:
        if getattr(e,"code",None) in (401,402,403,429):
            with lock:
                blocked_until=time.monotonic()+300
    return disabled
