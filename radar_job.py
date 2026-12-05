"""Single-instance local radar runner, suitable for launchd."""
import fcntl
import os
from pathlib import Path
import sys
from editorial_radar import main

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    os.chdir(root)
    (root/"radar").mkdir(exist_ok=True)
    with (root/"radar"/"job.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Radar already running; skipped.")
            sys.exit(0)
        if len(sys.argv)==1:
            sys.argv += ["--queue-root","projects"]
        main()
