import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from platformdirs import user_data_dir


def data_dir() -> Path:
    p = Path(os.environ.get("GRH_DATA_DIR") or user_data_dir("GRH", appauthor=False))
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return data_dir() / "grh.db"


def backup_dir() -> Path:
    p = data_dir() / "sauvegardes"
    p.mkdir(parents=True, exist_ok=True)
    return p


# Chaque élément = une version du schéma. Pour modifier la base dans une future mise à jour,
# AJOUTER un nouvel élément à la fin (ne jamais modifier les anciens) : les données existantes sont conservées.
MIGRATIONS = [
    """
    CREATE TABLE counters (key TEXT PRIMARY KEY, value INTEGER NOT NULL);
    INSERT INTO counters VALUES ('employee', 0);
    CREATE TABLE employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        matricule TEXT UNIQUE NOT NULL,
        nom TEXT NOT NULL, prenom TEXT NOT NULL, sexe TEXT,
        date_naissance TEXT, telephone TEXT, email TEXT, adresse TEXT,
        poste TEXT, service TEXT, date_embauche TEXT,
        salaire_base REAL NOT NULL DEFAULT 0,
        statut TEXT NOT NULL DEFAULT 'Actif',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE contracts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
        type TEXT NOT NULL, date_debut TEXT NOT NULL, date_fin TEXT, notes TEXT
    );
    CREATE TABLE leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
        type TEXT NOT NULL, date_debut TEXT NOT NULL, date_fin TEXT NOT NULL,
        jours INTEGER NOT NULL, statut TEXT NOT NULL DEFAULT 'En attente', motif TEXT
    );
    """,
]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def backup(label: str = "manuelle") -> Path | None:
    if not db_path().exists():
        return None
    dest = backup_dir() / f"grh-{datetime.now():%Y%m%d-%H%M%S}-{label}.db"
    src = sqlite3.connect(db_path())
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)  # copie cohérente même si la base est utilisée
    finally:
        dst.close()
        src.close()
    # conserve les 20 dernières sauvegardes
    for old in sorted(backup_dir().glob("grh-*.db"))[:-20]:
        old.unlink(missing_ok=True)
    return dest


def init_db() -> None:
    conn = connect()
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if 0 < version < len(MIGRATIONS):
            conn.close()
            backup("avant-migration")
            conn = connect()
        for i, sql in enumerate(MIGRATIONS[version:], start=version + 1):
            conn.executescript(sql)
            conn.execute(f"PRAGMA user_version = {i}")
        conn.commit()
    finally:
        conn.close()


def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
