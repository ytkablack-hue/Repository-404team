import json
import sqlite3
from contextlib import closing


class Conflict(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS shift (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS visual (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")

    def read_visual(self):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT payload FROM visual WHERE id=1").fetchone()
        return json.loads(row[0]) if row else {}

    def write_visual(self, payload):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO visual VALUES (1, ?)",
                       (json.dumps(payload,ensure_ascii=False,allow_nan=False),))
        return payload

    def read(self):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT payload FROM shift WHERE id=1").fetchone()
        return json.loads(row[0]) if row else None

    def write(self, expected, payload):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT version FROM shift WHERE id=1").fetchone()
            if (row[0] if row else 0) != expected:
                raise Conflict("version: stale state, reload GET /api/shift")
            payload["shift"]["version"] = expected + 1
            payload["plan"]["inputs"]["version"] = expected + 1
            db.execute("INSERT OR REPLACE INTO shift VALUES (1, ?, ?)",
                       (expected + 1, json.dumps(payload, ensure_ascii=False, allow_nan=False)))
        return payload
