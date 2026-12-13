from __future__ import annotations

import datetime
import glob
import json
import os
import subprocess
import sys
import time

BASE = os.path.expanduser("~/Desktop/studio_local")
VENV_DIR = os.path.join(BASE, ".venv")
VENV_PY = os.path.join(VENV_DIR, "bin", "python")

os.environ["PATH"] = (
    f"{os.path.join(VENV_DIR, 'bin')}:/opt/homebrew/bin:{os.path.expanduser('~/.local/bin')}:{os.environ.get('PATH', '')}"
)
sys.path.append(os.path.join(BASE, "modules"))

from local_batch_1 import run_local_01, run_local_02, run_local_03, run_local_04, run_local_05, run_local_07
from local_batch_2 import run_local_11, run_local_12, run_local_13, run_local_14, run_local_15
from sync_studio import run_two_way_sync
from tracker_bridge import (
    build_case_brief,
    build_snapshot,
    detect_episode_in_text,
    export_snapshot,
    format_director_context,
    get_case,
    normalize_ep_id,
)


def scan_studio_inventory() -> str:
    """Return a summary of local workspace files and live JiN-Xd tracker totals."""
    scripts = sorted(os.path.basename(f) for f in glob.glob(f"{BASE}/scripts/*") if os.path.isfile(f))
    renders = sorted(
        os.path.basename(f)
        for f in glob.glob(f"{BASE}/cloud_downloads/**/*", recursive=True)
        if os.path.isfile(f)
    )
    audio = sorted(os.path.basename(f) for f in glob.glob(f"{BASE}/audio/*") if os.path.isfile(f))
    snap = build_snapshot()
    s = snap["summary"]
    top = (snap.get("top_buzzword") or {}).get("ep_id", "N/A")
    return (
        f"Scripts: {scripts[-5:]} | Audio: {audio[-5:]} | Cloud Renders: {renders[-5:]} | "
        f"Tracker: {s['total']} cases ({s['posted']} Posted, {s['queued']} Queued, Top Buzz: {top})"
    )


def speak(text: str) -> None:
    """Speak text aloud using Edge Neural TTS with macOS Samantha fallback."""
    print(f"\n[AI DIRECTOR]: {text}")
    mp3 = "/tmp/director_voice.mp3"
    tts_python = VENV_PY if os.path.exists(VENV_PY) else sys.executable
    res = subprocess.run(
        [
            tts_python,
            "-m",
            "edge_tts",
            "--voice",
            "en-US-AndrewMultilingualNeural",
            "--text",
            text,
            "--write-media",
            mp3,
        ],
        capture_output=True,
    )
    if res.returncode == 0 and os.path.exists(mp3) and os.path.getsize(mp3) > 0:
        subprocess.run(["afplay", mp3], check=False)
    else:
        subprocess.run(["say", "-v", "Samantha", text], check=False)


def _build_recognizer():
    """Create and calibrate a SpeechRecognition recognizer once per session."""
    import speech_recognition as sr

    r = sr.Recognizer()
    r.dynamic_energy_threshold = True
    r.pause_threshold = 1.4
    r.phrase_threshold = 0.25
    r.non_speaking_duration = 0.5
    try:
        with sr.Microphone() as source:
            print("\n[CALIBRATING MIC...] One second for room noise...")
            r.adjust_for_ambient_noise(source, duration=0.6)
            r.energy_threshold = max(120.0, min(r.energy_threshold, 900.0))
        return r
    except Exception as exc:
        print(f"\n[MIC UNAVAILABLE]: {exc}")
        return None


_UNSET = object()


def listen_hands_free(recognizer=_UNSET) -> str:
    """Continuously listen hands-free without requiring button clicks or Enter."""
    if recognizer is _UNSET:
        recognizer = _build_recognizer()
    if recognizer is None:
        return input("\n[YOU] (Type message or 'greenlight'): ").strip()

    import speech_recognition as sr

    print("\n[LISTENING...] Speak naturally anytime (no buttons or Enter needed | Ctrl+C to type):")
    while True:
        try:
            time.sleep(0.15)
            with sr.Microphone() as source:
                audio = recognizer.listen(source, timeout=10, phrase_time_limit=25)
            heard = recognizer.recognize_google(audio).strip()
            if heard:
                print(f"[YOU SAID]: {heard}")
                return heard
        except sr.WaitTimeoutError:
            continue
        except sr.UnknownValueError:
            continue
        except sr.RequestError as exc:
            print(f"\n[SPEECH API ERROR]: {exc}")
            return input("\n[YOU] (Type message or 'greenlight'): ").strip()
        except KeyboardInterrupt:
            return input("\n[YOU] (Type message or 'greenlight'): ").strip()
        except Exception as exc:
            print(f"\n[MIC ERROR]: {exc}")
            return input("\n[YOU] (Type message or 'greenlight'): ").strip()


def brain_reply(history: str) -> str:
    """Generate a two-sentence director response grounded in workspace and JiN-Xd tracker."""
    inventory = scan_studio_inventory()
    tracker_ctx = format_director_context(history)
    prompt = (
        "You are the Executive Film & True Crime Studio Director for JiN-Xd Productions ('The Other Side').\n"
        f"Workspace: {inventory}\n"
        f"{tracker_ctx}\n"
        "Keep replies to 2 natural spoken sentences. Use exact tracker counts, case details, host roles "
        "(Karma, Justice, Anon), or top buzzwords when relevant, and ask one sharp creative question.\n"
        f"{history}\nDirector:"
    )
    res = subprocess.run(["ollama", "run", "llama3.2:3b", prompt], capture_output=True, text=True)
    return res.stdout.strip() or "I have your 200-case JiN-Xd tracker and studio workspace loaded. Which episode or idea are we greenlighting?"


def execute_autonomous_production(
    brief: str,
    config: dict | None = None,
    voice_announce: bool = True,
    episode_id: str | None = None,
) -> str:
    """Execute all 15 local production departments and sync outputs to 5TB cloud."""
    _ = config
    norm_ep = normalize_ep_id(episode_id) if episode_id else detect_episode_in_text(brief)
    case = get_case(norm_ep) if norm_ep else None

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    if case:
        ep_id = f"{case['id']}_{ts}"
        full_brief = build_case_brief(case["id"], brief)
        genre = "The Other Side — True Crime Roundtable (Hosts: Karma, Justice, Anon)"
        prod_title = f"{case['id']}: {case['title']}"
    else:
        ep_id = f"PROD_{ts}"
        full_brief = brief
        genre = "Studio Production"
        prod_title = ep_id

    if voice_announce:
        speak(f"Greenlighting {prod_title}. Running all 15 departments now.")

    run_local_11(ep_id, "ALL_15_DEPTS", "GREENLIT", full_brief)
    run_local_04(ep_id)
    if case:
        run_local_07("Karma", "ava_neural", "karma.glb")
        run_local_07("Justice", "andrew_neural", "justice.glb")
        run_local_07("Anon", "macos_alex_48k", "anon.glb")
    else:
        run_local_07("Lead", "andrew_neural", "hero.glb")

    run_local_01(ep_id, genre, full_brief)
    audio_line = (
        f"The Other Side, {case['id']}. {case['title']}. {case['contradiction'][:160]}"
        if case
        else f"Production {ep_id}. {brief[-200:]}"
    )
    wav = run_local_02(audio_line, f"{ep_id}_master.wav")
    job_path = os.path.join(BASE, "render_queue", f"{ep_id}_cloud_gpu_job.json")
    with open(job_path, "w") as f:
        json.dump(
            {
                "episode_id": ep_id,
                "tracker_case_id": case["id"] if case else "",
                "title": prod_title,
                "format": "True Crime Roundtable" if case else "Film",
                "cloud_render_mode": "colab_t4_auto_assemble",
                "bypass_local_source_check": bool((config or {}).get("bypass_local_source_check", True)),
                "hosts": ["Karma", "Justice", "Anon"] if case else ["Lead"],
                "comfyui_visual_prompt": full_brief[-300:],
                "nora_dialogue": full_brief[-200:],
            },
            f,
            indent=2,
        )
    run_local_03()
    run_local_05()
    run_local_12(prod_title, full_brief[:240])
    run_local_13("YouTube", ep_id, wav)
    run_local_14()
    run_local_15(wav)
    run_two_way_sync()
    export_snapshot()

    if voice_announce:
        speak("All 15 departments complete and synced to your 5 terabyte cloud.")
    print(f"[GREENLIGHT COMPLETE] {ep_id}")
    return ep_id


def interactive_voice_studio() -> None:
    """Run interactive studio brainstorming and trigger all 15 departments on greenlight."""
    snap = build_snapshot()
    s = snap["summary"]
    top_ep = (snap.get("top_buzzword") or {}).get("ep_id", "")
    top_msg = f" Today's top buzzword case is {top_ep}." if top_ep else ""
    speak(
        f"Studio Director online. Your JiN-Xd tracker has {s['total']} cases with {s['queued']} queued.{top_msg} "
        "What episode or scene are we building today?"
    )
    recognizer = _build_recognizer()
    convo = ""
    while True:
        user_msg = listen_hands_free(recognizer)
        if not user_msg:
            continue
        if user_msg.lower() in {"exit", "quit"}:
            speak("Studio Director signing off.")
            return
        if any(w in user_msg.lower() for w in ["greenlight", "make it", "build it", "run it", "go ahead"]):
            convo += f"\nCreator: {user_msg}"
            break
        convo += f"\nCreator: {user_msg}"
        reply = brain_reply(convo)
        convo += f"\nDirector: {reply}"
        speak(reply)

    detected_ep = detect_episode_in_text(convo)
    execute_autonomous_production(convo, episode_id=detected_ep)


if __name__ == "__main__":
    if (
        os.path.exists(VENV_PY)
        and os.path.abspath(sys.prefix) != os.path.abspath(VENV_DIR)
        and sys.argv
        and sys.argv[0] not in ("", "-c", "-m")
    ):
        os.execv(VENV_PY, [VENV_PY] + sys.argv)
    if "--greenlight-env" in sys.argv:
        brief_text = os.environ.get("STUDIO_BRIEF", "").strip()
        episode_arg = os.environ.get("STUDIO_EPISODE_ID", "").strip() or None
        if not brief_text and not episode_arg:
            raise SystemExit("STUDIO_BRIEF and STUDIO_EPISODE_ID are both empty.")
        execute_autonomous_production(brief_text, {}, voice_announce=False, episode_id=episode_arg)
    else:
        interactive_voice_studio()
