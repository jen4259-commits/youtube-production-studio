import sqlite3


def run_local_07(
    character: str, voice_id: str = "macos_alex", rig: str = "hero.glb"
) -> str:
    conn = sqlite3.connect("local_talent.db")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cast (character TEXT, voice_id TEXT, rig"
        " TEXT)"
    )
    conn.execute(
        "INSERT INTO cast VALUES (?, ?, ?)", (character, voice_id, rig)
    )
    conn.commit()
    conn.close()
    return f"Assigned {character} -> {voice_id}"


if __name__ == "__main__":
    print(run_local_07("Lead Investigator"))
