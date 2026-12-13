import json
import os
import urllib.request


def run_cloud_01(
    title: str,
    genre: str,
    beat: str,
    ollama_url: str = "",
) -> str:
    endpoint = ollama_url or os.environ.get("OLLAMA_API_URL", "http://localhost:11434/api/generate")
    payload = json.dumps({
        "model": "qwen2.5:32b",
        "prompt": (
            f"Write a full multi-scene screenplay for '{title}' ({genre}). Beat:"
            f" {beat}"
        ),
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        endpoint, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        text = json.loads(resp.read().decode())["response"]
    out = f"/content/5tb_workspace/scripts/{title.lower().replace(' ', '_')}.fountain"
    with open(out, "w") as f:
        f.write(text)
    return out


if __name__ == "__main__":
    print("Cloud 32B Showrunner ready.")
