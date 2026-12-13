import csv, datetime, glob, json, os, platform, shutil, sqlite3, subprocess, tempfile, time
BASE = os.path.expanduser("~/Desktop/studio_local")

def run_local_09() -> dict:
    t0 = time.time()
    subprocess.run(["ollama", "run", "llama3.2:3b", "Reply OK."], capture_output=True, text=True)
    return {"arch": platform.machine(), "latency_sec": round(time.time() - t0, 3)}

def run_local_10() -> int:
    jobs = sorted(glob.glob(os.path.join(BASE, "render_queue", "*.blend")))
    for b in jobs:
        out = os.path.join(BASE, "renders_720p", os.path.basename(b).replace(".blend", "_local.mp4"))
        subprocess.run(["blender", "-b", b, "-o", out, "-a"], check=True)
    return len(jobs)

def run_local_11(ep: str, dept: str, status: str, note: str = "") -> str:
    conn = sqlite3.connect(os.path.join(BASE, "audit", "local_command.db"))
    conn.execute("CREATE TABLE IF NOT EXISTS log (ts TEXT, ep TEXT, dept TEXT, status TEXT, note TEXT)")
    conn.execute("INSERT INTO log VALUES (?, ?, ?, ?, ?)", (datetime.datetime.now(datetime.timezone.utc).isoformat(), ep, dept, status, note))
    conn.commit()
    conn.close()
    return f"{ep} | {dept} -> {status}"
def run_local_12(show: str, logline: str) -> str:
    out = os.path.join(BASE, "press", "local_epk.json")
    json.dump({"show": show, "date": str(datetime.date.today()), "logline": logline}, open(out, "w"), indent=2)
    return out

def run_local_13(platform_name: str, post_text: str, media_path: str) -> str:
    out = os.path.join(BASE, "social", "local_social_queue.csv")
    with open(out, "a", newline="") as f:
        csv.writer(f).writerow([datetime.datetime.now(datetime.timezone.utc).isoformat(), platform_name, post_text, media_path])
    return out

def run_local_14() -> dict:
    _, _, free = shutil.disk_usage("/")
    return {"free_gb": round(free / (1024**3), 2)}

def run_local_15(media_path: str) -> dict:
    out = os.path.join(BASE, "audit", "local_audit.json")
    rep = {"cost_usd": 0.00, "paid_api_calls": 0, "media_exists": os.path.exists(media_path)}
    json.dump(rep, open(out, "w"), indent=2)
    return rep
