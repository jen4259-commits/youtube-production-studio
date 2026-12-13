import datetime
import sqlite3


def run_local_11(episode: str, dept: str, status: str, note: str = "") -> str:
    conn = sqlite3.connect("local_command.db")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS log (ts TEXT, ep TEXT, dept TEXT, status TEXT,"
        " note TEXT)"
    )
    conn.execute(
        "INSERT INTO log VALUES (?, ?, ?, ?, ?)",
        (
            datetime.datetime.now(datetime.timezone.utc).isoformat(),
            episode,
            dept,
            status,
            note,
        ),
    )
    conn.commit()
    conn.close()
    return f"{episode} | {dept} -> {status}"


if __name__ == "__main__":
    print(run_local_11("EP01", "ALL_LOCAL", "READY"))
