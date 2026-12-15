"""Integer milli-neuron reservations against an externally verified daily ceiling."""
import sqlite3
from datetime import datetime, timezone

def reserve(path, request_id, amount, ceiling, day):
    if type(amount) is not int or type(ceiling) is not int or not 0 < amount <= ceiling <= 10_000_000:
        raise ValueError("Invalid milli-neuron allowance")
    if not isinstance(request_id,str) or not request_id.strip():
        raise ValueError("Missing request identity")
    if day != datetime.now(timezone.utc).date().isoformat():
        raise ValueError("Stale quota day")
    with sqlite3.connect(path,timeout=30) as db:
        db.execute("CREATE TABLE IF NOT EXISTS neuron_reservations(day TEXT, id TEXT, amount INTEGER NOT NULL, PRIMARY KEY(day,id))")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM neuron_reservations WHERE day=? AND id=?",(day,request_id)).fetchone():
            return False
        used=db.execute("SELECT COALESCE(SUM(amount),0) FROM neuron_reservations WHERE day=?",(day,)).fetchone()[0]
        if used+amount>ceiling:
            return False
        db.execute("INSERT INTO neuron_reservations VALUES(?,?,?)",(day,request_id,amount))
        return True
