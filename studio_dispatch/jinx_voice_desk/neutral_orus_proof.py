"""One neutral Orus sample only. Never pass desk dialogue or a transcript."""
import argparse, base64, json, os, urllib.request, urllib.error, wave
from pathlib import Path
URL="https://generativelanguage.googleapis.com/v1beta/interactions"
TEXT="Good evening. The studio is ready whenever you are."
def payload():
 return {"model":"gemini-3.8-flash-tts","store":False,"input":[{"type":"user_input","content":[{"type":"text","text":TEXT,"annotations":[{"type":"speech_metadata","style":"warm, grounded, conversational"}]}]}],"response_format":{"type":"audio","mime_type":"audio/l16","sample_rate":24000},"generation_config":{"speech_config":[{"voice":"Orus"}]}}
def decode(response):
 for step in response.get("steps",[]):
  if step.get("type")!="model_output": continue
  for c in step.get("content",[]):
   if c.get("type")!="audio": continue
   if c.get("mime_type") not in ("audio/l16","audio/L16"): continue
   a=base64.b64decode(c["data"],validate=True)
   if 2400<=len(a)<=2400000 and len(a)%2==0:return a
 raise ValueError("No valid Orus audio")
def run(path):
 if os.environ.get("JINX_ORUS_UNBILLED_PROJECT_VERIFIED")!="1":
  raise SystemExit("STOP: unbilled project has not been confirmed")
 key=os.environ.get("STUDIO_GEMINI_TTS_KEY")
 if not key: raise SystemExit("STOP: no studio secret configured")
 if path.exists(): raise SystemExit("STOP: preview filename already exists")
 req=urllib.request.Request(URL,json.dumps(payload()).encode(),{"Content-Type":"application/json","x-goog-api-key":key})
 try:
  with urllib.request.urlopen(req,timeout=40) as r: sample=decode(json.load(r))
 except urllib.error.HTTPError as e: raise SystemExit(f"Google returned HTTP {e.code}; no paid fallback was attempted")
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as out:
  with wave.open(out,"wb") as w:w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(sample)
 print("Neutral Orus preview saved. Not the exact ChatGPT voice.")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("output",type=Path);run(p.parse_args().output)
