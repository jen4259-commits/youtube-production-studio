import os, plistlib, subprocess
HOME = os.path.expanduser("~")
STUDIO_DIR = os.path.join(HOME, "Desktop", "studio_local")
SYNC_SCRIPT = os.path.join(STUDIO_DIR, "sync_studio.py")
DIRECTOR_SCRIPT = os.path.join(STUDIO_DIR, "studio_director.py")
LOG_FILE = os.path.join(STUDIO_DIR, "audit", "auto_sync.log")
LAUNCH_DIR = os.path.join(HOME, "Library", "LaunchAgents")
os.makedirs(LAUNCH_DIR, exist_ok=True)
LABEL = "com.jenniferburdiek.studio.autosync"
PLIST_PATH = os.path.join(LAUNCH_DIR, f"{LABEL}.plist")
plist_data = {
    "Label": LABEL,
    "ProgramArguments": ["/opt/homebrew/bin/python3", SYNC_SCRIPT],
    "StartInterval": 900,
    "RunAtLoad": True,
    "StandardOutPath": LOG_FILE,
    "StandardErrorPath": LOG_FILE,
    "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
}
with open(PLIST_PATH, "wb") as f:
    plistlib.dump(plist_data, f)
subprocess.run(["launchctl", "unload", PLIST_PATH], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run(["launchctl", "load", PLIST_PATH], check=True)
print("[OK] 15-minute auto-sync active:", PLIST_PATH)
zshrc = os.path.join(HOME, ".zshrc")
alias_line = f'\nalias studio="python3 \'{DIRECTOR_SCRIPT}\'"\n'
existing = open(zshrc).read() if os.path.exists(zshrc) else ""
if "alias studio=" not in existing:
    open(zshrc, "a").write(alias_line)
print("[OK] 'studio' shortcut ready.")
