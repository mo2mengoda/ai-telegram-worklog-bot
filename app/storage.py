"""SQLite storage for work records."""
from __future__ import annotations
import csv, io, json, sqlite3, datetime as dt
from .extractor import Record

SCHEMA = """CREATE TABLE IF NOT EXISTS records(
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, author TEXT,
 client TEXT, equipment TEXT, issue TEXT, action TEXT, parts TEXT, status TEXT, raw TEXT)"""

class Store:
    def __init__(self, path: str = "data/worklog.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute(SCHEMA); self.db.commit()

    def add(self, rec: Record, author: str = "", when: dt.datetime | None = None) -> int:
        when = when or dt.datetime.now(dt.timezone.utc)
        cur = self.db.execute(
            "INSERT INTO records(created_at,author,client,equipment,issue,action,parts,status,raw) VALUES(?,?,?,?,?,?,?,?,?)",
            (when.isoformat(timespec="seconds"), author, rec.client, rec.equipment, rec.issue, rec.action,
             json.dumps(rec.parts, ensure_ascii=False), rec.status, rec.raw))
        self.db.commit(); return cur.lastrowid

    def search(self, text: str, since: dt.datetime | None = None) -> list[sqlite3.Row]:
        q = "SELECT * FROM records WHERE (client LIKE ? OR equipment LIKE ? OR issue LIKE ?)"
        args: list = [f"%{text}%"] * 3
        if since:
            q += " AND created_at >= ?"; args.append(since.isoformat(timespec="seconds"))
        return self.db.execute(q + " ORDER BY created_at DESC", args).fetchall()

    def close(self, rec_id: int) -> bool:
        cur = self.db.execute("UPDATE records SET status='closed' WHERE id=?", (rec_id,)); self.db.commit()
        return cur.rowcount == 1

    def between(self, start: dt.datetime, end: dt.datetime) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM records WHERE created_at >= ? AND created_at < ? ORDER BY created_at",
                               (start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds"))).fetchall()

    def export_csv(self) -> bytes:
        rows = self.db.execute("SELECT * FROM records ORDER BY created_at").fetchall()
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(["id", "created_at", "author", "client", "equipment", "issue", "action", "parts", "status"])
        for r in rows:
            w.writerow([r["id"], r["created_at"], r["author"], r["client"], r["equipment"], r["issue"], r["action"],
                        ", ".join(json.loads(r["parts"] or "[]")), r["status"]])
        return ("﻿" + buf.getvalue()).encode("utf-8")   # BOM so Excel opens UTF-8 correctly

def weekly_summary(rows) -> str:
    if not rows:
        return "Weekly summary: no jobs logged this week."
    closed = sum(1 for r in rows if r["status"] == "closed")
    by_client: dict[str, int] = {}
    for r in rows: by_client[r["client"] or "?"] = by_client.get(r["client"] or "?", 0) + 1
    top = ", ".join(f"{c} ({n})" for c, n in sorted(by_client.items(), key=lambda x: -x[1])[:5])
    still_open = [f"#{r['id']} {r['client']} / {r['equipment']}: {r['issue']}" for r in rows if r["status"] != "closed"]
    lines = [f"Weekly summary: {len(rows)} jobs, {closed} closed, {len(rows)-closed} open.", f"By client: {top}"]
    if still_open:
        lines.append("Still open:"); lines += [f"- {s}" for s in still_open[:10]]
    return "\n".join(lines)
