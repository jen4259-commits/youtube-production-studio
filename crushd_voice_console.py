"""Private two-way spoken console for the local JiN-Xd studio.
Uses macOS microphone, installed local Whisper, local Ollama and macOS say.
No arbitrary shell execution from speech or model output."""
import json, os, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
HOME=Path.home()
REPORTS=HOME/"JiNXd_Diamond_Diagnostics/Launcher/reports"
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",JINXD_TTS_PROVIDER="local")
MODEL=os.getenv("OLLAMA_MODEL","qwen3:1.7b")

def speak(text):
    print(text,flush=True)
    subprocess.run(["say",text],check=False)

def button():
    p=subprocess.run(["osascript","-e",'button returned of (display dialog "Speak an instruction or ask for a production update. Recording starts after you click Talk." buttons {"Exit", "Talk"} default button "Talk" cancel button "Exit")'],capture_output=True,text=True)
    return p.returncode==0 and p.stdout.strip()=="Talk"

def listen():
    from legacy_production_bridge import preflight, transcript_cues
    c=preflight()
    with tempfile.TemporaryDirectory(prefix="jinxd-voice-") as tmp:
        wav=Path(tmp)/"speech.wav"; srt=Path(tmp)/"speech.srt"
        speak("I'm listening. You have fifteen seconds.")
        subprocess.run(["afplay","/System/Library/Sounds/Tink.aiff"],check=False)
        subprocess.run(["ffmpeg","-nostdin","-v","error","-f","avfoundation","-i",os.getenv("JINXD_MIC_INPUT",":default"),"-t","15","-ar","16000","-ac","1",str(wav)],check=True)
        subprocess.run([c["whisper_python"],str(Path(c["scripts"])/"faster_whisper_runner.py"),str(wav),str(srt),"--model",os.getenv("JINXD_WHISPER_MODEL","small"),"--coverage",str(Path(tmp)/"coverage.json")],check=True)
        return " ".join(x["text"] for x in transcript_cues(srt)).strip()

def latest_status():
    from legacy_production_bridge import preflight
    c=preflight()
    states=c["voice_samples_present"]
    shared=Path(os.getenv("CRUSH3D_SHARED_ROOT",str(HOME/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d")))/"Director_Queue"
    jobs=list(shared.glob("*/job.json")) if shared.is_dir() else []
    rendered=0
    for job in jobs:
        try:
            row=json.loads((job.parent/"result.json").read_text())
            if row.get("status")=="rendered_pending_review" and (job.parent/"animation.mp4").is_file():rendered+=1
        except (OSError,ValueError):pass
    return ("Approved voice references present: "+", ".join(k for k,v in states.items() if v)+
            ". Missing: "+(", ".join(k for k,v in states.items() if not v) or "none")+
            f". Animation queue: {len(jobs)} jobs, {rendered} rendered pending review. Free disk: {c['free_disk_gb']} gigabytes. Publication remains off.")

def reply(text, history):
    t=text.lower()
    if any(x in t for x in ("production status","how far","where are we","what's the status","progress update","what is the status","give me an update")):
        return latest_status()
    if t.startswith(("save idea","capture idea","new assignment","produce ","make an episode","build an episode","start episode")):
        from crushd_idea_vault import capture
        capture(text,show="The Other Side")
        return "I saved that production request in your private idea inbox. It has not started a render."
    system=("You are the local JiN-Xd studio assistant, not ChatGPT. Keep replies short and spoken naturally. "
            "Never claim to have run work, accessed websites, checked facts, changed files or published anything. "
            "No commands are executed from your answers. Explain what is known and what is not. "
            "Editorial policy: respect victims, defense counsel, due process, challenge police conduct, distinguish allegations and findings. ")
    messages=[{"role":"system","content":system}]+history[-8:]+[{"role":"user","content":text}]
    request=urllib.request.Request("http://127.0.0.1:11434/api/chat",data=json.dumps({"model":MODEL,"messages":messages,"stream":False,"options":{"num_ctx":4096,"num_predict":180}}).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(request,timeout=90) as response:
        answer=json.load(response)["message"]["content"].strip()
    history.extend([{"role":"user","content":text},{"role":"assistant","content":answer}])
    return answer or "I could not form a response."

def main():
    os.chdir(ROOT)
    history=[]
    speak("JiN-Xd voice console is ready. Click Talk to speak. I can answer aloud, check production status, and save assignments.")
    while button():
        try:
            text=listen()
            if not text: speak("I did not catch that. Try again.");continue
            print("YOU:",text,flush=True)
            if text.lower().strip(" .!?") in {"exit","quit","stop listening","goodbye"}:break
            speak(reply(text,history))
        except Exception as exc:
            print(type(exc).__name__,str(exc),flush=True)
            speak("I could not complete that request. Check the microphone permission, local transcription, or Ollama. No production files were changed.")
    speak("Voice console closed.")
if __name__=="__main__":main()
