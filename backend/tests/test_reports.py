import io
import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

os.environ["GRH_DATA_DIR"] = tempfile.mkdtemp()
os.environ["GRH_REPORTS_DIR"] = tempfile.mkdtemp()
os.environ["GRH_NO_OPEN"] = "1"
from app.main import app  # noqa: E402
from app.reports import REPORTS  # noqa: E402


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        e = client.post("/api/employees", json={"nom": "Éléonore", "prenom": "Çelik", "service": "Compta", "poste": "Comptable", "salaire_base": 450000}).json()
        client.post("/api/contracts", json={"employee_id": e["id"], "type": "CDD", "date_debut": "2024-01-01", "date_fin": "2024-12-31"})
        client.post("/api/leaves", json={"employee_id": e["id"], "type": "Congé annuel", "date_debut": "2026-12-14", "date_fin": "2026-12-18"})
        yield client


@pytest.mark.parametrize("name", list(REPORTS))
def test_excel_et_pdf_pour_chaque_rapport(c, name):
    x = c.get(f"/api/reports/{name}.xlsx")
    assert x.status_code == 200 and "attachment" in x.headers["content-disposition"]
    ws = load_workbook(io.BytesIO(x.content)).active
    assert ws["A1"].value == REPORTS[name] and ws["A4"].value  # titre + en-têtes
    p = c.get(f"/api/reports/{name}.pdf")
    assert p.status_code == 200 and p.content.startswith(b"%PDF")


def _col(path_ws, col):
    return [c.value for c in path_ws[col][4:]]


def test_contenu(c):
    ws = load_workbook(io.BytesIO(c.get("/api/reports/personnel.xlsx").content)).active
    i = _col(ws, "B").index("Éléonore")
    assert _col(ws, "J")[i] == 450000
    exp = load_workbook(io.BytesIO(c.get("/api/reports/contrats-expires.xlsx").content)).active
    assert "Éléonore" in _col(exp, "B")  # contrat terminé fin 2024
    en_cours = load_workbook(io.BytesIO(c.get("/api/reports/contrats-en-cours.xlsx").content)).active
    assert "Éléonore" not in _col(en_cours, "B")


def test_enregistrement_et_inconnus(c):
    r = c.post("/api/reports/conges.pdf/save")
    assert r.status_code == 200 and os.path.exists(r.json()["fichier"])
    assert c.get("/api/reports/inconnu.pdf").status_code == 404
    assert c.get("/api/reports/personnel.doc").status_code == 404
