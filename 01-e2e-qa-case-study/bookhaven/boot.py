"""Boot helper shared by the pytest session fixtures and the evidence
capture script: starts the Flask app on an ephemeral port in a background
thread so tests never depend on a manually-started server."""
from __future__ import annotations

import dataclasses
import threading

from werkzeug.serving import make_server

from bookhaven.server import create_app


@dataclasses.dataclass
class RunningApp:
    url: str
    _server: object

    def stop(self):
        self._server.shutdown()


def boot_app(host: str = "127.0.0.1", port: int = 0) -> RunningApp:
    srv = make_server(host, port, create_app(), threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return RunningApp(url=f"http://{host}:{srv.port}", _server=srv)
