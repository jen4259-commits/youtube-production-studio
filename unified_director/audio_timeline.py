import hashlib
import wave
from fractions import Fraction
from pathlib import Path

def build_timeline(turns, approved_receipts):
    cursor=Fraction(0)
    result=[]
    for turn in turns:
        speaker=turn["speaker"]
        if speaker not in {"karma","anon","justice"}:
            raise ValueError("Unknown host")
        p=Path(turn["path"])
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing audio")
        with p.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        if approved_receipts.get((speaker,digest)) is not True:
            raise PermissionError("Unapproved host audio")
        with wave.open(str(p),"rb") as w:
            frames,rate=w.getnframes(),w.getframerate()
            if frames<=0 or rate<=0:
                raise ValueError("Empty audio")
            if len(w.readframes(frames))!=frames*w.getnchannels()*w.getsampwidth():
                raise ValueError("Truncated audio")
        duration=Fraction(frames,rate)
        result.append({"speaker":speaker,"path":str(p),"sha256":digest,"start":float(cursor),"end":float(cursor+duration)})
        cursor+=duration
    if not result:
        raise ValueError("Empty narration")
    return result
