"""Login-free, test-site adapter for the EAF viewer."""
from _thread import LockType
import argparse
from ipaddress import ip_address
import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from typing import BinaryIO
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
LEASE_SECONDS = 2 * 60 * 60
MAX_WORKSPACES = 4
WORKSPACES_PER_ADDRESS = 2
PROXY_ADDRESS_HEADER = "X-EAF-Client-Address"
REQUEST_BODY_LIMIT = MAX_SETTINGS
UPLOAD_IDLE_SECONDS = 60
UPLOAD_LEASE_SECONDS = 10 * 60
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
UPLOAD_ROUTES = {"upload", "upload-start", "upload-part", "upload-finish", "upload-cancel"}


@dataclass
class RecordingUpload:
    id: str
    name: str
    size: int
    body: BinaryIO
    last_used: float
    expires_at: float


@dataclass
class Workspace:
    directory: TemporaryDirectory
    session: Session
    address: str
    active: int
    last_used: float
    expires_at: float
    upload: RecordingUpload | None = None
    upload_lock: LockType = field(default_factory=threading.Lock)

    def close_upload(self):
        upload, self.upload = self.upload, None
        if upload is not None:
            upload.body.close()

    def expire_upload(self, now):
        upload = self.upload
        if upload is not None and (now >= upload.expires_at or now - upload.last_used >= UPLOAD_IDLE_SECONDS):
            self.close_upload()


class Workspaces:
    def __init__(self, idle_seconds=IDLE_SECONDS, limit=MAX_WORKSPACES, clock=time.monotonic,
                 *, lease_seconds=LEASE_SECONDS, per_address=WORKSPACES_PER_ADDRESS):
        self.idle_seconds = idle_seconds
        self.limit = limit
        self.lease_seconds = lease_seconds
        self.per_address = per_address
        self.clock = clock
        self.entries = {}
        self.lock = threading.Lock()
        self.decode_slot = threading.Lock()

    def reap(self):
        with self.lock:
            now = self.clock()
            self._reap(now)
            for item in self.entries.values():
                # Active requests own the workspace until teardown.
                if not item.active:
                    item.expire_upload(now)

    def _reap(self, now):
        for token, item in list(self.entries.items()):
            if not item.active and (now >= item.expires_at or now - item.last_used >= self.idle_seconds):
                item.close_upload()
                item.directory.cleanup()
                del self.entries[token]

    def acquire(self, token, address, create=False):
        with self.lock:
            now = self.clock()
            self._reap(now)
            item = self.entries.get(token)
            if item is not None and (now >= item.expires_at or item.address != address):
                item = None
            if item is None and create and len(self.entries) < self.limit:
                active_for_address = sum(entry.address == address for entry in self.entries.values())
                if active_for_address < self.per_address:
                    token = secrets.token_urlsafe(32)
                    directory = TemporaryDirectory(prefix="eaf-iis-")
                    item = Workspace(directory, Session(directory.name, max_bytes=MAX_FILE, hosted=True), address,
                                     0, now, now + self.lease_seconds)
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
    app.config["MAX_CONTENT_LENGTH"] = REQUEST_BODY_LIMIT
    plotly = get_plotlyjs()
    html = (ROOT / "viewer.html").read_text(encoding="utf-8")
    html = html.replace("<body>", '<body data-hosted="true">', 1)
    html = html.replace('<meta name="upload-session" content="UPLOAD_SESSION_KEY">', "", 1)
    cursor = (ROOT / "cursor_tools.js").read_bytes()

    def payload(data, status=200):
        return Response(json.dumps(data, allow_nan=False), status, mimetype="application/json")

    @app.before_request
    def identify_client():
        if not request.path.startswith(PREFIX):
            return
        # IIS overwrites this private header with REMOTE_ADDR on the loopback hop.
        # Direct loopback mode uses the socket address and ignores forwarded headers.
        source = request.remote_addr
        if secure:
            source = request.headers.get(PROXY_ADDRESS_HEADER) if source == "127.0.0.1" else None
        if not source or "%" in source:
            return payload({"error": "The IIS test proxy must supply the client address."}, 503)
        try:
            address = ip_address(source)
        except ValueError:
            return payload({"error": "The IIS test proxy supplied an invalid client address."}, 503)
        g.client_address = str(getattr(address, "ipv4_mapped", None) or address)
        if request.method == "POST" and request.headers.get("Origin") != origin:
            return payload({"error": "Use the same test site to submit this request."}, 403)
        if request.content_length is not None and request.content_length > REQUEST_BODY_LIMIT:
            return oversized(None)

    @app.after_request
    def private_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        response.headers["X-Frame-Options"] = "DENY"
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
        return Response(html, mimetype="text/html")

    @app.post(PREFIX + "workspace")
    def open_workspace():
        token, g.workspace = workspaces.acquire(request.cookies.get(COOKIE), g.client_address, create=True)
        if g.workspace is None:
            return payload({"error": "No test workspace is available from this address. Reopen an existing browser profile or wait for a workspace to expire."}, 503)
        response = payload({"ok": True})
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
        _, g.workspace = workspaces.acquire(request.cookies.get(COOKIE), g.client_address)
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
            try:
                files = session.hosted_metadata()
            except ValueError as exc:
                return payload({"error": str(exc)}, 413)
            return payload({
                "files": files,
                "views": [view_with_revision(view) for view in session.views.values()],
                "presets": STANDARD_VIEWS,
                "warning": session.warning,
                "recording_folder": "",
                "recording_folder_warning": "",
                "upload_chunk_bytes": REQUEST_BODY_LIMIT,
            })

    def check_capacity(session, size):
        try:
            session.check_recording_capacity(size)
        except ValueError as exc:
            return payload({"error": str(exc)}, 413)
        return None

    def handle_upload(route, session):
        workspace = g.workspace
        if not workspace.upload_lock.acquire(blocking=False):
            return upload_busy()
        try:
            workspace.expire_upload(workspaces.clock())
            if route in {"upload", "upload-start"}:
                if workspace.upload is not None:
                    return upload_busy()
                return begin_upload(route, session)
            return continue_upload(route, session)
        finally:
            workspace.upload_lock.release()

    def upload_busy():
        response = payload({"error": "Another recording is loading. Wait briefly and try again."}, 429)
        response.headers["Retry-After"] = "1"
        return response

    def begin_upload(route, session):
        if route == "upload":
            name, size = request.args.get("name", ""), request.content_length
            if size is None:
                return payload({"error": "An upload must declare its size."}, 411)
        else:
            data = request.get_json()
            if not isinstance(data, dict):
                return payload({"error": "Expected a JSON object."}, 400)
            name, size = data.get("name"), data.get("size")
        if type(size) is not int or size <= 0:
            return payload({"error": "Choose a nonempty RPH file."}, 400)
        if size > (REQUEST_BODY_LIMIT if route == "upload" else MAX_FILE):
            return oversized(None)
        if not isinstance(name, str) or len(name) > 255 or not name.lower().endswith(".rph"):
            return payload({"error": "Choose an RPH file with a name of up to 255 characters."}, 400)
        if denied := check_capacity(session, size):
            return denied
        if route == "upload":
            if not workspaces.decode_slot.acquire(blocking=False):
                return upload_busy()
            try:
                body = request.get_data(cache=False)
                if len(body) != size:
                    return payload({"error": "Incomplete upload."}, 400)
                return payload(session.add(name, body))
            finally:
                workspaces.decode_slot.release()
        now = workspaces.clock()
        token = secrets.token_urlsafe(24)
        workspace = g.workspace
        workspace.upload = RecordingUpload(token, name, size, TemporaryFile(mode="w+b", prefix="eaf-rph-"),
                                           now, min(now + UPLOAD_LEASE_SECONDS, workspace.expires_at))
        return payload({"id": token})

    def continue_upload(route, session):
        workspace = g.workspace
        upload = workspace.upload
        if upload is None or request.args.get("id") != upload.id:
            return payload({"error": "This recording upload is no longer active. Choose the file again."}, 404)
        if route == "upload-cancel":
            workspace.close_upload()
            return payload({"ok": True})
        offset = upload.body.tell()
        if route == "upload-part":
            size = request.content_length
            if request.args.get("offset", type=int) != offset:
                return payload({"error": "Upload parts must arrive in order."}, 409)
            if offset >= upload.size or size != min(REQUEST_BODY_LIMIT, upload.size - offset):
                return payload({"error": "Invalid upload part size."}, 400)
            body = request.get_data(cache=False)
            if len(body) != size:
                return payload({"error": "Incomplete upload part."}, 400)
            try:
                upload.body.write(body)
            except OSError:
                workspace.close_upload()
                raise
            upload.last_used = workspaces.clock()
            return payload({"received": offset + size})
        if offset != upload.size:
            return payload({"error": "Incomplete recording upload."}, 400)
        if not workspaces.decode_slot.acquire(blocking=False):
            return upload_busy()
        try:
            if denied := check_capacity(session, upload.size):
                return denied
            upload.body.seek(0)
            body = upload.body.read(upload.size)
            if len(body) != upload.size:
                return payload({"error": "Incomplete recording upload."}, 400)
            return payload(session.add(upload.name, body))
        finally:
            try:
                workspace.close_upload()
            finally:
                workspaces.decode_slot.release()

    @app.post(PREFIX + "<route>")
    def action(route):
        if route not in JSON_ROUTES and route not in UPLOAD_ROUTES:
            return payload({"error": "Not available on the test site."}, 404)
        session = existing_workspace()
        if session is None:
            return expired()
        try:
            if route in UPLOAD_ROUTES:
                return handle_upload(route, session)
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
            return payload({"error": "Incomplete upload request." if route in UPLOAD_ROUTES else "Invalid JSON request."}, 400)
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
        while not stop.wait(15):
            workspaces.reap()

    cleaner = threading.Thread(target=clean_idle, daemon=True)
    cleaner.start()
    try:
        # Waitress rejects at its threshold, so set it one byte past our inclusive limit.
        serve(app, host="127.0.0.1", port=args.port, threads=4, connection_limit=16,
              channel_timeout=30, inbuf_overflow=512 * 1024, max_request_body_size=REQUEST_BODY_LIMIT + 1)
    finally:
        stop.set()
        cleaner.join()


if __name__ == "__main__":
    main()
