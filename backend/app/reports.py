"""Rapports exportables en Excel (.xlsx) et PDF."""
import io
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPORTS = {
    "personnel": "Liste du personnel",
    "par-service": "Personnel par service",
    "contrats-en-cours": "Contrats en cours",
    "contrats-expires": "Contrats expirés",
    "conges": "Rapport des congés et permissions",
}


def _d(v):
    return datetime.strptime(v, "%Y-%m-%d").strftime("%d/%m/%Y") if v else ""


def build(name: str, conn) -> tuple[str, list[str], list[list]]:
    """Retourne (titre, colonnes, lignes) pour un rapport."""
    today = date.today().isoformat()
    q = lambda sql, *a: conn.execute(sql, a).fetchall()  # noqa: E731
    if name == "personnel":
        r = q("SELECT * FROM employees WHERE statut!='Archivé' ORDER BY nom, prenom")
        return REPORTS[name], ["Matricule", "Nom", "Prénom", "Poste", "Service", "Embauche", "Statut", "Téléphone", "E-mail", "Salaire de base"], \
            [[x["matricule"], x["nom"], x["prenom"], x["poste"] or "", x["service"] or "", _d(x["date_embauche"]), x["statut"], x["telephone"] or "", x["email"] or "", x["salaire_base"]] for x in r]
    if name == "par-service":
        r = q("SELECT COALESCE(service,'Non affecté') AS s, * FROM employees WHERE statut!='Archivé' ORDER BY s, nom, prenom")
        return REPORTS[name], ["Service", "Matricule", "Nom", "Prénom", "Poste", "Statut"], \
            [[x["s"], x["matricule"], x["nom"], x["prenom"], x["poste"] or "", x["statut"]] for x in r]
    if name in ("contrats-en-cours", "contrats-expires"):
        cond = "(c.date_fin IS NULL OR c.date_fin>=?)" if name == "contrats-en-cours" else "(c.date_fin IS NOT NULL AND c.date_fin<?)"
        r = q(f"SELECT c.*, e.nom, e.prenom, e.matricule FROM contracts c JOIN employees e ON e.id=c.employee_id WHERE e.statut!='Archivé' AND {cond} ORDER BY c.date_fin, e.nom", today)
        return REPORTS[name], ["Matricule", "Nom", "Prénom", "Type", "Début", "Fin", "Notes"], \
            [[x["matricule"], x["nom"], x["prenom"], x["type"], _d(x["date_debut"]), _d(x["date_fin"]) or "Indéterminée", x["notes"] or ""] for x in r]
    if name == "conges":
        r = q("SELECT l.*, e.nom, e.prenom, e.matricule FROM leaves l JOIN employees e ON e.id=l.employee_id ORDER BY l.date_debut DESC")
        return REPORTS[name], ["Matricule", "Nom", "Prénom", "Type", "Départ", "Retour", "Jours ouvrés", "Statut", "Motif"], \
            [[x["matricule"], x["nom"], x["prenom"], x["type"], _d(x["date_debut"]), _d(x["date_fin"]), x["jours"], x["statut"], x["motif"] or ""] for x in r]
    raise KeyError(name)


def to_xlsx(title: str, headers: list[str], rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Édité le {datetime.now():%d/%m/%Y à %H:%M} — {len(rows)} ligne(s)"
    ws.append([])
    ws.append(headers)
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="2557D6")
        c.alignment = Alignment(vertical="center")
    for row in rows:
        ws.append(row)
    for i, h in enumerate(headers, start=1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(width, 45)
    ws.freeze_panes = "A5"
    if rows:
        ws.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{4 + len(rows)}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell(v) -> str:
    if isinstance(v, float):
        return f"{v:,.0f}".replace(",", " ") if v == int(v) else f"{v:,.2f}".replace(",", " ")
    return "" if v is None else str(v)


def to_pdf(title: str, headers: list[str], rows: list[list]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.2 * cm, bottomMargin=1.4 * cm, title=title)
    st = getSampleStyleSheet()
    small = st["BodyText"].clone("small", fontSize=7.5, leading=9)
    head = st["BodyText"].clone("head", fontSize=8, leading=10, textColor=colors.white, fontName="Helvetica-Bold")
    data = [[Paragraph(str(h), head) for h in headers]] + [[Paragraph(_cell(c), small) for c in r] for r in rows]
    if not rows:
        data.append([Paragraph("Aucune donnée.", small)] + [""] * (len(headers) - 1))
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2557D6")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5FA")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D0DE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    def footer(canvas, d):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(1.2 * cm, 0.8 * cm, f"{title} — édité le {datetime.now():%d/%m/%Y %H:%M}")
        canvas.drawRightString(landscape(A4)[0] - 1.2 * cm, 0.8 * cm, f"Page {d.page}")

    doc.build([Paragraph(title, st["Title"]), Paragraph(f"{len(rows)} ligne(s)", st["BodyText"]), Spacer(1, 8), t], onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def render(name: str, fmt: str, conn) -> tuple[str, bytes, str]:
    title, headers, rows = build(name, conn)
    stamp = f"{date.today():%Y%m%d}"
    if fmt == "xlsx":
        return f"{name}-{stamp}.xlsx", to_xlsx(title, headers, rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return f"{name}-{stamp}.pdf", to_pdf(title, headers, rows), "application/pdf"


def reports_dir() -> Path:
    p = Path(os.environ.get("GRH_REPORTS_DIR") or Path.home() / "Documents" / "GRH" / "Rapports")
    p.mkdir(parents=True, exist_ok=True)
    return p


def open_file(path: Path) -> None:
    if os.environ.get("GRH_NO_OPEN"):
        return
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
