"""Back up the database and the customers' files into one dated ZIP, and keep the last 14.

    .venv/Scripts/python -m scripts.backup D:\\SolarPilot-backups

The database is copied with SQLite's backup API, so the copy is clean even while the CRM runs.
The backups hold customers' personal data: keep the folder on an encrypted disk (BitLocker).
Daily run on Windows (8 p.m.), from the repo root:
    schtasks /Create /SC DAILY /ST 20:00 /TN "SolarPilot backup" /TR "\"<repo>\\.venv\\Scripts\\python.exe\" -m scripts.backup D:\\SolarPilot-backups"
(schtasks starts in System32: put "cd /d <repo> &&" in a .bat file if the module is not found.)
"""
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from solarpilot import config

KEEP = 14
SKIP_DIRS = {"llm_cache"}       # AI answers, rebuilt on demand


def backup(dest: Path, storage: Path = config.STORAGE_DIR, keep: int = KEEP) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"solarpilot-{datetime.now():%Y%m%d-%H%M%S}.zip"
    db = storage / "solarpilot.db"
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        if db.exists():
            copy = Path(tmp) / "solarpilot.db"
            with sqlite3.connect(db) as src, sqlite3.connect(copy) as out:
                src.backup(out)
            out.close()
            z.write(copy, "solarpilot.db")
        for f in storage.rglob("*"):
            rel = f.relative_to(storage)
            if not f.is_file() or f.name.startswith("solarpilot.db") or SKIP_DIRS & set(rel.parts):
                continue
            if any((storage / p / "solarpilot.db").exists() for p in rel.parents if p != Path(".")):
                continue        # another storage folder inside this one (storage/demo): not this database
            z.write(f, rel.as_posix())
    for old in sorted(dest.glob("solarpilot-*.zip"))[:-keep]:
        old.unlink()
    return target


def check(zip_path: Path) -> int:
    """Number of customers in the backed-up database; raises if the copy is damaged."""
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as z:
            z.extract("solarpilot.db", tmp)
        conn = sqlite3.connect(Path(tmp) / "solarpilot.db")
        try:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            return conn.execute("SELECT COUNT(*) FROM customer").fetchone()[0]
        finally:
            conn.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m scripts.backup <dossier des sauvegardes>")
    path = backup(Path(sys.argv[1]))
    print(f"Sauvegarde : {path} ({check(path)} clients, base vérifiée)")
