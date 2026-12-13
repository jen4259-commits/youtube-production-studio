import datetime, hashlib, json, os, sqlite3, subprocess
BASE = os.path.expanduser("~/Desktop/studio_local")

def run_local_01(title: str, genre: str, beat: str) -> str:
    prompt = f"Write a formatted screenplay scene for '{title}' ({genre}). Beat: {beat}"
    res = subprocess.run(["ollama", "run", "llama3.2:3b", prompt], capture_output=True, text=True)
    out = os.path.join(BASE, "scripts", f"{title.lower().replace(' ', '_')}.fountain")
    open(out, "w").write(f"Title: {title}\nDate: {datetime.date.today()}\n\n{res.stdout.strip()}")
    return out

def _select_voice() -> str:
    voices = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout.splitlines()
    for candidate in ("Alex", "Daniel", "Samantha"):
        if any(line.startswith(f"{candidate} ") for line in voices):
            return candidate
    return ""

def run_local_02(text: str, out_name: str = "local_master_lufs14.wav") -> str:
    tmp = os.path.join(BASE, "audio", "temp.aiff")
    wav = os.path.join(BASE, "audio", out_name)
    voice = _select_voice()
    cmd = ["say", "-v", voice, "-o", tmp, text] if voice else ["say", "-o", tmp, text]
    subprocess.run(cmd, check=True)
    subprocess.run(["ffmpeg", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "1", wav], check=True)
    if os.path.exists(tmp): os.remove(tmp)
    return wav
def run_local_03() -> str:
    manifest = os.path.join(BASE, "legal", "local_checksums.sha256")
    with open(manifest, "w") as out:
        for root, _, files in os.walk(BASE):
            for name in sorted(files):
                p = os.path.join(root, name)
                out.write(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {p}\n")
    return manifest

def run_local_04(project: str) -> str:
    rec = {"project": project, "rights_holder": "Jennifer Burdiek", "cost_usd": 0.00, "status": "CLEARED_LOCAL_IP"}
    out = os.path.join(BASE, "legal", "local_chain_of_title.json")
    json.dump(rec, open(out, "w"), indent=2)
    return out

def run_local_05() -> str:
    cat = [{"file": os.path.join(r, f), "bytes": os.path.getsize(os.path.join(r, f))} for r, _, fs in os.walk(BASE) for f in sorted(fs)]
    out = os.path.join(BASE, "audit", "local_mam_index.json")
    json.dump(cat, open(out, "w"), indent=2)
    return out

def run_local_07(character: str, voice_id: str = "macos_alex", rig: str = "hero.glb") -> str:
    conn = sqlite3.connect(os.path.join(BASE, "legal", "local_talent.db"))
    conn.execute("CREATE TABLE IF NOT EXISTS cast (character TEXT, voice_id TEXT, rig TEXT)")
    conn.execute("INSERT INTO cast VALUES (?, ?, ?)", (character, voice_id, rig))
    conn.commit()
    conn.close()
    return f"Assigned {character} -> {voice_id}"
