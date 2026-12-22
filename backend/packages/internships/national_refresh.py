"""Coordinate the API and the single nationwide catalog worker in their shared volume."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4


def catalog_home():
    return Path(os.environ.get("JOBRADAR_HOME") or Path.home() / ".jobradar")


@contextmanager
def connection(home):
    home.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(home / ".national-refresh.sqlite3", timeout=15)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, state TEXT, updated REAL)")
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def request_run(home):
    with connection(home) as db:
        current = db.execute("SELECT id FROM runs WHERE state='running'").fetchone()
        if current:
            return current[0]
        key = uuid4().hex
        db.execute("DELETE FROM runs WHERE updated < ?", (time.time() - 7 * 86400,))
        db.execute("INSERT INTO runs VALUES (?, 'running', ?)", (key, time.time()))
        return key


def latest(home):
    with connection(home) as db:
        return db.execute("SELECT id, state, updated FROM runs ORDER BY updated DESC LIMIT 1").fetchone()


def status(home, key):
    with connection(home) as db:
        row = db.execute("SELECT state FROM runs WHERE id=?", (key,)).fetchone()
        return row[0] if row else None


def finish(home, key, state):
    with connection(home) as db:
        db.execute("UPDATE runs SET state=?, updated=? WHERE id=?", (state, time.time(), key))
