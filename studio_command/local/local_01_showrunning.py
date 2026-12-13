import datetime
import subprocess


def run_local_01(title: str, genre: str, beat: str) -> str:
    prompt = (
        f"Write a formatted screenplay scene for '{title}' ({genre}). Beat:"
        f" {beat}"
    )
    res = subprocess.run(
        ["ollama", "run", "llama3.2:3b", prompt], capture_output=True, text=True
    )
    out_file = f"local_{title.lower().replace(' ', '_')}.fountain"
    with open(out_file, "w") as f:
        f.write(
            f"Title: {title}\nDate: {datetime.date.today()}\n\n{res.stdout.strip()}"
        )
    return out_file


if __name__ == "__main__":
    print(
        run_local_01(
            "Episode One", "True Crime Documentary", "Archive file discovery"
        )
    )
