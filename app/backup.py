"""Keeps the app's data safe on Render's free plan.

The free web server's disk is wiped whenever Render restarts it, so on its own the
SQLite database and the uploaded photos would be lost. When BACKUP_DATABASE_URL points
to a Postgres database, this module:

- on startup, before anything else, restores the latest copy of the database and photos
  if this server has none yet (a fresh disk after a restart or a deploy);
- every few seconds, if anything changed, saves a fresh copy (one compressed file holding
  the SQLite database and the media folder) to Postgres, keeping the copy before it too;
- saves once more when the server is shutting down.

Without BACKUP_DATABASE_URL it does nothing, so local runs and tests are unchanged.
"""
import io
import logging
import os
import sqlite3
import tarfile
import tempfile
import threading
import time
from pathlib import Path

log = logging.getLogger("backup")
TABLE = "app_snapshots"
_state = {"last_saved": None, "last_error": None, "restored": False, "bytes": 0}
_lock = threading.Lock()
_signature = None


def url() -> str:
    return os.getenv("BACKUP_DATABASE_URL", "").strip()


def enabled() -> bool:
    return bool(url())


def status() -> dict:
    return {"on": enabled(), "last_saved": _state["last_saved"], "restored": _state["restored"],
            "ok": enabled() and _state["last_error"] is None and _state["last_saved"] is not None}


def _connect():
    import psycopg
    conn = psycopg.connect(url(), connect_timeout=15, autocommit=True)
    conn.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} (name TEXT PRIMARY KEY, data BYTEA NOT NULL,"
                 " size INTEGER NOT NULL, saved_at TIMESTAMPTZ NOT NULL DEFAULT now())")
    return conn


def _files(db_path: Path, media: Path):
    out = []
    if db_path.exists():
        st = db_path.stat(); out.append((str(db_path), st.st_size, st.st_mtime_ns))
    if media.exists():
        for p in sorted(media.rglob("*")):
            if p.is_file():
                st = p.stat(); out.append((str(p), st.st_size, st.st_mtime_ns))
    return tuple(out)


def _pack(db_path: Path, media: Path) -> bytes:
    """One .tar.gz with a consistent copy of the database (SQLite backup API) and the media folder."""
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "app.db"
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(copy))
        try:
            src.backup(dst)
        finally:
            dst.close(); src.close()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            tar.add(str(copy), arcname="app.db")
            if media.exists():
                for p in sorted(media.rglob("*")):
                    if p.is_file():
                        tar.add(str(p), arcname="media/" + str(p.relative_to(media)))
    return buf.getvalue()


def _unpack(data: bytes, db_path: Path, media: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    media.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile():
                continue
            name = m.name
            if name == "app.db":
                target = db_path
            elif name.startswith("media/") and ".." not in Path(name).parts:
                target = media / name[len("media/"):]
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as f, open(target, "wb") as out:
                out.write(f.read())


def restore(name: str, db_path: Path, media: Path) -> bool:
    """Bring back the latest saved copy, only when this disk has no database yet."""
    global _signature
    if not enabled() or db_path.exists():
        return False
    try:
        with _connect() as conn:
            row = conn.execute(f"SELECT data FROM {TABLE} WHERE name = %s", (name,)).fetchone()
            if not row:
                row = conn.execute(f"SELECT data FROM {TABLE} WHERE name = %s", (name + ":previous",)).fetchone()
        if not row:
            log.info("No saved copy yet for %s", name)
            return False
        _unpack(bytes(row[0]), db_path, media)
        _state["restored"] = True
        _signature = _files(db_path, media)
        log.info("Restored %s from the saved copy (%s bytes)", name, len(row[0]))
        return True
    except Exception as exc:  # never stop the app from starting
        _state["last_error"] = f"restore: {exc}"
        log.warning("Could not restore %s: %s", name, exc)
        return False


def save(name: str, db_path: Path, media: Path, force: bool = False) -> bool:
    """Save a fresh copy if anything changed since the last save."""
    global _signature
    if not enabled() or not db_path.exists():
        return False
    with _lock:
        sig = _files(db_path, media)
        if sig == _signature and not force:
            return False
        try:
            data = _pack(db_path, media)
            with _connect() as conn:
                with conn.transaction():
                    conn.execute(f"INSERT INTO {TABLE} (name, data, size, saved_at) SELECT %s, data, size, saved_at"
                                 f" FROM {TABLE} WHERE name = %s ON CONFLICT (name) DO UPDATE SET"
                                 " data = EXCLUDED.data, size = EXCLUDED.size, saved_at = EXCLUDED.saved_at",
                                 (name + ":previous", name))
                    conn.execute(f"INSERT INTO {TABLE} (name, data, size, saved_at) VALUES (%s, %s, %s, now())"
                                 " ON CONFLICT (name) DO UPDATE SET data = EXCLUDED.data, size = EXCLUDED.size,"
                                 " saved_at = now()", (name, data, len(data)))
            _signature = sig
            _state.update(last_saved=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), last_error=None, bytes=len(data))
            return True
        except Exception as exc:
            _state["last_error"] = f"save: {exc}"
            log.warning("Could not save %s: %s", name, exc)
            return False


def start(name: str, db_path: Path, media: Path, every: int = 15) -> None:
    """Save a copy now (the restored or new data), then whenever something changes."""
    if not enabled():
        return

    def loop():
        save(name, db_path, media, force=True)
        while True:
            time.sleep(every)
            save(name, db_path, media)

    threading.Thread(target=loop, name="backup", daemon=True).start()
