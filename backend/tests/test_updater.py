import hashlib
import io
import json
import os
import tempfile

import pytest

os.environ.setdefault("GRH_DATA_DIR", tempfile.mkdtemp())
from app import config, db, updater  # noqa: E402

PAYLOAD = b"installateur-factice"


class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


def fake_open_factory(tag, sha=None):
    suffix = ".exe" if updater.sys.platform.startswith("win") else ".dmg"
    name = f"GRH-{tag}{suffix}"
    release = {"tag_name": tag, "body": "Notes", "assets": [
        {"name": name, "browser_download_url": f"https://github.com/o/r/releases/download/{tag}/{name}"},
        {"name": name + ".sha256", "browser_download_url": f"https://github.com/o/r/releases/download/{tag}/{name}.sha256"},
    ]}
    good = hashlib.sha256(PAYLOAD).hexdigest()

    def fake(url, timeout=15):
        if url.endswith("/releases/latest"): return Resp(json.dumps(release).encode())
        if url.endswith(".sha256"): return Resp(f"{sha or good}  {name}".encode())
        return Resp(PAYLOAD)
    return fake


@pytest.fixture(autouse=True)
def repo(monkeypatch):
    monkeypatch.setattr(config, "UPDATE_REPO", "o/r")
    db.init_db()


def test_nouvelle_version_detectee(monkeypatch):
    monkeypatch.setattr(updater, "_open", fake_open_factory("v9.0.0"))
    info = updater.check()
    assert info["available"] and info["latest"] == "9.0.0"


def test_meme_version_pas_de_mise_a_jour(monkeypatch):
    monkeypatch.setattr(updater, "_open", fake_open_factory("v" + updater.__version__))
    assert not updater.check()["available"]


def test_installation_ok(monkeypatch):
    launched = []
    monkeypatch.setattr(updater, "_open", fake_open_factory("v9.0.0"))
    monkeypatch.setattr(updater.subprocess, "Popen", lambda cmd: launched.append(cmd))
    monkeypatch.setattr(updater.threading, "Timer", lambda *a, **k: type("T", (), {"start": lambda s: None})())
    r = updater.install()
    assert r["version"] == "9.0.0" and launched
    assert list(db.backup_dir().glob("*avant-mise-a-jour.db"))  # sauvegarde faite avant installation


def test_somme_de_controle_incorrecte(monkeypatch):
    monkeypatch.setattr(updater, "_open", fake_open_factory("v9.0.0", sha="0" * 64))
    monkeypatch.setattr(updater.subprocess, "Popen", lambda cmd: pytest.fail("ne doit pas lancer l'installateur"))
    with pytest.raises(RuntimeError, match="corrompu"):
        updater.install()


def test_hote_non_autorise():
    with pytest.raises(RuntimeError, match="non autorisée"):
        updater._open("https://exemple.com/x.exe")
    with pytest.raises(RuntimeError, match="non autorisée"):
        updater._open("http://github.com/x")
