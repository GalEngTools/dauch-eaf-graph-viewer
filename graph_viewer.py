"""Local-only graph viewer service. The Windows launcher owns its lifetime.

The browser supplies file bytes; the service keeps readings in memory and saves
only named view settings to disk. A random URL protects each local session.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from math import fsum
import os
from pathlib import Path
import secrets
import sys
import threading
from urllib.parse import urlparse, parse_qs
import webbrowser

import numpy as np
from plotly.offline import get_plotlyjs
from calculated_signals import compile_formula, evaluate_formula, finite_or_nan
from rph_reader import read_rph
from standard_views import STANDARD_VIEWS

MAX_FILE = 128 * 1024 * 1024
MAX_SESSION = 512 * 1024 * 1024
Y_AXIS_IDS = {"left": "y", "right": "y2", "left2": "y3", "right2": "y4"}
SAMPLE_COMPARISONS = {
    "lt": np.less,
    "le": np.less_equal,
    "gt": np.greater,
    "ge": np.greater_equal,
}


@contextmanager
def views_lock(folder):
    """Coordinate saves from two viewer windows; OS releases the lock on exit."""
    with (folder / "views.lock").open("a+b") as handle:
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def is_finite_number(value):
    return type(value) in (int, float) and -sys.float_info.max <= value <= sys.float_info.max


def validate_sample_filter(rule):
    if rule is None:
        return None
    if not isinstance(rule, dict):
        raise ValueError("Invalid sample filter.")
    signal, operator, threshold = (rule.get(field) for field in ("signal", "operator", "threshold"))
    if not isinstance(signal, str) or not 1 <= len(signal) <= 255 or not signal.strip():
        raise ValueError("Choose a recorded signal for the sample filter.")
    if not isinstance(operator, str) or operator not in SAMPLE_COMPARISONS:
        raise ValueError("Choose a sample filter comparison.")
    if not is_finite_number(threshold):
        raise ValueError("Enter a finite sample filter threshold.")
    return {"signal": signal, "operator": operator, "threshold": float(threshold)}


def validate_signals(signals, *, calculated=False):
    if not isinstance(signals, list) or len(signals) > (32 if calculated else 4096):
        raise ValueError("Choose at most 32 calculated signals." if calculated else "Invalid signal selection.")
    clean, seen = [], set()
    for signal in signals:
        if not isinstance(signal, dict) or not isinstance(signal.get("name"), str):
            raise ValueError("Invalid signal name.")
        name = signal["name"].strip() if calculated else signal["name"]
        if not 1 <= len(name) <= (100 if calculated else 255):
            raise ValueError("Invalid signal name.")
        color = signal.get("color", "#c8102e")
        if not isinstance(color, str) or len(color) != 7 or color[0] != "#" or any(c not in "0123456789abcdefABCDEF" for c in color[1:]):
            raise ValueError("Invalid signal color.")
        if name in seen:
            raise ValueError("A signal was selected twice.")
        seen.add(name)
        axis = signal.get("axis", "left")
        if not isinstance(axis, str) or axis not in Y_AXIS_IDS:
            raise ValueError("Signal axis must be left, right, left2, or right2.")
        definition = {"name": name, "axis": axis, "color": color}
        if calculated:
            formula = signal.get("formula")
            compile_formula(formula)
            definition["formula"] = formula.strip()
        clean.append(definition)
    return clean


def validate_axes(axes, x_mode):
    if not isinstance(axes, dict) or axes.keys() - {"x", *Y_AXIS_IDS}:
        raise ValueError("Invalid axis settings.")
    validated = {}
    for axis in ("x", *Y_AXIS_IDS):
        settings = axes.get(axis, {})
        if not isinstance(settings, dict) or settings.keys() - {"min", "max", "tick"}:
            raise ValueError("Invalid axis settings.")
        if any(not is_finite_number(value) for value in settings.values()):
            raise ValueError("Axis bounds and tick spacing must be finite numbers.")
        settings = {key: float(settings[key]) for key in ("min", "max", "tick") if key in settings}
        low, high, tick = (settings.get(key) for key in ("min", "max", "tick"))
        if (low is None) != (high is None) or (low is not None and (
                low >= high or not is_finite_number(high - low))):
            raise ValueError("Enter both axis bounds with a finite span and a maximum greater than the minimum.")
        if tick is not None and tick <= 0:
            raise ValueError("Axis tick spacing must be positive.")
        if axis == "x" and x_mode == "clock":
            earliest, latest = -62_135_596_800_000, 253_402_300_799_999
            if low is not None and not (low.is_integer() and high.is_integer()
                                        and earliest <= low < high <= latest):
                raise ValueError("Enter UTC bounds to millisecond precision within years 0001–9999.")
            if tick is not None and not 0.001 <= tick <= (latest - earliest) / 1000:
                raise ValueError("Enter UTC tick spacing in seconds, at least 0.001.")
        if settings:
            validated[axis] = settings
    return validated


def validate_view(view):
    if not isinstance(view, dict) or not isinstance(view.get("name"), str) or not view["name"].strip():
        raise ValueError("Give the view a name.")
    if len(view["name"]) > 100:
        raise ValueError("View names may contain at most 100 characters.")
    signals = validate_signals(view.get("signals"))
    calculated = validate_signals(view.get("calculated_signals", []), calculated=True)
    # Older saved views have no width setting and inherit the finer default.
    width = view.get("width", 1)
    if isinstance(width, bool) or not isinstance(width, (int, float)) or width not in (0.5, 0.75, 1, 1.5, 2, 3):
        raise ValueError("Choose a line thickness between 0.5 and 3 pixels.")
    chart = view.get("chart", "lines")
    if chart not in ("lines", "scatter", "both"):
        raise ValueError("Choose Lines, Scatter, or Lines + points.")
    for field, default, choices in (("mode", "individual", ("individual", "overlay")),
                                     ("x", "elapsed", ("elapsed", "clock", "signal")),
                                     ("lines", "linear", ("linear", "hv"))):
        if view.get(field, default) not in choices:
            raise ValueError(f"Invalid {field} setting.")
    x_mode = view.get("x", "elapsed")
    x_signal = view.get("x_signal", "") if x_mode == "signal" else ""
    if x_mode == "signal" and (not isinstance(x_signal, str) or not 1 <= len(x_signal) <= 255 or not x_signal.strip()):
        raise ValueError("Choose a recorded signal for the X axis.")
    return {"name": view["name"].strip(), "signals": signals, "calculated_signals": calculated,
            "width": width, "chart": chart,
            "mode": "overlay" if view.get("mode") == "overlay" else "individual",
            "x": x_mode, "x_signal": x_signal,
            "axes": validate_axes(view.get("axes", {}), x_mode),
            "sample_filter": validate_sample_filter(view.get("sample_filter")),
            "lines": "hv" if view.get("lines") == "hv" else "linear"}


def summarize_samples(samples):
    """Summarize a trace's finite samples in recording order."""
    if not len(samples):
        return {"count": 0, "min": None, "max": None, "mean": None, "stddev": None, "final": None}
    low, high = float(samples.min()), float(samples.max())
    # Normalize before squaring deviations so large finite formulas stay finite.
    scale = max(abs(low), abs(high)) or 1.0
    normalized = samples / scale
    try:
        mean = fsum(samples) / len(samples)
    except OverflowError:
        normalized_mean = fsum(normalized) / len(samples)
        mean = float(np.clip(normalized_mean, -1.0, 1.0)) * scale
    stddev = min(float(normalized.std()), 1.0) * scale
    return {"count": len(samples), "min": low, "max": high, "mean": mean,
            "stddev": stddev, "final": float(samples[-1])}


class Session:
    def __init__(self, views):
        self.path = Path(views)
        self.path.mkdir(parents=True, exist_ok=True)
        self.files = {}
        self.next_style = 0
        self.views = {}
        self.lock = threading.RLock()
        self.warning = ""
        self.reload_views()

    def read_views(self):
        saved = self.path / "views.json"
        if not saved.exists():
            return {}
        values = json.loads(saved.read_text(encoding="utf-8"))
        if not isinstance(values, list):
            raise ValueError("Saved views must be a list.")
        clean = [validate_view(v) for v in values]
        return {v["name"]: v for v in clean}

    def reload_views(self):
        with self.lock, views_lock(self.path):
            try:
                self.views = self.read_views()
                self.warning = ""
            except (ValueError, TypeError, OSError):
                # Never silently overwrite damaged settings when starting up.
                self.warning = "Saved views could not be read. Original settings retained; fix or move views.json before saving."

    def add(self, name, raw):
        if not name.lower().endswith(".rph"):
            raise ValueError("Choose an RPH file.")
        key = hashlib.sha256(raw).hexdigest()[:24]
        with self.lock:
            if key in self.files:
                return self.metadata(key)
            if sum(f["bytes"] for f in self.files.values()) + len(raw) > MAX_SESSION:
                raise ValueError("Session is full (512 MB). Remove a recording before adding another.")
            rec = read_rph(raw)
            self.files[key] = {"name": name.replace("\\", "/").split("/")[-1], "recording": rec, "bytes": len(raw), "style": self.next_style}
            self.next_style += 1
            return self.metadata(key)

    def metadata(self, key):
        f = self.files[key]
        r = f["recording"]
        return {"id": key, "name": f["name"], "signals": r.names,
                "rows": len(r.seconds), "minutes": (r.seconds[-1] - r.seconds[0]) / 60,
                "start": datetime.fromtimestamp(r.seconds[0], timezone.utc).isoformat(),
                "gaps": r.gaps, "nonfinite": int(np.sum(~np.isfinite(r.values)))}

    def save(self, view):
        view = validate_view(view)
        with self.lock, views_lock(self.path):
            if self.warning:
                raise ValueError(self.warning)
            # Re-read under the shared lock so another window's saves survive.
            updated = self.read_views()
            updated[view["name"]] = view
            temp = self.path / ("views-" + secrets.token_hex(8) + ".tmp")
            try:
                temp.write_text(json.dumps(list(updated.values()), indent=2), encoding="utf-8")
                os.replace(temp, self.path / "views.json")
            finally:
                temp.unlink(missing_ok=True)
            self.views = updated
        return view

    def data(self, request):
        traces, missing, filter_matches = [], [], {}
        if not isinstance(request, dict):
            raise ValueError("Plot settings must be an object.")
        view = validate_view({**request, "name": "Current"})
        rule = view["sample_filter"]
        ids = request.get("files", [])
        if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
            raise ValueError("Invalid recording selection.")
        statistics = [] if request.get("include_statistics") is True else None
        plot_signals = [(signal, None) for signal in view["signals"]]
        plot_signals.extend((signal, compile_formula(signal["formula"])) for signal in view["calculated_signals"])
        # Retain one slot per sample so filtered rows and recording gaps break lines.
        with self.lock:
            points = sum(len(self.files[k]["recording"].seconds) for k in set(ids) if k in self.files) * len(plot_signals)
            if points > 5_000_000:
                raise ValueError("This comparison exceeds 5 million plotted samples. Select fewer signals or recordings; raw data has not been reduced.")
            for key in dict.fromkeys(ids):
                if key not in self.files:
                    raise ValueError("A recording was removed. Refresh the file list.")
                f = self.files[key]
                idx = f["style"]
                r = f["recording"]
                keep = None
                if rule is not None:
                    tag = rule["signal"]
                    if tag not in r.names:
                        missing.append(f'{f["name"]}: filter signal {tag}')
                        continue
                    values = r.values[:, r.names.index(tag)].astype(float)
                    keep = np.isfinite(values) & SAMPLE_COMPARISONS[rule["operator"]](values, rule["threshold"])
                    filter_matches[key] = int(np.count_nonzero(keep))
                    if not filter_matches[key]:
                        continue
                gaps = np.flatnonzero(np.diff(r.seconds) > 5) + 1
                if view["x"] == "signal":
                    if view["x_signal"] not in r.names:
                        missing.append(f'{f["name"]}: X signal {view["x_signal"]}')
                        continue
                    # Pair X and Y from the same row in the same recording.
                    # Never sort X, interpolate, or join samples across heats.
                    base_x = r.values[:, r.names.index(view["x_signal"])].astype(float)
                else:
                    base_x = (r.seconds-r.seconds[0])/60 if view["x"] == "elapsed" else r.seconds*1000
                if keep is not None:
                    base_x = np.where(keep, base_x, np.nan)
                if statistics is not None:
                    valid_x = np.isfinite(base_x)
                x = np.insert(base_x, gaps, np.nan)
                x = [float(v) if np.isfinite(v) else None for v in x]
                sample_info = None
                if view["x"] == "signal":
                    sample_times = r.seconds if keep is None else np.where(keep, r.seconds, np.nan)
                    stamps = np.insert(sample_times, gaps, np.nan)
                    sample_info = [[datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds"), float((t-r.seconds[0])/60)] if np.isfinite(t) else None for t in stamps]
                columns = {name: index for index, name in enumerate(r.names)}

                def resolve_signal(name):
                    samples = r.values[:, columns[name]].astype(float)
                    return finite_or_nan(samples)

                for s, formula in plot_signals:
                    name = s["name"]
                    if formula is None:
                        if name not in columns:
                            missing.append(f'{f["name"]}: {name}')
                            continue
                        values = r.values[:, columns[name]].astype(float)
                    else:
                        try:
                            values = evaluate_formula(formula, resolve_signal, len(r.seconds))
                        except KeyError as exc:
                            missing.append(f'{f["name"]}: calculated {name} needs {exc.args[0]}')
                            continue
                    y = np.insert(values, gaps, np.nan)
                    # Plotly uses trace IDs in CSS selectors when traces change.
                    # Tags contain spaces, slashes and punctuation: hash them and
                    # start with a letter so every ID is a valid CSS identifier.
                    trace_key = name if formula is None else "\0" + name
                    trace_id = "t" + hashlib.sha256((key + "\0" + trace_key).encode()).hexdigest()[:24]
                    label = name if formula is None else f"{name} (calculated)"
                    if statistics is not None:
                        samples = values[valid_x & np.isfinite(values)]
                        statistics.append({"recording": f["name"], "signal": label, **summarize_samples(samples)})
                    trace = {"type": "scatter", "uid": trace_id, "mode": {"lines": "lines", "scatter": "markers", "both": "lines+markers"}[view["chart"]], "name": f'{f["name"]} · {label}',
                        "x": x, "y": [float(v) if np.isfinite(v) and x[i] is not None else None for i, v in enumerate(y)],
                        "yaxis": Y_AXIS_IDS[s["axis"]], "connectgaps": False,
                        "line": {"color": s["color"], "width": view["width"], "shape": view["lines"], "dash": ["solid", "dash", "dot", "dashdot", "longdash", "longdashdot"][idx % 6]},
                        "marker": {"color": s["color"], "size": 3, "opacity": 0.7,
                                   "symbol": ["circle", "square", "diamond", "triangle-up", "cross", "x"][idx % 6]},
                        "hovertemplate": "%{x}<br>%{y:.5g}<extra>%{fullData.name}</extra>"}
                    if sample_info is not None:
                        trace["customdata"] = sample_info
                        trace["hovertemplate"] = "X: %{x:.7g}<br>Y: %{y:.7g}<br>Recorded time: %{customdata[0]}<br>Elapsed: %{customdata[1]:.5g} min<extra>%{fullData.name}</extra>"
                    traces.append(trace)
        result = {"traces": traces, "missing": missing, "filter_matches": filter_matches}
        if statistics is not None:
            result["statistics"] = statistics
        return result


def make_server(session, port=0):
    token = secrets.token_urlsafe(32)
    prefix = "/" + token + "/"
    assets = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, payload, status=200, kind="application/json"):
            body = json.dumps(payload, allow_nan=False).encode() if kind == "application/json" else payload
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def handle_request(self):
            url = urlparse(self.path)
            expected_host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected_host or not url.path.startswith(prefix):
                self.send({"error": "Invalid session."}, 403)
                return
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + expected_host:
                self.send({"error": "Invalid origin."}, 403)
                return
            route = url.path[len(prefix):]
            try:
                if self.command == "GET":
                    if route == "":
                        self.send((assets / "viewer.html").read_bytes(), kind="text/html")
                    elif route == "cursor_tools.js":
                        self.send((assets / "cursor_tools.js").read_bytes(), kind="application/javascript")
                    elif route == "plotly.js":
                        self.send(get_plotlyjs().encode(), kind="application/javascript")
                    elif route == "state":
                        session.reload_views()
                        with session.lock:
                            self.send({"files": [session.metadata(k) for k in session.files], "views": list(session.views.values()), "presets": STANDARD_VIEWS, "warning": session.warning})
                    else:
                        self.send({"error": "Not found"}, 404)
                    return
                size = int(self.headers.get("Content-Length", "0"))
                limit = MAX_FILE if route == "upload" else 2 * 1024 * 1024
                if not 0 < size <= limit:
                    raise ValueError("Request is empty or too large (RPH limit: 128 MB).")
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError("Incomplete upload.")
                if route == "upload":
                    self.send(session.add(parse_qs(url.query).get("name", [""])[0], raw))
                    return
                data = json.loads(raw)
                if route == "plot":
                    self.send(session.data(data))
                elif route == "save":
                    self.send(session.save(data))
                elif route == "remove":
                    with session.lock:
                        session.files.pop(data["id"], None)
                    self.send({"ok": True})
                else:
                    self.send({"error": "Not found"}, 404)
            except (ValueError, KeyError, TypeError, OSError) as exc:
                self.send({"error": str(exc)}, 400)

        do_GET = handle_request
        do_POST = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server, f"http://127.0.0.1:{server.server_port}{prefix}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--views", default=str(Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Dauch" / "EAF Graph Viewer"))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    session = Session(args.views)
    for path in args.files:
        p = Path(path)
        if p.stat().st_size > MAX_FILE:
            raise ValueError("RPH exceeds 128 MB.")
        session.add(p.name, p.read_bytes())
    server, url = make_server(session)
    print(url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    main()
