"""Prepare local wardrobe reference packs for Flow, using original media only.

No generation requests, uploads, credits, or approval changes. A new wide
reference must be reviewed before deriving the closeups from it.
"""
from __future__ import annotations
import argparse
import json
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4
from crushd_wardrobe import LOOKS, ANGLES, IDENTITY_RULES, digest, register

REFERENCES={
    "01_CAST_LAYOUT":"groupstay_tuned.mp4",
    "02_KARMA_IDENTITY":"00_karma_intro_2 sides.mp4",
    "03_ANONYMOUS_IDENTITY":"06_anon_to_justice.mp4",
    "04_JUSTICE_IDENTITY":"07_justice_legal_standard.mp4",
    "05_DIAMOND_STUDIO_INSPIRATION":"Hosts_introducing_production_studio_ab1209dc_1080p.mp4",
    "06_KARMA_ALTERNATE_STYLE":"breakin_karma_alt_blazer.mp4",
    "07_JUSTICE_ALTERNATE_STYLE":"breakin_justice_alt_blazer.mp4",
}
HAIR={
    "01_signature":{"karma":"down","justice":"up"},
    "02_midnight":{"karma":"up","justice":"down"},
    "03_amethyst":{"karma":"down","justice":"up"},
    "04_platinum":{"karma":"up","justice":"down"},
}
STUDIO=("Create one consistent premium investigative roundtable set: midnight-black walls, "
        "frosted glass, subtle crushed-diamond surfaces, moody amethyst and midnight-blue lighting, "
        "a black roundtable and a large blank flat television for later evidence insertion. "
        "No warm library, exposed brick office, pink detective room or invented text/logo. "
        "Use the diamond-studio reference only for design inspiration, not cast placement. "
        "Maintain consistent screen position, table shape, chairs, props and lighting in every angle.")
LAYOUT=("From camera viewpoint: Justice on the left, Karma centered, Anonymous on the right. "
        "Use the labeled individual references for their identities, not the old group shot alone. "
        "The old group image is composition guidance only. Never swap the two women or combine their features.")
def prompts(look):
    hair=HAIR[look]
    styles="\n".join(role.title()+": "+style for role,style in LOOKS[look].items())
    wide=(IDENTITY_RULES+"\n"+STUDIO+"\n"+LAYOUT+
          "\nWardrobe for this episode:\n"+styles+
          "\nKarma hair: "+hair["karma"]+". Justice hair: "+hair["justice"]+
          ".\nCreate a single photorealistic 16:9 wide studio reference still. All three seated, "
          "hands relaxed, neutral engaged expressions, mouths closed, no dialogue. "
          "Keep the blank TV visible; no collage, titles, captions or graphic overlays.")
    shots={}
    for role in ANGLES[1:]:
        shots[role]=("Use the APPROVED wide reference for this exact wardrobe and room as the primary composition and "
                     "continuity source, plus the individual "+role+" identity reference. "
                     "Generate a single 16:9 chest-up camera angle of "+role+" seated in the SAME position, "
                     "same clothes, hair, jewelry, lighting, background geometry and eyeline as the wide shot. "
                     "No wardrobe, face or studio changes. Mouth closed, attentive neutral expression. "
                     "No extra people in foreground, text, graphics or logos.")
    return {"wide":wide,**shots}

def build_pack(host_root, destination):
    host_root=Path(host_root)
    destination=Path(destination)
    missing=[name for name in REFERENCES.values() if not (host_root/name).is_file()]
    if missing:raise FileNotFoundError("Missing original references: "+", ".join(missing))
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise RuntimeError("FFmpeg not found.")
    destination.mkdir(parents=True,exist_ok=False)
    refdir=destination/"Original_References"
    refdir.mkdir()
    receipts=[]
    for label,name in REFERENCES.items():
        src=host_root/name
        out=refdir/(label+".png")
        subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-ss","1","-i",str(src),
                        "-frames:v","1",str(out)],check=True,timeout=60)
        if not out.is_file() or not out.stat().st_size:raise ValueError("Frame extraction failed: "+name)
        receipts.append({"label":label,"source":str(src),"frame":str(out),"sha256":digest(out)})
    for look in LOOKS:
        folder=destination/look
        folder.mkdir()
        for angle,prompt in prompts(look).items():
            (folder/("PROMPT_"+angle.upper()+".txt")).write_text(prompt,encoding="utf-8")
        (folder/"SAVE_GENERATED_IMAGES_HERE").mkdir()
    (destination/"REACTION_VIDEO_PROMPT.txt").write_text(
        "Animate the selected approved reference image without changing the person, outfit, hair, jewelry, studio or camera angle. "
        "Five to eight seconds of natural silent listening: subtle breathing, occasional blink, restrained nod, mouth closed, "
        "no speaking, no music, no text, no new props, locked camera. 16:9. This is reaction footage, not a speaking performance.",
        encoding="utf-8")
    (destination/"START_HERE.txt").write_text(
        "1. Start with 01_signature. Use the labeled individual identity PNGs, cast layout, and diamond studio inspiration.\n"
        "2. Generate only the wide reference with PROMPT_WIDE.txt. Review faces, room, wardrobe and hair.\n"
        "3. Save the approved wide as wide.png in SAVE_GENERATED_IMAGES_HERE.\n"
        "4. Use that wide plus the correct individual identity image for each remaining prompt. Save karma.png, anon.png and justice.png in the same folder.\n"
        "5. Compare all four images before approving. Do not generate any video until the stills match.\n"
        "6. Repeat with another collection only when wanted. Old references are not new-set approval.\n"
        "7. Use REACTION_VIDEO_PROMPT.txt for silent listening shots after still approval.\n",
        encoding="utf-8")
    (destination/"reference_receipt.json").write_text(json.dumps({"private_only":True,"generated":False,"approved":False,"references":receipts},indent=2),encoding="utf-8")
    return destination

def register_pack(folder, look, approved):
    folder=Path(folder).expanduser().resolve()
    hair=HAIR[look]
    assets={angle:folder/(angle+".png") for angle in ANGLES}
    # Ensure readable images before handing off to the existing checksum registry.
    from PIL import Image
    for p in assets.values():
        with Image.open(p) as im:
            if im.format!="PNG" or im.width<640 or im.height<360:
                raise ValueError("Expected a readable 640x360 or larger PNG: "+str(p))
            im.verify()
    return register(look,assets,karma_hair=hair["karma"],justice_hair=hair["justice"],approved=approved)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--register",type=Path)
    p.add_argument("--look",choices=LOOKS,default="01_signature")
    p.add_argument("--approved",action="store_true")
    args=p.parse_args()
    if args.register:
        print(json.dumps(register_pack(args.register,args.look,args.approved),indent=2))
        return
    from legacy_production_bridge import preflight
    from jinxd_production import HOST_MEDIA_RELATIVE
    root=Path(preflight()["library"])/HOST_MEDIA_RELATIVE
    dest=Path.home()/"Desktop"/("CrUsH-3d_Flow_Wardrobe_"+uuid4().hex[:8])
    build_pack(root,dest)
    print(dest,flush=True)
    subprocess.run(["open",str(dest)],check=False)
if __name__=="__main__":main()
