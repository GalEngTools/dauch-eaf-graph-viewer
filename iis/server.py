"""Login-free, test-site adapter for the EAF viewer."""
import argparse
import json
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from flask import Flask, Response, g, redirect, request
from waitress import serve
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from graph_viewer import MAX_FILE, MAX_SETTINGS, Session, ViewAlreadyExists, view_with_revision
from plotly.offline import get_plotlyjs
from standard_views import STANDARD_VIEWS

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "/eaf/"
COOKIE = "eaf_workspace"
IDLE_SECONDS = 30 * 60
MAX_WORKSPACES = 4
QUERIES = {
    "plot": "data",
    "recording-checks": "recording_checks",
    "three-signal-scatter": "three_signal_scatter",
    "histogram": "histogram",
    "correlation": "correlation",
    "heat-summary": "heat_summary",
    "heat-aggregates": "heat_aggregates",
    "historical-report": "historical_report",
    "save-annotation": "save_annotation",
    "remove-annotation": "remove_annotation",
}
JSON_ROUTES = QUERIES.keys() | {"save", "delete-view", "annotations", "remove"}


@dataclass
class Workspace:
    directory: TemporaryDirectory
    session: Session
    active: int
    last_used: float


class Workspaces:
    def __init__(self, idle_seconds=IDLE_SECONDS, limit=MAX_WORKSPACES, clock=time.monotonic):
        self.idle_seconds = idle_seconds
        self.limit = limit
        self.clock = clock
        self.entries = {}
        self.lock = threading.Lock()

    def reap(self):
        with self.lock:
            self._reap(self.clock())

    def _reap(self, now):
        for token, item in list(self.entries.items()):
            if not item.active and now - item.last_used >= self.idle_seconds:
                item.directory.cleanup()
                del self.entries[token]

    def acquire(self, token, create=False):
        with self.lock:
            now = self.clock()
            self._reap(now)
            item = self.entries.get(token)
            if item is None and create and len(self.entries) < self.limit:
                token = secrets.token_urlsafe(32)
                directory = TemporaryDirectory(prefix="eaf-iis-")
                item = Workspace(directory, Session(directory.name, max_bytes=MAX_FILE), 0, now)
                self.entries[token] = item
            if item is not None:
                item.active += 1
            return token, item

    def release(self, item):
        with self.lock:
            item.active -= 1
            item.last_used = self.clock()


def create_app(origin, workspaces=None):
    authority = urlsplit(origin)
    if (authority.scheme not in {"http", "https"} or authority.hostname is None
            or authority.username is not None or authority.password is not None
            or authority.path or authority.query or authority.fragment):
        raise ValueError("Use an origin such as https://eaf-test.example with no path.")
    if authority.scheme == "http" and authority.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Use HTTPS for a non-loopback test site.")
    secure = authority.scheme == "https"
    workspaces = workspaces if workspaces is not None else Workspaces()
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE
    plotly = get_plotlyjs()
    html = (ROOT / "viewer.html").read_text(encoding="utf-8")
    html = html.replace("<body>", '<body data-hosted="true">', 1)
    cursor = (ROOT / "cursor_tools.js").read_bytes()

    def payload(data, status=200):
        return Response(json.dumps(data, allow_nan=False), status, mimetype="application/json")

    @app.after_request
    def private_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    @app.teardown_request
    def release_workspace(_error):
        workspace = g.pop("workspace", None)
        if workspace is not None:
            workspaces.release(workspace)

    @app.errorhandler(RequestEntityTooLarge)
    def oversized(_error):
        return payload({"error": "Request exceeds the upload size limit."}, 413)

    @app.get("/eaf")
    def canonical_path():
        return redirect(PREFIX)

    @app.get(PREFIX)
    def viewer():
        token, g.workspace = workspaces.acquire(request.cookies.get(COOKIE), create=True)
        if g.workspace is None:
            return Response("Test viewer is full. Try again after a workspace expires.", 503, mimetype="text/plain")
        response = Response(html, mimetype="text/html")
        response.set_cookie(COOKIE, token, path=PREFIX, secure=secure, httponly=True, samesite="Strict")
        return response

    @app.get(PREFIX + "health")
    def health():
        return payload({"ok": True})

    @app.get(PREFIX + "plotly.js")
    def plotly_asset():
        return Response(plotly, mimetype="application/javascript")

    @app.get(PREFIX + "cursor_tools.js")
    def cursor_asset():
        return Response(cursor, mimetype="application/javascript")

    def existing_workspace():
        _, g.workspace = workspaces.acquire(request.cookies.get(COOKIE))
        if g.workspace is None:
            return None
        return g.workspace.session

    def expired():
        return payload({"error": "Your test workspace expired. Reload the page and choose your recordings again."}, 410)

    @app.get(PREFIX + "state")
    def state():
        session = existing_workspace()
        if session is None:
            return expired()
        session.reload_views()
        with session.lock:
            return payload({
                "files": [session.metadata(key) for key in session.files],
                "views": [view_with_revision(view) for view in session.views.values()],
                "presets": STANDARD_VIEWS,
                "warning": session.warning,
                "recording_folder": "",
                "recording_folder_warning": "",
            })

    @app.post(PREFIX + "<route>")
    def action(route):
        if route not in JSON_ROUTES and route != "upload":
            return payload({"error": "Not available on the test site."}, 404)
        if request.headers.get("Origin") != origin:
            return payload({"error": "Use the same test site to submit this request."}, 403)
        session = existing_workspace()
        if session is None:
            return expired()
        try:
            if route == "upload":
                return payload(session.add(request.args.get("name", ""), request.get_data()))
            request.max_content_length = MAX_SETTINGS
            if not request.is_json:
                return payload({"error": "Expected a JSON request."}, 415)
            data = request.get_json()
            if not isinstance(data, dict):
                return payload({"error": "Expected a JSON object."}, 400)
            if route in QUERIES:
                return payload(getattr(session, QUERIES[route])(data))
            if route == "save":
                saved = session.save(data, replace=request.args.getlist("replace") != ["false"],
                                     expected_revision=request.args.get("expected_revision"))
                return payload(view_with_revision(saved))
            if route == "delete-view":
                return payload(session.delete_view(data["name"], expected_revision=data.get("expected_revision")))
            if route == "annotations":
                return payload(session.list_annotations(data["context"]))
            with session.lock:
                session.files.pop(data["id"], None)
            return payload({"ok": True})
        except ViewAlreadyExists as exc:
            return payload({"error": str(exc), "name": exc.view_name, "revision": exc.revision}, 409)
        except BadRequest:
            return payload({"error": "Invalid JSON request."}, 400)
        except (KeyError, TypeError, RecursionError):
            return payload({"error": "Invalid viewer request."}, 400)
        except ValueError as exc:
            return payload({"error": str(exc)}, 400)
        except OSError:
            app.logger.exception("Could not access the test workspace")
            return payload({"error": "Could not access the test workspace."}, 500)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="External HTTPS origin, or the loopback HTTP origin for local testing.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    workspaces = Workspaces()
    app = create_app(args.origin, workspaces)
    stop = threading.Event()

    def clean_idle():
        while not stop.wait(60):
            workspaces.reap()

    cleaner = threading.Thread(target=clean_idle, daemon=True)
    cleaner.start()
    try:
        serve(app, host="127.0.0.1", port=args.port, threads=4, connection_limit=32, max_request_body_size=MAX_FILE)
    finally:
        stop.set()
        cleaner.join()


if __name__ == "__main__":
    main()
