"""Director-only audition; never used for production host narration."""
import hashlib, json, subprocess, sys, wave
from pathlib import Path
def synthesize(text, output, root=None):
    root = Path(root or Path.home() / "CrUsH-3D")
    model = root / "models/director-voice/en_US-ryan-high.onnx"
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    subprocess.run([str(root/"engines/director-voice/bin/python"), "-m", "piper", "-m", str(model), "-f", str(output)], input=text, text=True, check=True, timeout=120)
    with wave.open(str(output)) as audio:
        duration = audio.getnframes()/audio.getframerate()
        if duration <= 0:
            raise ValueError("Empty audio")
    return {"status":"audition_pending_approval","duration":duration,"sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"model_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),"publication_approved":False}
if __name__ == "__main__":
    print(json.dumps(synthesize(sys.argv[1],sys.argv[2])))
