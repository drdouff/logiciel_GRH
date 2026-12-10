import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from . import config, db
from .version import __version__

ALLOWED_HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in v.lstrip("vV").split(".") if x.isdigit())


def _open(url: str, timeout: int = 15):
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS:
        raise RuntimeError("Adresse de mise à jour non autorisée.")
    req = urllib.request.Request(url, headers={"User-Agent": "GRH-updater", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def _pick_asset(assets: list[dict]) -> dict | None:
    suffix = ".exe" if sys.platform.startswith("win") else ".dmg"
    cands = [a for a in assets if a["name"].lower().endswith(suffix)]
    if suffix == ".dmg" and len(cands) > 1:
        arch = "arm64" if platform.machine() == "arm64" else "x86_64"
        cands = [a for a in cands if arch in a["name"]] or cands
    return cands[0] if cands else None


def check() -> dict:
    info = {"current": __version__, "configured": True, "available": False, "latest": None, "notes": ""}
    if config.UPDATE_REPO.startswith("OWNER/"):
        info["configured"] = False
        return info
    try:
        with _open(f"https://api.github.com/repos/{config.UPDATE_REPO}/releases/latest") as r:
            data = json.load(r)
    except Exception as e:  # réseau coupé, dépôt introuvable...
        raise RuntimeError(f"Impossible de vérifier les mises à jour ({e}).") from e
    latest = data["tag_name"].lstrip("vV")
    info["latest"] = latest
    info["notes"] = data.get("body") or ""
    asset = _pick_asset(data.get("assets", []))
    info["available"] = bool(asset) and _ver(latest) > _ver(__version__)
    info["_asset"] = asset
    info["_assets"] = data.get("assets", [])
    return info


def install() -> dict:
    info = check()
    if not info["available"]:
        raise RuntimeError("Aucune mise à jour disponible.")
    asset = info["_asset"]
    target = Path(tempfile.mkdtemp(prefix="grh-update-")) / asset["name"]
    sha = hashlib.sha256()
    with _open(asset["browser_download_url"], timeout=60) as r, open(target, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
            sha.update(chunk)
    sums = next((a for a in info["_assets"] if a["name"] == asset["name"] + ".sha256"), None)
    if sums:
        with _open(sums["browser_download_url"]) as r:
            expected = r.read().decode().split()[0].lower()
        if expected != sha.hexdigest():
            target.unlink(missing_ok=True)
            raise RuntimeError("Le fichier téléchargé est corrompu (somme de contrôle incorrecte).")
    db.backup("avant-mise-a-jour")
    if sys.platform.startswith("win"):
        subprocess.Popen([str(target), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"])
        message = "La mise à jour s'installe, l'application va redémarrer."
    else:
        subprocess.Popen(["open", str(target)])
        message = "Faites glisser GRH dans le dossier Applications (remplacer), puis relancez l'application."
    threading.Timer(1.5, lambda: os._exit(0)).start()
    return {"message": message, "version": info["latest"]}
