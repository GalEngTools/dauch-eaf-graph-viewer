"""Local-only graph viewer service. The Windows launcher owns its lifetime.

The service reads recordings from uploads or a configured folder. It keeps
readings in memory and stores user settings locally. A random URL protects each session.
"""
import argparse
from base64 import b64encode
from contextlib import contextmanager
import csv
from datetime import date, datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
from itertools import islice
import json
from math import fsum
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import threading
from time import monotonic
from urllib.parse import urlparse, parse_qs
import webbrowser

import numpy as np
from plotly.offline import get_plotlyjs
from calculated_signals import compile_formula, evaluate_formula, finite_or_nan, formula_work_units
from rph_reader import read_rph
from standard_views import STANDARD_VIEWS

MAX_FILE = 128 * 1024 * 1024
MAX_SESSION = 512 * 1024 * 1024
MAX_FOLDER_ENTRIES = 10_000
MAX_FOLDER_MATCHES = 256
MAX_FOLDER_READ_BYTES = MAX_SESSION
MAX_FOLDER_ERROR_DETAILS = 25
MAX_LOCAL_HANDLERS = 12
LOCAL_SOCKET_TIMEOUT = 20
LOCAL_HEADER_TIMEOUT = 20
Y_AXIS_IDS = {"left": "y", "right": "y2", "left2": "y3", "right2": "y4"}
MAX_SETTINGS = 2 * 1024 * 1024
MAX_ANNOTATIONS = 300
MAX_SAMPLE_POINTS = 5_000_000
MAX_HOSTED_PLOT_VALUES = 1_000_000
MAX_HOSTED_ANALYSIS_WORK = 12_000_000
MAX_HOSTED_RECORDINGS = 256
MAX_HOSTED_METADATA_SIGNALS = 32_768
MAX_HOSTED_METADATA_BYTES = 4 * 1024 * 1024
MAX_HOSTED_PLOT_DIAGNOSTICS = 100
MAX_HOSTED_SAVED_VIEWS = 64
MAX_HOSTED_VIEW_BYTES = 512 * 1024
MAX_CURVE_POINTS = 96
SAMPLE_PREVIEW_LIMIT = 100
RECORDING_FOLDER_CHANGED = "The saved folder changed in another window. Refresh the page and try again."
SAMPLE_FIELDS = ("recording", "recording_id", "sample", "utc", "elapsed_minutes",
                 "x_signal", "x_value", "signal", "kind", "value")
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


def replace_settings(path, values, limit=None):
    serialized = json.dumps(values, indent=2, allow_nan=False)
    if limit is not None and len(serialized) > limit:
        raise ValueError(f"Saved {path.stem} exceed the storage limit. Remove an item before adding another.")
    temp = path.with_name(f"{path.stem}-{secrets.token_hex(8)}.tmp")
    try:
        temp.write_text(serialized, encoding="utf-8", newline="\n")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def validate_recording_folder(value):
    if not isinstance(value, str) or len(value) > 1024 or any(ord(char) < 32 for char in value):
        raise ValueError("Enter an absolute folder path or a UNC share path.")
    value = value.strip()
    if not value:
        return ""
    folder = Path(value)
    if not folder.is_absolute():
        raise ValueError("Enter an absolute folder path or a UNC share path.")
    if os.name == "nt" and (folder.drive.startswith(("\\\\?\\", "\\\\.\\"))
                            or re.search(r'[<>:"|?*]', str(folder)[len(folder.drive):])):
        raise ValueError("Enter an ordinary Windows folder path or UNC share path.")
    return str(folder)


def parse_date_bound(value):
    if value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Enter valid dates in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Enter valid dates in YYYY-MM-DD format.") from exc


def validate_annotation(entry):
    if not isinstance(entry, dict):
        raise ValueError("Invalid annotation.")
    label = entry.get("label")
    if not isinstance(label, str) or not 1 <= len(label.strip()) <= 120 or label.splitlines() != [label]:
        raise ValueError("Enter an annotation name on one line, up to 120 characters.")
    try:
        label.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("The annotation name must be valid Unicode.") from exc
    points = entry.get("points")
    if not isinstance(points, list) or not 1 <= len(points) <= 2:
        raise ValueError("Choose one pin for an annotation or two pins for a measurement.")
    clean = []
    for point in points:
        if not isinstance(point, dict):
            raise ValueError("Invalid annotation point.")
        x, anchor, kind, x_label = (point.get(key) for key in ("x", "anchor", "type", "xLabel"))
        if (not is_finite_number(x) or not isinstance(anchor, str) or anchor not in Y_AXIS_IDS or
                kind not in ("linear", "date", "signal", "aligned") or
                not isinstance(x_label, str) or len(x_label) > 255 or
                (kind == "date" and abs(x) > 8_640_000_000_000_000)):
            raise ValueError("Invalid annotation coordinates.")
        y = {axis: point.get(axis) for axis in Y_AXIS_IDS if point.get(axis) is not None}
        if anchor not in y or not all(is_finite_number(value) for value in y.values()):
            raise ValueError("Invalid annotation coordinates.")
        clean.append({"x": x, **y, "anchor": anchor, "type": kind, "xLabel": x_label})
    if len(clean) == 2:
        first, last = clean
        common = ["x", *(axis for axis in Y_AXIS_IDS if axis in first and axis in last)]
        if (first["type"] != last["type"] or first["xLabel"] != last["xLabel"] or
                not all(is_finite_number(last[axis] - first[axis]) for axis in common)):
            raise ValueError("Choose comparable pin coordinates for the measurement.")
    return {"label": label.strip(), "points": clean}


def validate_filter_condition(rule):
    if not isinstance(rule, dict):
        raise ValueError("Invalid sample filter.")
    signal, operator, threshold = (rule.get(field) for field in ("signal", "operator", "threshold"))
    elapsed = rule.get("source") == "elapsed"
    if not elapsed and (not isinstance(signal, str) or not 1 <= len(signal) <= 255 or not signal.strip()):
        raise ValueError("Choose a recorded signal for the sample filter.")
    if not isinstance(operator, str) or operator not in (*SAMPLE_COMPARISONS, "between"):
        raise ValueError("Choose a sample filter comparison.")
    if not is_finite_number(threshold):
        raise ValueError("Enter a finite sample filter threshold.")
    condition = {"source": "elapsed"} if elapsed else {"signal": signal}
    condition.update(operator=operator, threshold=float(threshold))
    if operator == "between":
        upper = rule.get("upper")
        if not is_finite_number(upper) or upper < threshold:
            raise ValueError("Enter a maximum at least as large as the minimum.")
        condition["upper"] = float(upper)
    return condition


def validate_sample_filter(rule):
    if rule is None:
        return None
    if isinstance(rule, dict) and "conditions" in rule:
        conditions = rule["conditions"]
        if not isinstance(conditions, list) or not 1 <= len(conditions) <= 32:
            raise ValueError("Provide between 1 and 32 sample filter conditions.")
        clean = []
        for condition in conditions:
            validated = validate_filter_condition(condition)
            enabled = condition.get("enabled")
            if not isinstance(enabled, bool):
                raise ValueError("Each filter condition needs an enabled checkbox state.")
            clean.append({**validated, "enabled": enabled})
        return {"conditions": clean}
    condition = validate_filter_condition(rule)
    if rule.get("and") is not None:
        condition["and"] = validate_filter_condition(rule["and"])
    return condition


def active_filter_conditions(rule):
    if rule is None:
        return []
    if "conditions" in rule:
        return [condition for condition in rule["conditions"] if condition["enabled"]]
    return [rule, rule["and"]] if "and" in rule else [rule]


def validate_alignment(rule):
    if rule is None:
        return None
    if not isinstance(rule, dict):
        raise ValueError("Invalid heat alignment.")
    signal, direction, threshold = (rule.get(field) for field in ("signal", "direction", "threshold"))
    if not isinstance(signal, str) or not 1 <= len(signal) <= 255 or not signal.strip():
        raise ValueError("Choose a recorded signal for heat alignment.")
    if direction not in ("rising", "falling") or not is_finite_number(threshold):
        raise ValueError("Choose a crossing direction and enter a finite alignment threshold.")
    return {"signal": signal, "direction": direction, "threshold": float(threshold)}


def alignment_origin(recording, column, rule):
    values = recording.values[:, column].astype(float)
    previous, current = values[:-1], values[1:]
    threshold = rule["threshold"]
    if rule["direction"] == "rising":
        crossed = (previous < threshold) & (current >= threshold)
    else:
        crossed = (previous > threshold) & (current <= threshold)
    crossed &= np.isfinite(previous) & np.isfinite(current) & ~recording.gap_after
    if crossed.any():
        return recording.milliseconds[int(crossed.argmax()) + 1]
    return None


def filter_mask(rule, recording, columns):
    if rule.get("source") == "elapsed":
        values = recording.elapsed_minutes()
    else:
        values = recording.values[:, columns[rule["signal"]]].astype(float)
    threshold = rule["threshold"]
    operator = rule["operator"]
    if operator == "between":
        return np.isfinite(values) & (values >= threshold) & (values <= rule["upper"])
    return np.isfinite(values) & SAMPLE_COMPARISONS[operator](values, threshold)


def validate_signal_display(signal):
    display = {}
    for field, title, limit in (("label", "Display label", 100), ("unit", "Unit", 40)):
        value = signal.get(field, "")
        if not isinstance(value, str) or len(value) > limit or any(
                ord(char) < 32 or char in "\x7f\x85\u2028\u2029" for char in value):
            raise ValueError(f"{title} must be single-line text of at most {limit} characters.")
        if value.strip():
            display[field] = value.strip()
    return display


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
            try:
                name.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise ValueError("Calculated signal name must be valid Unicode.") from exc
            formula = signal.get("formula")
            compile_formula(formula)
            definition["formula"] = formula.strip()
        definition.update(validate_signal_display(signal))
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
    group = view.get("group", "")
    if (not isinstance(group, str) or len(group) > 60 or
            any(ord(char) < 32 or char in "\x7f\x85\u2028\u2029" for char in group)):
        raise ValueError("Use a single-line saved-view group name of at most 60 characters.")
    try:
        group.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("The saved-view group must be valid Unicode.") from exc
    signals = validate_signals(view.get("signals"))
    calculated = validate_signals(view.get("calculated_signals", []), calculated=True)
    # Older saved views have no width setting and inherit the finer default.
    width = view.get("width", 1)
    if isinstance(width, bool) or not isinstance(width, (int, float)) or width not in (0.5, 0.75, 1, 1.5, 2, 3):
        raise ValueError("Choose a line thickness between 0.5 and 3 pixels.")
    chart = view.get("chart", "lines")
    if chart not in ("lines", "scatter", "both"):
        raise ValueError("Choose Lines, Scatter, or Lines + points.")
    show_grid = view.get("show_grid", True)
    if not isinstance(show_grid, bool):
        raise ValueError("Choose whether to show chart grid lines.")
    legend = view.get("legend", "auto")
    if legend not in ("auto", "show", "hide"):
        raise ValueError("Choose Automatic, Show, or Hide for the chart legend.")
    fit_degree = view.get("fit_degree", 0)
    if type(fit_degree) is not int or fit_degree not in (0, 1, 2, 3):
        raise ValueError("Choose Off, Linear, Quadratic, or Cubic for curve fitting.")
    for field, default, choices in (("mode", "individual", ("individual", "overlay")),
                                     ("x", "elapsed", ("elapsed", "clock", "signal")),
                                     ("chart_layout", "single", ("single", "stacked")),
                                     ("lines", "linear", ("linear", "hv"))):
        if view.get(field, default) not in choices:
            raise ValueError(f"Invalid {field} setting.")
    x_mode = view.get("x", "elapsed")
    x_signal = view.get("x_signal", "") if x_mode == "signal" else ""
    if x_mode == "signal" and (not isinstance(x_signal, str) or not 1 <= len(x_signal) <= 255 or not x_signal.strip()):
        raise ValueError("Choose a recorded signal for the X axis.")
    return {"name": view["name"].strip(), "group": group.strip(), "signals": signals, "calculated_signals": calculated,
            "width": width, "chart": chart, "chart_layout": view.get("chart_layout", "single"),
            "show_grid": show_grid, "legend": legend, "fit_degree": fit_degree,
            "mode": "overlay" if view.get("mode") == "overlay" else "individual",
            "x": x_mode, "x_signal": x_signal,
            "axes": validate_axes(view.get("axes", {}), x_mode),
            "sample_filter": validate_sample_filter(view.get("sample_filter")),
            "alignment": validate_alignment(view.get("alignment")),
            "lines": "hv" if view.get("lines") == "hv" else "linear"}


def view_revision(view):
    canonical = json.dumps(view, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def view_with_revision(view):
    return {**view, "revision": view_revision(view)}


def signal_display_text(signal, *, calculated):
    label = signal.get("label", signal["name"])
    if calculated:
        label += " (calculated)"
    if unit := signal.get("unit"):
        label += f" [{unit}]"
    return label


def sample_mean(samples):
    try:
        return fsum(samples) / len(samples)
    except OverflowError:
        # Every finite binary64 value is an integer multiple of 2**-1074.
        # Sum in those units so large cancellations cannot erase a small residual.
        unit_exponent = 1074
        total = 0
        for sample in samples:
            numerator, denominator = float(sample).as_integer_ratio()
            total += numerator << (unit_exponent - (denominator.bit_length() - 1))
        return total / (len(samples) << unit_exponent)


def summarize_samples(samples):
    """Summarize a trace's finite samples in recording order."""
    if not len(samples):
        return {"count": 0, "min": None, "max": None, "mean": None, "stddev": None, "final": None}
    low, high = float(samples.min()), float(samples.max())
    span = high - low
    # Uniform finite values need no sum, even when their sum would overflow.
    mean = (low or 0.0) if span == 0 else sample_mean(samples)
    if span == 0:
        stddev = 0.0
    elif np.isfinite(span):
        # Shift before scaling so small changes on a large baseline retain precision.
        stddev = float(((samples - low) / span).std()) * span
    else:
        # Scale first when the full range is too large to subtract directly.
        scale = max(abs(low), abs(high))
        stddev = min(float((samples / scale).std()), 1.0) * scale
    return {"count": len(samples), "min": low, "max": high, "mean": mean,
            "stddev": stddev, "final": float(samples[-1])}


def pearson_pair(left, right):
    if left is None or right is None:
        return {"count": 0, "r": None}
    eligible = np.isfinite(left) & np.isfinite(right)
    count = int(np.count_nonzero(eligible))
    if count < 3:
        return {"count": count, "r": None}

    def centered(values):
        samples = values[eligible]
        low, high = float(samples.min()), float(samples.max())
        if low == high:
            return None
        span = high - low
        # Shift before scaling to retain close values, unless the span overflows.
        if np.isfinite(span):
            normalized = (samples - low) / span
        else:
            normalized = samples / max(abs(low), abs(high))
        return normalized - normalized.mean()

    a, b = centered(left), centered(right)
    if a is None or b is None:
        return {"count": count, "r": None}
    if left is right:
        return {"count": count, "r": 1.0}
    r = np.sum(a * b) / np.sqrt(np.sum(a * a) * np.sum(b * b))
    return {"count": count, "r": float(np.clip(r, -1.0, 1.0))}


def recording_inputs(files, view, missing, filter_matches):
    conditions = active_filter_conditions(view["sample_filter"])
    for key, file in files:
        recording = file["recording"]
        columns = {name: index for index, name in enumerate(recording.names)}
        keep = None
        if conditions:
            try:
                keep = filter_mask(conditions[0], recording, columns)
                for condition in conditions[1:]:
                    keep &= filter_mask(condition, recording, columns)
            except KeyError as error:
                missing.append(f'{file["name"]}: filter signal {error.args[0]}')
                continue
            filter_matches[key] = int(np.count_nonzero(keep))
            if not filter_matches[key]:
                continue
        if view["x"] == "signal":
            tag = view["x_signal"]
            if tag not in columns:
                missing.append(f'{file["name"]}: X signal {tag}')
                continue
            # Keep the original row order, including repeated and decreasing X.
            base_x = recording.values[:, columns[tag]].astype(float)
        elif view["x"] == "elapsed":
            origin_ms = None
            if alignment := view["alignment"]:
                tag = alignment["signal"]
                if tag not in columns:
                    missing.append(f'{file["name"]}: alignment signal {tag} is unavailable')
                    continue
                origin_ms = alignment_origin(recording, columns[tag], alignment)
                if origin_ms is None:
                    missing.append(f'{file["name"]}: no {alignment["direction"]} alignment crossing for {tag}')
                    continue
            base_x = recording.elapsed_minutes(origin_ms)
        else:
            base_x = recording.milliseconds.astype(float)
        if keep is not None:
            base_x = np.where(keep, base_x, np.nan)
        yield key, file, columns, base_x, keep


def selected_values(file, columns, signals, missing):
    recording = file["recording"]

    def resolve_signal(name):
        return finite_or_nan(recording.values[:, columns[name]].astype(float))

    for signal, formula in signals:
        name = signal["name"]
        try:
            if formula is None:
                values = recording.values[:, columns[name]].astype(float)
            else:
                values = evaluate_formula(formula, resolve_signal, len(recording.milliseconds))
        except KeyError as exc:
            detail = name if formula is None else f"calculated {name} needs {exc.args[0]}"
            missing.append(f'{file["name"]}: {detail}')
            continue
        yield signal, values


def timestamp_utc(milliseconds):
    seconds, remainder = divmod(int(milliseconds), 1000)
    return datetime.fromtimestamp(seconds, timezone.utc).replace(microsecond=remainder * 1000)


def format_utc(milliseconds):
    return timestamp_utc(milliseconds).isoformat(timespec="milliseconds")


def valid_heat_numbers(values):
    return (np.isfinite(values) & (values > 0) & (values < 2_147_483_648)
            & (values == np.trunc(values)))


def enforce_sample_budget(files, signal_count):
    points = sum(len(file["recording"].milliseconds) for _, file in files) * signal_count
    if points > MAX_SAMPLE_POINTS:
        raise ValueError("This comparison exceeds 5 million plotted samples. Select fewer signals or recordings; raw data has not been reduced.")


def plot_values(values, valid):
    """Convert a numeric trace to JSON values, preserving blank positions."""
    result = values.tolist()
    for index in np.flatnonzero(~valid).tolist():
        result[index] = None
    return result


def polynomial_fit(x, y, degree):
    """Least-squares curve limited to the observed X domain."""
    if len(x) <= degree:
        raise ValueError("too few eligible samples")
    low, high = x.min(), x.max()
    if low == high:
        raise ValueError("not enough distinct X values")
    y_low, y_high = float(y.min()), float(y.max())
    span = y_high - y_low
    scale = max(abs(y_low), abs(y_high)) or 1.0
    offset = 0.0
    if span <= scale / 2:
        # Fit the variation around a large baseline before restoring the original units.
        offset = y_low
        scale = span or 1.0
    scaled = (y - offset) / scale
    model, (_, rank, _, _) = np.polynomial.Polynomial.fit(x, scaled, degree, domain=[low, high], full=True)
    if rank <= degree:
        raise ValueError("not enough numerically distinct X values")
    steps = 2 if degree == 1 else min(MAX_CURVE_POINTS, max(16, len(x)))
    curve_x = np.linspace(low, high, steps)
    with np.errstate(over="ignore", invalid="ignore"):
        curve_y = model(curve_x) * scale + offset
    if not np.isfinite(curve_y).all():
        raise ValueError("the curve exceeds the numeric range")
    total = np.sum((scaled - scaled.mean()) ** 2)
    residual = np.sum((scaled - model(x)) ** 2)
    r_squared = float(1 - residual / total) if total else None
    return {"x": curve_x.tolist(), "y": curve_y.tolist(), "count": len(x), "r_squared": r_squared}


def sample_rows(key, file, x_signal, include_x, base_x, series, eligible):
    recording = file["recording"]
    elapsed = recording.elapsed_minutes()
    previous = -1
    # Walk the mask in batches to avoid materializing millions of position pairs.
    batch = max(1, 65_536 // len(series))
    for start in range(0, len(eligible), batch):
        for offset, column in zip(*np.nonzero(eligible[start:start + batch])):
            sample = start + int(offset)
            if sample != previous:
                stamp = format_utc(recording.milliseconds[sample])
                previous = sample
            signal, values = series[column]
            yield (file["name"], key, sample + 1, stamp, float(elapsed[sample]),
                   x_signal, float(base_x[sample]) if include_x else None,
                   signal["name"], "calculated" if "formula" in signal else "recorded", float(values[sample]))


def spreadsheet_text(value):
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(tuple("=+-@＝＋－＠")):
        return "'" + value
    return value


def csv_chunks(rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(SAMPLE_FIELDS)
    yield buffer.getvalue().encode("utf-8-sig")
    buffer.seek(0)
    buffer.truncate()
    for row in rows:
        writer.writerow(spreadsheet_text(value) if i in (0, 5, 7) else value for i, value in enumerate(row))
        if buffer.tell() >= 64 * 1024:
            yield buffer.getvalue().encode("utf-8")
            buffer.seek(0)
            buffer.truncate()
    if buffer.tell():
        yield buffer.getvalue().encode("utf-8")


class ViewAlreadyExists(ValueError):
    def __init__(self, view):
        self.view_name = view["name"]
        self.revision = view_revision(view)
        super().__init__(f"A saved view named {self.view_name!r} already exists.")


def recording_metadata(key, file):
    recording = file["recording"]
    return {"id": key, "name": file["name"], "signals": recording.names,
            "rows": len(recording.milliseconds),
            "minutes": (recording.milliseconds[-1] - recording.milliseconds[0]) / 60_000,
            "start": timestamp_utc(recording.milliseconds[0]).isoformat(),
            "gaps": recording.gaps, "nonfinite": int(np.sum(~np.isfinite(recording.values))),
            "rph_layout": recording.layout}


class PlotDiagnostics:
    def __init__(self, limit):
        self.limit = limit
        self.details = []
        self.omitted = 0

    def append(self, detail):
        if self.limit is None or len(self.details) < self.limit:
            self.details.append(detail)
        else:
            self.omitted += 1

    def messages(self):
        if not self.omitted:
            return self.details
        noun = "detail" if self.omitted == 1 else "details"
        return [*self.details, f"{self.omitted:,} additional {noun} omitted."]


class Session:
    def __init__(self, views, *, max_bytes=MAX_SESSION, hosted=False):
        self.max_bytes = max_bytes
        self.hosted = hosted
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
        if self.hosted and saved.stat().st_size > MAX_HOSTED_VIEW_BYTES:
            raise ValueError("Saved views exceed the hosted storage limit.")
        values = json.loads(saved.read_text(encoding="utf-8"))
        if not isinstance(values, list):
            raise ValueError("Saved views must be a list.")
        if self.hosted and len(values) > MAX_HOSTED_SAVED_VIEWS:
            raise ValueError("Saved views exceed the hosted view count limit.")
        views = {}
        for value in values:
            view = validate_view(value)
            name = view["name"]
            if name in views:
                raise ValueError("Saved view names must be unique.")
            views[name] = view
        return views

    def reload_views(self):
        with self.lock, views_lock(self.path):
            try:
                self.views = self.read_views()
                self.warning = ""
            except (ValueError, TypeError, OSError):
                # Never silently overwrite damaged settings when starting up.
                self.warning = "Saved views could not be read. Original settings retained; fix or move views.json before saving."

    def check_recording_capacity(self, size):
        with self.lock:
            if self.hosted and len(self.files) >= MAX_HOSTED_RECORDINGS:
                raise ValueError(f"Workspace reached the {MAX_HOSTED_RECORDINGS}-recording limit. Remove a recording before adding another.")
            if sum(f["bytes"] for f in self.files.values()) + size > self.max_bytes:
                raise ValueError(f"Session is full ({self.max_bytes // (1024 * 1024)} MB). Remove a recording before adding another.")

    def add(self, name, raw):
        if not name.lower().endswith(".rph"):
            raise ValueError("Choose an RPH file.")
        key = hashlib.sha256(raw).hexdigest()[:24]
        with self.lock:
            if key in self.files:
                return self.metadata(key)
            self.check_recording_capacity(len(raw))
            rec = read_rph(raw)
            file = {"name": name.replace("\\", "/").split("/")[-1], "recording": rec,
                    "bytes": len(raw), "style": self.next_style}
            metadata = recording_metadata(key, file)
            if self.hosted:
                # IIS uses the default ASCII JSON encoding. Each item contributes
                # its own bytes plus two for separators or the outer list brackets.
                metadata_bytes = len(json.dumps(metadata, allow_nan=False)) + 2
                self.check_hosted_metadata(len(rec.names), metadata_bytes)
                file["metadata"] = metadata
                file["metadata_bytes"] = metadata_bytes
            self.files[key] = file
            self.next_style += 1
            return metadata

    def check_hosted_metadata(self, signals=0, size=0):
        # Call with the session lock held. Removing an entry frees both budgets.
        signals += sum(len(file["recording"].names) for file in self.files.values())
        size += sum(file["metadata_bytes"] for file in self.files.values())
        if signals > MAX_HOSTED_METADATA_SIGNALS or max(2, size) > MAX_HOSTED_METADATA_BYTES:
            raise ValueError("Workspace reached the hosted recording metadata limit. Remove a recording or choose a smaller signal list.")

    def hosted_metadata(self):
        with self.lock:
            self.check_hosted_metadata()
            return [file["metadata"] for file in self.files.values()]

    def recording_folder(self):
        saved = self.path / "recording-folder.json"
        try:
            with saved.open(encoding="utf-8") as handle:
                return validate_recording_folder(json.loads(handle.read(8193)))
        except FileNotFoundError:
            return ""
        except (ValueError, OSError, RecursionError) as exc:
            raise ValueError("Recording folder settings could not be read. Original settings retained; fix or move recording-folder.json.") from exc

    def save_recording_folder(self, path, *, expected_path=None):
        path = validate_recording_folder(path)
        with views_lock(self.path):
            current = self.recording_folder()
            if expected_path is not None and current != expected_path:
                raise ValueError(RECORDING_FOLDER_CHANGED)
            replace_settings(self.path / "recording-folder.json", path)
        return path

    def load_recording_folder(self, start, end, expected_path):
        start, end = parse_date_bound(start), parse_date_bound(end)
        if start and end and start > end:
            raise ValueError("Enter valid dates with Modified from on or before Modified through.")
        path = self.recording_folder()
        if not path:
            raise ValueError("Save a recording folder first.")
        if path != expected_path:
            raise ValueError(RECORDING_FOLDER_CHANGED)
        try:
            with os.scandir(path) as entries:
                candidates = list(islice(entries, MAX_FOLDER_ENTRIES + 1))
        except (OSError, UnicodeError) as exc:
            raise ValueError("The saved recording folder could not be opened. Check the path and your Windows access.") from exc
        if len(candidates) > MAX_FOLDER_ENTRIES:
            raise ValueError(f"The folder contains more than {MAX_FOLDER_ENTRIES:,} entries. Choose a smaller recording folder.")
        candidates.sort(key=lambda item: (item.name.casefold(), item.name))
        report = {"matched": 0, "added": 0, "errors": []}
        error_count = 0
        remaining = MAX_FOLDER_READ_BYTES
        for item in candidates:
            if not item.name.lower().endswith(".rph"):
                continue
            try:
                recording = Path(item.path)
                info = recording.lstat()
                if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    continue
                modified = datetime.fromtimestamp(info.st_mtime).date()
                if (start and modified < start) or (end and modified > end):
                    continue
                if report["matched"] == MAX_FOLDER_MATCHES:
                    report["limited"] = True
                    break
                report["matched"] += 1
                if info.st_size > MAX_FILE:
                    raise ValueError("File exceeds 128 MB.")
                if info.st_size > remaining:
                    report["limited"] = True
                    break
                with recording.open("rb", buffering=0) as handle:
                    opened = os.fstat(handle.fileno())
                    if not stat.S_ISREG(opened.st_mode) or opened.st_size != info.st_size:
                        raise ValueError("File changed during loading. Try again.")
                    remaining -= opened.st_size
                    raw = handle.read(opened.st_size)
                    if len(raw) != opened.st_size or os.fstat(handle.fileno()).st_size != opened.st_size:
                        raise ValueError("File changed during loading. Try again.")
                with self.lock:
                    previous = len(self.files)
                    self.add(item.name, raw)
                    report["added"] += len(self.files) - previous
                continue
            except (OSError, OverflowError):
                error = "File could not be read."
            except ValueError as exc:
                error = str(exc)
            error_count += 1
            if len(report["errors"]) < MAX_FOLDER_ERROR_DETAILS:
                report["errors"].append(f"{item.name}: {error}")
        if error_count > len(report["errors"]):
            report["error_count"] = error_count
        return report

    def metadata(self, key):
        file = self.files[key]
        if self.hosted:
            return file["metadata"]
        return recording_metadata(key, file)

    def save(self, view, *, replace=True, expected_revision=None):
        view = validate_view(view)
        with self.lock, views_lock(self.path):
            if self.warning:
                raise ValueError(self.warning)
            # Re-read under the shared lock so another window's saves survive.
            updated = self.read_views()
            existing = updated.get(view["name"])
            if expected_revision is not None and (existing is None or view_revision(existing) != expected_revision):
                raise ValueError("That saved view changed in another window. Review the current view before trying again.")
            if not replace and existing is not None:
                raise ViewAlreadyExists(existing)
            if self.hosted and existing is None and len(updated) >= MAX_HOSTED_SAVED_VIEWS:
                raise ValueError("This workspace has reached the saved-view limit. Delete a view before saving another.")
            updated[view["name"]] = view
            limit = MAX_HOSTED_VIEW_BYTES if self.hosted else None
            replace_settings(self.path / "views.json", list(updated.values()), limit)
            self.views = updated
        return view

    def delete_view(self, name, *, expected_revision=None):
        if not isinstance(name, str) or not name:
            raise ValueError("Choose a saved view to delete.")
        with self.lock, views_lock(self.path):
            if self.warning:
                raise ValueError(self.warning)
            updated = self.read_views()
            if name not in updated:
                raise ValueError("That saved view no longer exists.")
            if expected_revision is not None and view_revision(updated[name]) != expected_revision:
                raise ValueError("That saved view changed in another window. Refresh the page and select it again.")
            del updated[name]
            replace_settings(self.path / "views.json", list(updated.values()))
            self.views = updated
        return {"ok": True}

    def annotation_scope(self, context):
        if not isinstance(context, str) or len(context) > MAX_SETTINGS:
            raise ValueError("Invalid annotation chart context.")
        chart = json.loads(context)
        if (not isinstance(chart, list) or len(chart) < 6 or
                not isinstance(chart[0], list) or
                not all(isinstance(key, str) and re.fullmatch(r"[a-f0-9]{24}", key) for key in chart[0])):
            raise ValueError("Choose recordings before saving annotations.")
        if not chart[0] or not all(key in self.files for key in chart[0]):
            return None
        chart[0] = sorted(set(chart[0]))
        canonical = json.dumps(chart, sort_keys=True, allow_nan=False)
        return hashlib.sha256(canonical.encode("ascii")).hexdigest()

    def read_annotations(self):
        saved = self.path / "annotations.json"
        if not saved.exists():
            return []
        try:
            if saved.stat().st_size > MAX_SETTINGS:
                raise ValueError("Annotation file exceeds size limit.")
            rows = json.loads(saved.read_text(encoding="utf-8"))
            if not isinstance(rows, list) or len(rows) > MAX_ANNOTATIONS:
                raise ValueError("Invalid annotations list.")
            clean = [{"id": row["id"], "scope": row["scope"], **validate_annotation(row)} for row in rows]
            ids = {row["id"] for row in clean}
            if (len(ids) != len(clean) or any(not re.fullmatch(r"[a-f0-9]{32}", row["id"]) or
                    not re.fullmatch(r"[a-f0-9]{64}", row["scope"]) for row in clean)):
                raise ValueError("Invalid saved annotation identity.")
            return clean
        except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
            raise ValueError("Annotations could not be read. Original settings retained; fix or move annotations.json.") from exc

    def list_annotations(self, context):
        with self.lock, views_lock(self.path):
            scope = self.annotation_scope(context)
            if scope is None:
                return []
            return [{key: value for key, value in row.items() if key != "scope"}
                    for row in self.read_annotations() if row["scope"] == scope]

    def save_annotation(self, request):
        annotation = {"id": secrets.token_hex(16), **validate_annotation(request)}
        with self.lock, views_lock(self.path):
            scope = self.annotation_scope(request.get("context"))
            if scope is None:
                raise ValueError("The annotation recordings are no longer loaded.")
            rows = self.read_annotations()
            if len(rows) >= MAX_ANNOTATIONS:
                raise ValueError("300 annotations saved. Remove a saved item before adding another.")
            rows.append({**annotation, "scope": scope})
            replace_settings(self.path / "annotations.json", rows, MAX_SETTINGS)
        return annotation

    def remove_annotation(self, request):
        with self.lock, views_lock(self.path):
            scope = self.annotation_scope(request["context"])
            rows = self.read_annotations()
            kept = [row for row in rows if (row["scope"], row["id"]) != (scope, request["id"])]
            if len(kept) != len(rows):
                replace_settings(self.path / "annotations.json", kept)
        return {"ok": True}

    def sample_query(self, request, *, enforce_budget=True):
        if not isinstance(request, dict):
            raise ValueError("Plot settings must be an object.")
        view = validate_view({**request, "name": "Current"})
        ids = request.get("files", [])
        if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
            raise ValueError("Invalid recording selection.")
        signals = [(signal, None) for signal in view["signals"]]
        signals.extend((signal, compile_formula(signal["formula"])) for signal in view["calculated_signals"])
        # Snapshot immutable recording references so a slow download never holds the session lock.
        with self.lock:
            if any(key not in self.files for key in ids):
                raise ValueError("A recording was removed. Refresh the file list.")
            files = [(key, self.files[key]) for key in dict.fromkeys(ids)]
        if enforce_budget:
            self.enforce_query_budget(view, files, signals)
        return view, files, signals

    def enforce_query_budget(self, view, files, signals):
        enforce_sample_budget(files, len(signals))
        if self.hosted:
            rows = sum(len(file["recording"].milliseconds) for _, file in files)
            filter_work = 4 * len(active_filter_conditions(view["sample_filter"]))
            formula_work = sum(formula_work_units(signal["formula"]) for signal, formula in signals if formula is not None)
            if rows * (filter_work + formula_work) > MAX_HOSTED_ANALYSIS_WORK:
                raise ValueError("This request exceeds the hosted calculation limit. Select fewer recordings, filters, or simpler calculated signals.")

    def sample_groups(self, query, missing):
        view, files, signals = query
        include_x = bool(view["x_signal"]) or (view["x"] == "elapsed" and view["alignment"] is not None)
        for key, file, columns, base_x, _ in recording_inputs(files, view, missing, {}):
            series = list(selected_values(file, columns, signals, missing))
            if not series:
                continue
            # Select finite pairs from the original arrays in sample-then-signal order.
            eligible = np.column_stack([np.isfinite(values) for _, values in series])
            eligible &= np.isfinite(base_x)[:, None]
            yield int(np.count_nonzero(eligible)), sample_rows(
                key, file, view["x_signal"], include_x, base_x, series, eligible)

    def heat_aggregates(self, request):
        methods = ("mean", "min", "max", "final")
        entries = request.get("variables")
        if not isinstance(entries, list) or not 1 <= len(entries) <= 32:
            raise ValueError("Choose between 1 and 32 variables.")
        aggregations = {}
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("Invalid aggregate variable.")
            name, method = entry.get("name"), entry.get("method", "mean")
            if not isinstance(name, str) or not name.strip() or name in aggregations or method not in methods:
                raise ValueError("Choose distinct variables and valid aggregation methods.")
            aggregations[name] = method

        _, files, _ = self.sample_query({"files": request.get("files", []),
                                        "signals": [{"name": name} for name in aggregations]})
        heats, missing = {}, []
        mean_inputs = {}
        for _, file in files:
            recording = file["recording"]
            columns = {name: index for index, name in enumerate(recording.names)}
            primary = columns.get("HeatNo")
            alternate = columns.get("HeatNumber0LSW")
            heat_column = primary if primary is not None else alternate
            if heat_column is None:
                match = re.search(r"([0-9]+)$", Path(file["name"]).stem)
                digits = match[1].lstrip("0") if match else ""
                number = int(digits) if 1 <= len(digits) <= 10 else 0
                if not 1 <= number <= 2_147_483_647:
                    missing.append(f'{file["name"]}: heat number unavailable.')
                    continue
                groups = [(number, slice(None))]
            else:
                values = recording.values[:, heat_column]
                valid = valid_heat_numbers(values)
                if primary is not None and alternate is not None and not valid.all():
                    values = np.where(valid, values, recording.values[:, alternate])
                    valid = valid_heat_numbers(values)
                indices = np.flatnonzero(valid)
                if len(indices) != len(values):
                    missing.append(f'{file["name"]}: skipped {len(values) - len(indices)} rows without a valid heat number.')
                if not len(indices):
                    continue
                ids = values[indices].astype(np.int64)
                unique, counts = np.unique(ids, return_counts=True)
                if len(unique) > 500:
                    raise ValueError("Select recordings containing no more than 500 heat numbers.")
                groups = zip(unique.tolist(), np.split(indices[np.argsort(ids, kind="stable")],
                                                       np.cumsum(counts)[:-1]), strict=True)

            unavailable = [name for name in aggregations if name not in columns]
            if unavailable:
                missing.append(f'{file["name"]}: missing ' + ", ".join(unavailable))
            for heat, indices in groups:
                summaries = heats.setdefault(heat, {})
                if len(heats) > 500:
                    raise ValueError("Select recordings containing no more than 500 heat numbers.")
                for name, method in aggregations.items():
                    if name not in columns:
                        continue
                    values = recording.values[indices, columns[name]]
                    finite = np.isfinite(values)
                    samples = values[finite].astype(float)
                    if not len(samples):
                        continue
                    count = len(samples)
                    last_time = None
                    if method == "mean":
                        mean_inputs.setdefault((heat, name), []).append(samples)
                        continue
                    if method == "min":
                        value = float(samples.min())
                    elif method == "max":
                        value = float(samples.max())
                    else:
                        times = recording.milliseconds[indices][finite]
                        last = len(times) - 1 - int(np.argmax(times[::-1]))
                        last_time, value = int(times[last]), float(samples[last])
                    if name in summaries:
                        old, old_count, old_time = summaries[name]
                        if method == "min":
                            value = min(old, value)
                        elif method == "max":
                            value = max(old, value)
                        elif last_time < old_time:
                            last_time, value = old_time, old
                        elif last_time == old_time and value != old:
                            value = None
                        count += old_count
                    summaries[name] = value, count, last_time

        # Combine the original samples before averaging. Rounded file means can lose small values.
        for (heat, name), groups in mean_inputs.items():
            samples = groups[0] if len(groups) == 1 else np.concatenate(groups)
            heats[heat][name] = sample_mean(samples), len(samples), None

        numbers = sorted(heats)
        series = []
        for name, method in aggregations.items():
            points = [heats[number].get(name, (None, 0, None)) for number in numbers]
            if method == "final":
                for number, (value, _, timestamp) in zip(numbers, points, strict=True):
                    if value is None and timestamp is not None:
                        missing.append(f"Heat {number} · {name}: conflicting values at {format_utc(timestamp)}.")
            series.append({"name": name, "method": method, "values": [point[0] for point in points],
                           "counts": [point[1] for point in points]})
        return {"heats": numbers, "series": series, "missing": missing}

    def historical_report(self, request):
        view, files, signals = self.sample_query(request, enforce_budget=False)
        if len(signals) != 1:
            raise ValueError("Choose one signal for the historical report.")
        grouping = request.get("group_by", "day")
        if grouping not in ("day", "month"):
            raise ValueError("Choose Daily or Monthly history.")
        start = parse_date_bound(request.get("from_date", ""))
        end = parse_date_bound(request.get("through_date", ""))
        if start and end and start > end:
            raise ValueError("The first UTC date must be on or before the last UTC date.")

        groups, periods_by_file, scoped_files = {}, {}, []
        for key, file in files:
            day = timestamp_utc(file["recording"].milliseconds[0]).date()
            if (start and day < start) or (end and day > end):
                continue
            period = day.isoformat() if grouping == "day" else day.isoformat()[:7]
            periods_by_file[key] = period
            group = groups.setdefault(period, {"recordings": 0, "samples": []})
            group["recordings"] += 1
            scoped_files.append((key, file))
        if len(scoped_files) > 500:
            raise ValueError("Historical reports support up to 500 recordings. Narrow the UTC date range.")
        self.enforce_query_budget(view, scoped_files, signals)

        missing = []
        for key, file, columns, base_x, _ in recording_inputs(scoped_files, view, missing, {}):
            for _, values in selected_values(file, columns, signals, missing):
                samples = values[np.isfinite(base_x) & np.isfinite(values)]
                if samples.size:
                    groups[periods_by_file[key]]["samples"].append(samples)

        periods = []
        for period, group in sorted(groups.items()):
            slices = group["samples"]
            stats = summarize_samples(np.concatenate(slices) if slices else np.empty(0))
            periods.append({
                "period": period, "recordings": group["recordings"], "contributing_recordings": len(slices),
                "samples": stats["count"], "min": stats["min"], "mean": stats["mean"], "max": stats["max"],
            })
        signal, formula = signals[0]
        return {"signal": signal_display_text(signal, calculated=formula is not None), "periods": periods, "missing": missing}

    def heat_summary(self, request):
        view, files, signals = self.sample_query(request)
        if len(files) != 1:
            raise ValueError("Choose one recording for the heat summary.")
        key, file = files[0]
        recording = file["recording"]
        first, last = recording.milliseconds[0], recording.milliseconds[-1]
        metadata = {
            "name": file["name"], "start_utc": format_utc(first), "end_utc": format_utc(last),
            "duration_seconds": (last - first) / 1000, "samples": len(recording.milliseconds), "gaps": recording.gaps,
        }
        missing, matches, statistics = [], {}, []
        eligible_samples = 0
        for key, file, columns, base_x, _ in recording_inputs(files, view, missing, matches):
            valid_x = np.isfinite(base_x)
            eligible_samples = int(np.count_nonzero(valid_x))
            for signal, values in selected_values(file, columns, signals, missing):
                label = signal_display_text(signal, calculated="formula" in signal)
                samples = values[valid_x & np.isfinite(values)]
                statistics.append({"recording": file["name"], "recording_id": key, "signal": label, **summarize_samples(samples)})
        return {
            "recording": metadata, "filter_matches": matches.get(key) if active_filter_conditions(view["sample_filter"]) else metadata["samples"],
            "eligible_samples": eligible_samples, "statistics": statistics, "missing": missing,
        }

    def correlation(self, request):
        view, files, signals = self.sample_query(request)
        if len(files) != 1:
            raise ValueError("Choose one recording for the correlation matrix.")
        if not 2 <= len(signals) <= 12:
            raise ValueError("Choose 2 to 12 Y signals for the correlation matrix.")
        labels = [signal_display_text(signal, calculated=formula is not None) for signal, formula in signals]
        missing, values_by_signal = [], {}
        for _, file, columns, base_x, _ in recording_inputs(files, view, missing, {}):
            eligible = np.isfinite(base_x)
            for signal, values in selected_values(file, columns, signals, missing):
                values_by_signal[(signal["name"], "formula" in signal)] = values[eligible]
        columns = [values_by_signal.get((signal["name"], formula is not None)) for signal, formula in signals]
        count = len(columns)
        cells = [[None] * count for _ in columns]
        for i, left in enumerate(columns):
            for j in range(i + 1):
                cells[i][j] = cells[j][i] = pearson_pair(left, columns[j])
        return {"recording": files[0][1]["name"], "labels": labels, "cells": cells, "missing": missing}

    def sample_preview(self, request):
        missing, rows = [], []
        total = 0
        for count, group in self.sample_groups(self.sample_query(request), missing):
            total += count
            rows.extend(dict(zip(SAMPLE_FIELDS, row)) for row in islice(group, SAMPLE_PREVIEW_LIMIT - len(rows)))
        return {"rows": rows, "total": total, "missing": missing}

    def sample_download(self, request):
        query = self.sample_query(request)
        return csv_chunks(row for _, group in self.sample_groups(query, []) for row in group)

    def recording_checks(self, request):
        _, files, _ = self.sample_query({"files": [request["id"]], "signals": []})
        _, file = files[0]
        recording = file["recording"]
        columns = {name: index for index, name in enumerate(recording.names)}
        phases = ("Current1", "Current2", "Current3")
        low, high = request.get("low", 3.0), request.get("high", 20.0)
        if not all(is_finite_number(value) for value in (low, high)) or not 0 <= low < high:
            raise ValueError("Enter nonnegative current thresholds with low below high.")
        phase_missing = [name for name in phases if name not in columns]
        events, event_count = [], 0
        if not phase_missing:
            currents = recording.values[:, [columns[name] for name in phases]].astype(float)
            lows = np.isfinite(currents) & (currents < low)
            highs = np.isfinite(currents) & (currents >= high)
            flagged = lows.any(axis=1) & highs.any(axis=1)
            previous = np.r_[False, flagged[:-1] & ~recording.gap_after]
            following = np.r_[flagged[1:] & ~recording.gap_after, False]
            starts = np.flatnonzero(flagged & ~previous)
            ends = np.flatnonzero(flagged & ~following)
            event_count = len(starts)
            for start, end in zip(starts[:200], ends[:200], strict=True):
                low_phases = [str(index + 1) for index in np.flatnonzero(lows[start:end+1].any(axis=0))]
                events.append({"start": format_utc(recording.milliseconds[start]),
                               "end": format_utc(recording.milliseconds[end]),
                               "samples": int(end - start + 1), "phases": low_phases})

        def finite_max(tag, keep=None):
            if tag not in columns:
                return None
            values = recording.values[:, columns[tag]]
            eligible = np.isfinite(values)
            if keep is not None:
                eligible &= keep
            return float(values[eligible].max()) if eligible.any() else None

        primary_charge = columns.get("ChargeNumber")
        alternate_charge = columns.get("ChargeNumb")
        charge = primary_charge if primary_charge is not None else alternate_charge
        first_charge = None
        if charge is not None:
            charge_values = recording.values[:, charge]
            if primary_charge is not None and alternate_charge is not None:
                charge_values = np.where(np.isfinite(charge_values), charge_values, recording.values[:, alternate_charge])
            first_charge = finite_max("ChrgMWH", charge_values == 1)
        return {"first_charge_mwh": first_charge, "px3_kwh_per_ton": finite_max("OperKwhPerTon"),
                "events": events, "event_count": event_count, "missing": phase_missing}

    def three_signal_scatter(self, request):
        if not isinstance(request, dict):
            raise ValueError("Scatter settings must be an object.")
        x, y, third = (request.get(key) for key in ("x_signal", "y_signal", "third_signal"))
        names = (x, y, third)
        if any(not isinstance(name, str) or not name.strip() for name in names) or len(set(names)) != 3:
            raise ValueError("Choose three different recorded signals.")
        view, files, signals = self.sample_query({"x": "signal", "x_signal": x,
                                                 "signals": [{"name": y}, {"name": third}],
                                                 "files": request.get("files", []),
                                                 "sample_filter": request.get("sample_filter")})
        missing, series = [], []
        total = 0
        for key, file, columns, base_x, _ in recording_inputs(files, view, missing, {}):
            paired_values = [values for _, values in selected_values(file, columns, signals, missing)]
            if len(paired_values) != 2:
                continue
            y_values, third_values = paired_values
            indices = np.flatnonzero(np.isfinite(base_x) & np.isfinite(y_values) & np.isfinite(third_values))
            if not len(indices):
                continue
            total += len(indices)
            if total > 25_000:
                raise ValueError("Three-signal scatter supports up to 25,000 eligible points. Select fewer recordings or refine the sample filter.")
            milliseconds = file["recording"].milliseconds
            series.append({"recording": file["name"], "recording_id": key, "style": file["style"],
                           "x": base_x[indices].tolist(), "y": y_values[indices].tolist(),
                           "third": third_values[indices].tolist(), "samples": (indices + 1).tolist(),
                           "utc": [format_utc(milliseconds[i]) for i in indices]})
        return {"series": series, "missing": missing, "total": total}

    def histogram(self, request):
        view, files, signals = self.sample_query(request)
        if len(signals) != 1:
            raise ValueError("Choose one signal for the histogram.")
        bins = request.get("bins", 20)
        if type(bins) is not int or not 1 <= bins <= 50:
            raise ValueError("Choose 1 to 50 histogram bins.")
        signal, formula = signals[0]
        missing, groups = [], []
        for key, file, columns, base_x, _ in recording_inputs(files, view, missing, {}):
            for _, values in selected_values(file, columns, signals, missing):
                samples = values[np.isfinite(base_x) & np.isfinite(values)]
                groups.append((key, file, samples))
        result = {"signal": signal_display_text(signal, calculated=formula is not None),
                  "edges": [], "series": [], "missing": missing}
        nonempty = [samples for _, _, samples in groups if samples.size]
        if not nonempty:
            return result

        low = min(float(samples.min()) for samples in nonempty)
        high = max(float(samples.max()) for samples in nonempty)
        if low == high:
            edges = np.array([low, high])
        elif np.isfinite(high - low):
            edges = np.unique(np.linspace(low, high, bins + 1))
        else:
            # An opposite-sign pair can be finite even when the span overflows.
            edges = np.linspace(low / 2, high / 2, bins + 1) * 2
        result["edges"] = edges.tolist()
        for key, file, samples in groups:
            counts, _ = np.histogram(samples, bins=edges)
            result["series"].append({"recording": file["name"], "recording_id": key, "style": file["style"], "counts": counts.tolist()})
        return result

    def data(self, request):
        diagnostics_limit = MAX_HOSTED_PLOT_DIAGNOSTICS if self.hosted else None
        traces, missing, filter_matches = [], PlotDiagnostics(diagnostics_limit), {}
        view, files, signals = self.sample_query(request)
        aligned = view["x"] == "elapsed" and view["alignment"] is not None
        degree = view["fit_degree"] if view["x"] == "signal" else 0
        if self.hosted:
            # Include X, Y, and the nested timestamp/elapsed entry when present.
            values_per_row = 5 if view["x"] == "signal" or aligned else 2
            padded_rows = sum(len(file["recording"].milliseconds) + file["recording"].gaps for _, file in files)
            values = padded_rows * max(1, len(signals)) * values_per_row
            if degree:
                values += 2 * MAX_CURVE_POINTS * len(files) * len(signals)
            if values > MAX_HOSTED_PLOT_VALUES:
                raise ValueError("This chart exceeds the hosted output limit. Select fewer recordings or signals.")
        fits, fit_warnings = [], PlotDiagnostics(diagnostics_limit)
        statistics = [] if request.get("include_statistics") is True else None
        # Retain one slot per sample so filtered rows and recording gaps break lines.
        for key, f, columns, base_x, keep in recording_inputs(files, view, missing, filter_matches):
            idx = f["style"]
            r = f["recording"]
            gaps = np.flatnonzero(r.gap_after) + 1
            if statistics is not None or degree:
                valid_x = np.isfinite(base_x)
            padded_x = np.insert(base_x, gaps, np.nan)
            plotted_x_valid = np.isfinite(padded_x)
            x = plot_values(padded_x, plotted_x_valid)
            sample_info = None
            if view["x"] == "signal" or aligned:
                indices = np.arange(len(r.milliseconds))
                if keep is not None:
                    indices = np.where(keep, indices, -1)
                elapsed = r.elapsed_minutes()
                sample_info = [[format_utc(r.milliseconds[i]), float(elapsed[i])] if i >= 0 else None
                               for i in np.insert(indices, gaps, -1)]

            for s, values in selected_values(f, columns, signals, missing):
                name = s["name"]
                y = np.insert(values, gaps, np.nan)
                # Plotly uses trace IDs in CSS selectors when traces change.
                # Tags contain spaces, slashes and punctuation: hash them and
                # start with a letter so every ID is a valid CSS identifier.
                trace_key = name if "formula" not in s else "\0" + name
                trace_id = "t" + hashlib.sha256((key + "\0" + trace_key).encode()).hexdigest()[:24]
                label = signal_display_text(s, calculated="formula" in s)
                if statistics is not None or degree:
                    eligible = valid_x & np.isfinite(values)
                    samples = values[eligible]
                if statistics is not None:
                    statistics.append({"recording": f["name"], "recording_id": key, "signal": label, **summarize_samples(samples)})
                if degree:
                    try:
                        fit = polynomial_fit(base_x[eligible], samples, degree)
                    except (ValueError, np.linalg.LinAlgError) as error:
                        fit_warnings.append(f'{f["name"]} · {label}: {error}')
                    else:
                        fits.append({"trace_uid": trace_id, **fit})
                trace = {"type": "scatter", "uid": trace_id, "mode": {"lines": "lines", "scatter": "markers", "both": "lines+markers"}[view["chart"]], "name": f'{f["name"]} · {label}',
                    "meta": {"signal": label, "recording": f["name"], "recording_id": key},
                    "x": x, "y": plot_values(y, plotted_x_valid & np.isfinite(y)),
                    "yaxis": Y_AXIS_IDS[s["axis"]], "connectgaps": False,
                    "line": {"color": s["color"], "width": view["width"], "shape": view["lines"], "dash": "solid"},
                    "marker": {"color": s["color"], "size": 3, "opacity": 0.7,
                               "symbol": ["circle", "square", "diamond", "triangle-up", "cross", "x"][idx % 6]},
                    "hovertemplate": "%{x}<br>%{y:.5g}<extra>%{fullData.name}</extra>"}
                if sample_info is not None:
                    trace["customdata"] = sample_info
                    trace["hovertemplate"] = "X: %{x:.7g}<br>Y: %{y:.7g}<br>Recorded time: %{customdata[0]}<br>Elapsed: %{customdata[1]:.5g} min<extra>%{fullData.name}</extra>"
                    if aligned:
                        trace["hovertemplate"] = "Aligned: %{x:.7g} min<br>Y: %{y:.7g}<br>Recorded time: %{customdata[0]}<br>Elapsed: %{customdata[1]:.5g} min<extra>%{fullData.name}</extra>"
                traces.append(trace)
        result = {"traces": traces, "missing": missing.messages(), "filter_matches": filter_matches}
        if statistics is not None:
            result["statistics"] = statistics
        if degree:
            result["fits"] = fits
            result["fit_warnings"] = fit_warnings.messages()
        return result

    def heatmap(self, request):
        if not isinstance(request, dict):
            raise ValueError("Plot settings must be an object.")
        view, files, signals = self.sample_query({"signals": [], **request, "x": "elapsed", "x_signal": ""})
        if len(signals) != 1:
            raise ValueError("Choose one signal for the heatmap.")
        bins = request.get("bins", 40)
        if type(bins) is not int or not 1 <= bins <= 100:
            raise ValueError("Choose 1 to 100 heatmap bins.")
        if len(files) > 30:
            raise ValueError("Choose up to 30 recordings for the heatmap.")

        signal, formula = signals[0]
        missing, sampled = [], {}
        for key, file, columns, time, _ in recording_inputs(files, view, missing, {}):
            for _, values in selected_values(file, columns, signals, missing):
                eligible = np.isfinite(time) & np.isfinite(values)
                # Timestamps have millisecond precision. Use integer milliseconds
                # to keep samples on exact bin boundaries despite division by 60.
                sampled[key] = np.rint(time[eligible] * 60_000), values[eligible]

        result = {"aligned": view["alignment"] is not None,
                  "signal": signal_display_text(signal, calculated=formula is not None),
                  "edges": [], "rows": [], "missing": missing}
        times = [time for time, _ in sampled.values() if time.size]
        if not times:
            return result
        low = min(time.min() for time in times)
        high = max(time.max() for time in times)
        if low == high:
            edges = np.array([low - 500, high + 500])
        else:
            edges = np.linspace(low, high, bins + 1)

        result["edges"] = (edges / 60_000).tolist()
        for key, file in files:
            time, values = sampled.get(key, (np.array([]), np.array([])))
            # Interior boundaries go in the next bin, and the last edge is inclusive.
            indices = np.searchsorted(edges[1:-1], time, side="right")
            size = len(edges) - 1
            counts = np.bincount(indices, minlength=size)
            # Recording timestamps are ordered, so each bin occupies a contiguous slice.
            means = [sample_mean(values[end - count:end]) if count else None
                     for count, end in zip(counts, counts.cumsum(), strict=True)]
            result["rows"].append({"id": key, "recording": file["name"], "counts": counts.tolist(), "means": means})
        return result


class LocalRequestInput(io.RawIOBase):
    """Constrain each underlying socket read while HTTP headers are being parsed."""

    def __init__(self, connection, raw):
        self.connection = connection
        self.raw = raw
        self.header_deadline = None

    def readable(self):
        return True

    def begin_headers(self):
        self.header_deadline = monotonic() + LOCAL_HEADER_TIMEOUT

    def remaining_header_time(self):
        remaining = self.header_deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("HTTP request header deadline expired")
        return remaining

    def readinto(self, buffer):
        if self.header_deadline is not None:
            self.connection.settimeout(min(LOCAL_SOCKET_TIMEOUT, self.remaining_header_time()))
        return self.raw.readinto(buffer)

    def end_headers(self):
        self.remaining_header_time()
        self.connection.settimeout(LOCAL_SOCKET_TIMEOUT)
        self.header_deadline = None

    def close(self):
        try:
            self.raw.close()
        finally:
            super().close()


class LocalHTTPHandler(BaseHTTPRequestHandler):
    # Put the deadline below the buffer, where one readline can make many socket reads.
    rbufsize = 0

    def setup(self):
        super().setup()
        self.request_input = LocalRequestInput(self.connection, self.rfile)
        self.rfile = io.BufferedReader(self.request_input)

    def handle_one_request(self):
        self.request_input.begin_headers()
        super().handle_one_request()

    def parse_request(self):
        if not super().parse_request():
            return False
        self.request_input.end_headers()
        return True


class LocalHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *args, **kwargs):
        self.handler_slots = threading.BoundedSemaphore(MAX_LOCAL_HANDLERS)
        super().__init__(*args, **kwargs)

    def get_request(self):
        connection, address = super().get_request()
        try:
            connection.settimeout(LOCAL_SOCKET_TIMEOUT)
        except OSError:
            connection.close()
            raise
        return connection, address

    def process_request(self, request, client_address):
        if not self.handler_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.handler_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.handler_slots.release()


def make_server(session, port=0, upload_key=None):
    # The hosted viewer imports shared calculation code without the desktop transport.
    from h11 import ProtocolError as HTTPProtocolError
    from wsproto import ConnectionType, WSConnection, events as ws
    from wsproto.utilities import ProtocolError as WebSocketProtocolError

    token = secrets.token_urlsafe(32)
    prefix = "/" + token + "/"
    assets = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    if upload_key is None:
        upload_key = secrets.token_bytes(32)
    scripts = {"cursor_tools.js": (assets / "cursor_tools.js").read_bytes(),
               "plotly.js": get_plotlyjs().encode()}
    page = (assets / "viewer.html").read_bytes().replace(b"UPLOAD_SESSION_KEY", b64encode(upload_key))
    for script, body in scripts.items():
        asset = script.encode()
        integrity = b"sha384-" + b64encode(hashlib.sha384(body).digest())
        page = page.replace(b'src="' + asset + b'"', b'src="' + asset + b'" integrity="' + integrity + b'"')

    class Handler(LocalHTTPHandler):
        def log_message(self, *args):
            pass

        def send(self, payload, status=200, kind="application/json"):
            body = json.dumps(payload, allow_nan=False).encode() if kind == "application/json" else payload
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            # Same-origin form posts retain their Origin while off-site requests receive no referrer.
            self.send_header("Referrer-Policy", "same-origin" if kind == "text/html" else "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def send_samples(self, chunks):
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="EAF-samples.csv"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            try:
                for chunk in chunks:
                    self.wfile.write(chunk)
            except OSError:
                # The browser may cancel a download after the response has begun.
                pass

        def receive_upload(self, path):
            """Prove session identity on this socket before the client sends its recording."""
            peer = WSConnection(ConnectionType.SERVER)
            try:
                headers = [(name.encode("ascii"), value.encode("latin-1")) for name, value in self.headers.items()]
                peer.initiate_upgrade_connection(headers, path)
                request, = peer.events()
                protocol, = request.subprotocols
                if not re.fullmatch(r"eaf-upload\.[0-9a-f]{64}", protocol):
                    raise ValueError("Invalid recording upload challenge.")
            except (AttributeError, ValueError, HTTPProtocolError, WebSocketProtocolError):
                self.send({"error": "Invalid recording upload connection."}, 400)
                return

            self.close_connection = True
            proof = hmac.digest(upload_key, protocol.encode("ascii"), "sha256").hex()
            try:
                self.wfile.write(peer.send(ws.AcceptConnection(subprotocol=protocol)))
                self.wfile.write(peer.send(ws.TextMessage(data=proof)))
                result = self.read_upload(peer)
                if result is not None:
                    self.wfile.write(peer.send(ws.TextMessage(data=json.dumps(result, allow_nan=False))))
                    self.wfile.write(peer.send(ws.CloseConnection(code=1000)))
            except (OSError, WebSocketProtocolError):
                # The browser or launcher can close an in-flight upload.
                return

        def read_upload(self, peer):
            filename_parts = []
            filename_length = 0
            filename = None
            recording = bytearray()
            deadline = monotonic() + 120
            try:
                while (remaining := deadline - monotonic()) > 0:
                    self.connection.settimeout(min(LOCAL_SOCKET_TIMEOUT, remaining))
                    block = self.rfile.read1(64 * 1024)
                    if not block:
                        return None
                    peer.receive_data(block)
                    for event in peer.events():
                        if isinstance(event, ws.Ping):
                            self.wfile.write(peer.send(event.response()))
                        elif isinstance(event, ws.CloseConnection):
                            self.wfile.write(peer.send(event.response()))
                            return None
                        elif isinstance(event, ws.TextMessage) and filename is None:
                            filename_length += len(event.data.encode("utf-8"))
                            if filename_length > 1024:
                                raise ValueError("The recording filename is too long.")
                            if event.data:
                                filename_parts.append(event.data)
                            if event.message_finished:
                                filename = "".join(filename_parts)
                                if not filename.lower().endswith(".rph"):
                                    raise ValueError("Choose an RPH file.")
                        elif isinstance(event, ws.BytesMessage) and filename is not None:
                            if len(recording) + len(event.data) > MAX_FILE:
                                raise ValueError("File exceeds 128 MB.")
                            recording.extend(event.data)
                            if event.message_finished:
                                return session.add(filename, recording)
                        elif isinstance(event, (ws.TextMessage, ws.BytesMessage)):
                            raise ValueError("Invalid recording upload message.")
                return {"error": "The recording upload timed out."}
            except ValueError as exc:
                return {"error": str(exc)}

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
            if route == "upload":
                if self.command == "GET" and not url.query and self.headers.get("Upgrade", "").lower() == "websocket":
                    self.receive_upload(url.path)
                else:
                    self.send({"error": "Use an authenticated viewer connection to upload recordings."}, 400)
                return
            try:
                if self.command == "GET":
                    if route == "":
                        self.send(page, kind="text/html")
                    elif route in scripts:
                        self.send(scripts[route], kind="application/javascript")
                    elif route == "state":
                        session.reload_views()
                        folder, folder_warning = "", ""
                        try:
                            folder = session.recording_folder()
                        except ValueError as exc:
                            folder_warning = str(exc)
                        with session.lock:
                            self.send({"files": [session.metadata(k) for k in session.files],
                                       "views": [view_with_revision(view) for view in session.views.values()],
                                       "presets": STANDARD_VIEWS, "warning": session.warning, "recording_folder": folder,
                                       "recording_folder_warning": folder_warning})
                    else:
                        self.send({"error": "Not found"}, 404)
                    return
                if route in ("save-recording-folder", "load-recording-folder") and (
                        origin != "http://" + expected_host or self.headers.get_content_type() != "application/json"):
                    self.send({"error": "Use the local viewer to configure and load recording folders."}, 403)
                    return
                size = int(self.headers.get("Content-Length", "0"))
                limit = MAX_SETTINGS
                if route == "samples.csv":
                    limit = 3 * MAX_SETTINGS + len("selection=")
                if not 0 < size <= limit:
                    raise ValueError("Request is empty or too large (RPH limit: 128 MB).")
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError("Incomplete upload.")
                if route == "samples.csv":
                    fields = parse_qs(raw.decode(), strict_parsing=True, max_num_fields=1)
                    selection = fields["selection"][0]
                    if len(selection.encode()) > MAX_SETTINGS:
                        raise ValueError("Sample selection is too large.")
                    self.send_samples(session.sample_download(json.loads(selection)))
                    return
                data = json.loads(raw)
                if route == "plot":
                    self.send(session.data(data))
                elif route == "recording-checks":
                    self.send(session.recording_checks(data))
                elif route == "three-signal-scatter":
                    self.send(session.three_signal_scatter(data))
                elif route == "sample-preview":
                    self.send(session.sample_preview(data))
                elif route == "histogram":
                    self.send(session.histogram(data))
                elif route == "correlation":
                    self.send(session.correlation(data))
                elif route == "heat-summary":
                    self.send(session.heat_summary(data))
                elif route == "heat-aggregates":
                    self.send(session.heat_aggregates(data))
                elif route == "historical-report":
                    self.send(session.historical_report(data))
                elif route == "save":
                    options = parse_qs(url.query, keep_blank_values=True)
                    replace = options.get("replace") != ["false"]
                    expected_revision = options.get("expected_revision", [None])[0]
                    saved = session.save(data, replace=replace, expected_revision=expected_revision)
                    self.send(view_with_revision(saved))
                elif route == "delete-view":
                    self.send(session.delete_view(data["name"], expected_revision=data.get("expected_revision")))
                elif route == "save-recording-folder":
                    saved = session.save_recording_folder(data["path"], expected_path=data.get("expected_path"))
                    self.send({"path": saved})
                elif route == "load-recording-folder":
                    self.send(session.load_recording_folder(data["from"], data["through"], data["path"]))
                elif route == "annotations":
                    self.send(session.list_annotations(data["context"]))
                elif route == "save-annotation":
                    self.send(session.save_annotation(data))
                elif route == "remove-annotation":
                    self.send(session.remove_annotation(data))
                elif route == "heatmap":
                    self.send(session.heatmap(data))
                elif route == "remove":
                    with session.lock:
                        session.files.pop(data["id"], None)
                    self.send({"ok": True})
                else:
                    self.send({"error": "Not found"}, 404)
            except ViewAlreadyExists as exc:
                self.send({"error": str(exc), "name": exc.view_name, "revision": exc.revision}, 409)
            except (ValueError, KeyError, TypeError, OSError, RecursionError) as exc:
                self.send({"error": str(exc)}, 400)

        do_GET = handle_request
        do_POST = handle_request

    server = LocalHTTPServer(("127.0.0.1", port), Handler)
    return server, f"http://127.0.0.1:{server.server_port}{prefix}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--views", default=str(Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Dauch" / "EAF Graph Viewer"))
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--launcher", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    session = Session(args.views)
    for path in args.files:
        p = Path(path)
        if p.stat().st_size > MAX_FILE:
            raise ValueError("RPH exceeds 128 MB.")
        session.add(p.name, p.read_bytes())
    upload_key = secrets.token_bytes(32)
    server, url = make_server(session, upload_key=upload_key)
    print(f"{url} {b64encode(upload_key).decode('ascii')}" if args.launcher else url, flush=True)
    if not args.no_browser and not args.launcher:
        webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    main()
