import os
import tempfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

os.environ["GRH_DATA_DIR"] = tempfile.mkdtemp()
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


def emp(c, **kw):
    r = c.post("/api/employees", json={"nom": "Dupont", "prenom": "Marie", "service": "Compta", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_matricule_auto_et_recherche(c):
    a, b = emp(c), emp(c, nom="Martin", prenom="Paul")
    assert a["matricule"].endswith("-0001") and b["matricule"].endswith("-0002")
    assert len(c.get("/api/employees", params={"q": "Martin"}).json()) == 1


def test_validation(c):
    assert c.post("/api/employees", json={"nom": "", "prenom": "X"}).status_code == 422
    assert c.post("/api/employees", json={"nom": "A", "prenom": "B", "statut": "Bizarre"}).status_code == 422


def test_contrats_et_alertes(c):
    e = emp(c, nom="Contrat", prenom="Test")
    fin = (date.today() + timedelta(days=10)).isoformat()
    r = c.post("/api/contracts", json={"employee_id": e["id"], "type": "CDD", "date_debut": date.today().isoformat(), "date_fin": fin})
    assert r.status_code == 201
    d = c.get("/api/dashboard").json()
    assert d["contrats_expirant"] >= 1 and any(a["matricule"] == e["matricule"] for a in d["alertes"])
    assert c.post("/api/contracts", json={"employee_id": e["id"], "type": "CDD", "date_debut": "2026-05-01", "date_fin": "2026-04-01"}).status_code == 400


def test_conges_jours_ouvres_et_decision(c):
    e = emp(c, nom="Conge", prenom="Test")
    r = c.post("/api/leaves", json={"employee_id": e["id"], "type": "Congé annuel", "date_debut": "2026-12-14", "date_fin": "2026-12-18"})
    assert r.json()["jours"] == 5  # lundi → vendredi
    lid = r.json()["id"]
    assert c.put(f"/api/leaves/{lid}/decision", json={"statut": "Accepté"}).status_code == 200
    assert c.put(f"/api/leaves/{lid}/decision", json={"statut": "Nimporte"}).status_code == 422


def test_archive_puis_suppression(c):
    e = emp(c, nom="Sup", prenom="Prime")
    assert c.delete(f"/api/employees/{e['id']}").status_code == 400
    body = {"nom": "Sup", "prenom": "Prime", "statut": "Archivé"}
    assert c.put(f"/api/employees/{e['id']}", json=body).status_code == 200
    assert c.delete(f"/api/employees/{e['id']}").status_code == 200


def test_mise_a_jour_non_configuree(c):
    r = c.get("/api/update/check").json()
    assert r["configured"] is False and r["available"] is False


def test_sauvegarde(c):
    assert os.path.exists(c.post("/api/backup").json()["fichier"])
