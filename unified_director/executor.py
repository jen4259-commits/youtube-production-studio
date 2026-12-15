"""Run an explicitly configured worker command and verify its output before completion."""
import hashlib, subprocess, pathlib
def execute(gateway, token, command, output, timeout=120):
    output=pathlib.Path(output)
    if output.exists():
        raise FileExistsError(output)
    gateway.submit(token,"started",{})
    try:
        subprocess.run(command,check=True,timeout=timeout,shell=False,capture_output=True)
        if not output.is_file() or output.is_symlink() or output.stat().st_size==0:
            raise ValueError("Missing or empty artifact")
        with output.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        receipt={"path":str(output),"sha256":digest,"bytes":output.stat().st_size}
        gateway.submit(token,"finished",receipt)
        return receipt
    except Exception as e:
        gateway.submit(token,"failed",{"error":type(e).__name__})
        gateway.submit(token,"issue",{"error":type(e).__name__})
        raise
