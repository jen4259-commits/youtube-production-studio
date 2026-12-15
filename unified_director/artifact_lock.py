"""POSIX advisory artifact locks and atomic no-overwrite publication."""
import os, fcntl, tempfile
from pathlib import Path
from contextlib import contextmanager
@contextmanager
def artifact_lock(path):
    p=Path(path)
    fd=os.open(str(p)+".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)
def publish_bytes(path,data):
    p=Path(path)
    if not data: raise ValueError("Empty artifact")
    with artifact_lock(p):
        fd,tmp=tempfile.mkstemp(dir=p.parent)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            os.link(tmp,p)
        finally:
            os.unlink(tmp)
