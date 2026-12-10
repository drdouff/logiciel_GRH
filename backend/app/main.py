import sqlite3
import sys
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import db, reports, updater
from .version import __version__

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
STATIC = BASE / "static"

STATUTS = ["Actif", "Suspendu", "Démissionnaire", "Licencié", "Retraité", "Archivé"]
TYPES_CONGE = ["Congé annuel", "Congé maladie", "Permission", "Autre"]

@asynccontextmanager
async def lifespan(_app):
    db.init_db()
    yield


app = FastAPI(title="GRH", version=__version__, lifespan=lifespan)


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def jours_ouvres(d1: date, d2: date) -> int:
    n, d = 0, d1
    while d <= d2:
        if d.weekday() < 5:
            n += 1
        d += timedelta(days=1)
    return n


# ───────── Modèles ─────────
class EmployeeIn(BaseModel):
    nom: str = Field(min_length=1)
    prenom: str = Field(min_length=1)
    sexe: Optional[Literal["M", "F"]] = None
    date_naissance: Optional[date] = None
    telephone: Optional[str] = None
    email: Optional[str] = None
    adresse: Optional[str] = None
    poste: Optional[str] = None
    service: Optional[str] = None
    date_embauche: Optional[date] = None
    salaire_base: float = Field(default=0, ge=0)
    statut: str = "Actif"

    @field_validator("statut")
    @classmethod
    def _statut(cls, v):
        if v not in STATUTS:
            raise ValueError("Statut invalide")
        return v

    @field_validator("*", mode="before")
    @classmethod
    def _blank(cls, v):
        return None if v == "" else v


class ContractIn(BaseModel):
    employee_id: int
    type: str = Field(min_length=1)
    date_debut: date
    date_fin: Optional[date] = None
    notes: Optional[str] = None

    @field_validator("date_fin", "notes", mode="before")
    @classmethod
    def _blank(cls, v):
        return None if v == "" else v


class LeaveIn(BaseModel):
    employee_id: int
    type: str = Field(min_length=1)
    date_debut: date
    date_fin: date
    motif: Optional[str] = None


class Decision(BaseModel):
    statut: Literal["Accepté", "Refusé", "En attente"]


def _dump(m: BaseModel) -> dict:
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in m.model_dump().items()}


def _check_employee(conn, eid: int):
    if not conn.execute("SELECT 1 FROM employees WHERE id=?", (eid,)).fetchone():
        raise HTTPException(404, "Employé introuvable.")


# ───────── Employés ─────────
@app.get("/api/employees")
def list_employees(q: str = "", statut: str = "", conn: sqlite3.Connection = Depends(db.get_db)):
    sql, args = "SELECT * FROM employees WHERE 1=1", []
    if statut:
        sql += " AND statut=?"; args.append(statut)
    else:
        sql += " AND statut!='Archivé'"
    if q.strip():
        sql += " AND (nom LIKE ? OR prenom LIKE ? OR matricule LIKE ? OR poste LIKE ? OR service LIKE ? OR email LIKE ?)"
        args += [f"%{q.strip()}%"] * 6
    return rows(conn.execute(sql + " ORDER BY nom, prenom", args))


@app.post("/api/employees", status_code=201)
def create_employee(e: EmployeeIn, conn: sqlite3.Connection = Depends(db.get_db)):
    conn.execute("UPDATE counters SET value = value + 1 WHERE key='employee'")
    n = conn.execute("SELECT value FROM counters WHERE key='employee'").fetchone()[0]
    matricule = f"EMP-{date.today().year}-{n:04d}"
    d = _dump(e)
    cols = ",".join(d)
    cur = conn.execute(f"INSERT INTO employees (matricule,{cols}) VALUES (?,{','.join('?' * len(d))})", [matricule, *d.values()])
    return {"id": cur.lastrowid, "matricule": matricule}


@app.put("/api/employees/{eid}")
def update_employee(eid: int, e: EmployeeIn, conn: sqlite3.Connection = Depends(db.get_db)):
    _check_employee(conn, eid)
    d = _dump(e)
    conn.execute(f"UPDATE employees SET {','.join(f'{k}=?' for k in d)} WHERE id=?", [*d.values(), eid])
    return {"ok": True}


@app.delete("/api/employees/{eid}")
def delete_employee(eid: int, conn: sqlite3.Connection = Depends(db.get_db)):
    row = conn.execute("SELECT statut FROM employees WHERE id=?", (eid,)).fetchone()
    if not row:
        raise HTTPException(404, "Employé introuvable.")
    if row["statut"] != "Archivé":
        raise HTTPException(400, "Archivez d'abord le dossier avant de le supprimer définitivement.")
    conn.execute("DELETE FROM employees WHERE id=?", (eid,))
    return {"ok": True}


# ───────── Contrats ─────────
@app.get("/api/contracts")
def list_contracts(conn: sqlite3.Connection = Depends(db.get_db)):
    return rows(conn.execute(
        "SELECT c.*, e.nom, e.prenom, e.matricule FROM contracts c JOIN employees e ON e.id=c.employee_id "
        "ORDER BY (c.date_fin IS NULL), c.date_fin"))


@app.post("/api/contracts", status_code=201)
def create_contract(c: ContractIn, conn: sqlite3.Connection = Depends(db.get_db)):
    _check_employee(conn, c.employee_id)
    if c.date_fin and c.date_fin < c.date_debut:
        raise HTTPException(400, "La date de fin précède la date de début.")
    d = _dump(c)
    cur = conn.execute(f"INSERT INTO contracts ({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values()))
    return {"id": cur.lastrowid}


@app.delete("/api/contracts/{cid}")
def delete_contract(cid: int, conn: sqlite3.Connection = Depends(db.get_db)):
    conn.execute("DELETE FROM contracts WHERE id=?", (cid,))
    return {"ok": True}


# ───────── Congés ─────────
@app.get("/api/leaves")
def list_leaves(conn: sqlite3.Connection = Depends(db.get_db)):
    return rows(conn.execute(
        "SELECT l.*, e.nom, e.prenom, e.matricule FROM leaves l JOIN employees e ON e.id=l.employee_id "
        "ORDER BY l.date_debut DESC"))


@app.post("/api/leaves", status_code=201)
def create_leave(l: LeaveIn, conn: sqlite3.Connection = Depends(db.get_db)):
    _check_employee(conn, l.employee_id)
    if l.date_fin < l.date_debut:
        raise HTTPException(400, "La date de retour précède la date de départ.")
    d = _dump(l)
    d["jours"] = jours_ouvres(l.date_debut, l.date_fin)
    cur = conn.execute(f"INSERT INTO leaves ({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values()))
    return {"id": cur.lastrowid, "jours": d["jours"]}


@app.put("/api/leaves/{lid}/decision")
def decide_leave(lid: int, dec: Decision, conn: sqlite3.Connection = Depends(db.get_db)):
    cur = conn.execute("UPDATE leaves SET statut=? WHERE id=?", (dec.statut, lid))
    if cur.rowcount == 0:
        raise HTTPException(404, "Demande introuvable.")
    return {"ok": True}


@app.delete("/api/leaves/{lid}")
def delete_leave(lid: int, conn: sqlite3.Connection = Depends(db.get_db)):
    conn.execute("DELETE FROM leaves WHERE id=?", (lid,))
    return {"ok": True}


# ───────── Tableau de bord ─────────
@app.get("/api/dashboard")
def dashboard(conn: sqlite3.Connection = Depends(db.get_db)):
    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=30)).isoformat()
    one = lambda sql, *a: conn.execute(sql, a).fetchone()[0]  # noqa: E731
    return {
        "total": one("SELECT COUNT(*) FROM employees WHERE statut!='Archivé'"),
        "actifs": one("SELECT COUNT(*) FROM employees WHERE statut='Actif'"),
        "en_conge": one("SELECT COUNT(DISTINCT employee_id) FROM leaves WHERE statut='Accepté' AND date_debut<=? AND date_fin>=?", today, today),
        "nouveaux": one("SELECT COUNT(*) FROM employees WHERE statut!='Archivé' AND date_embauche>=?", (date.today() - timedelta(days=30)).isoformat()),
        "contrats_expirant": one("SELECT COUNT(*) FROM contracts c JOIN employees e ON e.id=c.employee_id WHERE e.statut!='Archivé' AND c.date_fin BETWEEN ? AND ?", today, soon),
        "demandes_attente": one("SELECT COUNT(*) FROM leaves WHERE statut='En attente'"),
        "par_service": rows(conn.execute(
            "SELECT COALESCE(service,'Non affecté') AS service, COUNT(*) AS n FROM employees WHERE statut!='Archivé' GROUP BY 1 ORDER BY n DESC")),
        "alertes": rows(conn.execute(
            "SELECT c.type, c.date_fin, e.nom, e.prenom, e.matricule FROM contracts c JOIN employees e ON e.id=c.employee_id "
            "WHERE e.statut!='Archivé' AND c.date_fin IS NOT NULL AND c.date_fin<=? ORDER BY c.date_fin", (soon,))),
    }


# ───────── Rapports Excel / PDF ─────────
def _check_report(name: str, fmt: str):
    if name not in reports.REPORTS or fmt not in ("xlsx", "pdf"):
        raise HTTPException(404, "Rapport inconnu.")


@app.get("/api/reports")
def list_reports():
    return [{"id": k, "titre": v} for k, v in reports.REPORTS.items()]


@app.get("/api/reports/{name}.{fmt}")
def download_report(name: str, fmt: str, conn: sqlite3.Connection = Depends(db.get_db)):
    _check_report(name, fmt)
    filename, content, media = reports.render(name, fmt, conn)
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.post("/api/reports/{name}.{fmt}/save")
def save_report(name: str, fmt: str, conn: sqlite3.Connection = Depends(db.get_db)):
    """Enregistre le rapport dans Documents/GRH/Rapports et l'ouvre avec le logiciel par défaut."""
    _check_report(name, fmt)
    filename, content, _ = reports.render(name, fmt, conn)
    path = reports.reports_dir() / filename
    path.write_bytes(content)
    try:
        reports.open_file(path)
    except OSError:
        pass
    return {"fichier": str(path)}


# ───────── Version, mise à jour, sauvegarde ─────────
@app.get("/api/version")
def version():
    return {"version": __version__}


@app.get("/api/update/check")
def update_check():
    try:
        info = updater.check()
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return {k: v for k, v in info.items() if not k.startswith("_")}


@app.post("/api/update/install")
def update_install():
    try:
        return updater.install()
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/backup")
def make_backup():
    p = db.backup("manuelle")
    return {"fichier": str(p)}


# ───────── Interface Angular ─────────
if STATIC.exists():

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (STATIC / path).resolve()
        if path and f.is_file() and STATIC.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(STATIC / "index.html")
