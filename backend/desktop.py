"""Point d'entrée de l'application installée : serveur local + fenêtre native."""
import socket
import threading
import time

import uvicorn

from app.main import app
from app.version import __version__


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    import webview  # importé ici : inutile pour les tests du serveur

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    webview.create_window(f"GRH – Gestion du personnel (v{__version__})", f"http://127.0.0.1:{port}/", width=1280, height=820, min_size=(1000, 640))
    webview.start()
    server.should_exit = True


if __name__ == "__main__":
    main()
