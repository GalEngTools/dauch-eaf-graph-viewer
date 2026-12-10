"""Reader, comparison, persistence and local HTTP integration checks.

Five real recordings are optional local fixtures. Synthetic tests always run;
real-file checks are explicitly skipped when those private fixtures are absent.
"""
import copy
import csv
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from urllib.parse import urlencode
import numpy as np
import graph_viewer
from rph_reader import read_rph
from graph_viewer import Session, make_server, validate_view
from standard_views import STANDARD_VIEWS
from verify_graph_package import UploadRejected, upload_recording

FIXTURE_FOLDER = os.environ.get("EAF_RPH_DIR")
LEGACY_FIXTURES = sorted(
    (path for path in Path(FIXTURE_FOLDER).glob("*") if path.suffix.lower() == ".rph" and path.is_file()),
    key=lambda path: (path.name.casefold(), path.name),
) if FIXTURE_FOLDER else []


def fixture(names=("Current1", "Current2"), delta=0):
    raw=bytearray(23);raw[:4]=b'\x81\x07\x0f\x2c';struct.pack_into('<H',raw,21,len(names))
    for name in names:
        b=name.encode('ascii');raw.extend(bytes([len(b)])+b)
    raw.extend(struct.pack('<I',3))
    for row in range(3):raw.extend(struct.pack('<H',len(names))+struct.pack('<'+'f'*len(names),*[row+i+delta for i in range(len(names))]))
    raw.extend(struct.pack('<H',3))
    for sec in (1000,1001,1010):raw.extend(struct.pack('<IHHI',sec+delta,250,360,0))
    raw.extend(b'\0'*4)
    return bytes(raw)


def sample_fixture(names, rows, stamps):
    raw = bytearray(23)
    raw[:4] = b"\x81\x07\x0f\x2c"
    struct.pack_into("<H", raw, 21, len(names))
    for name in names:
        raw.extend(bytes([len(name)]) + name.encode("ascii"))
    raw.extend(struct.pack("<I", len(rows)))
    for row in rows:
        raw.extend(struct.pack(f"<H{len(names)}f", len(names), *row))
    raw.extend(struct.pack("<H", len(rows)))
    for second, millisecond in stamps:
        raw.extend(struct.pack("<IHHI", second, millisecond, 0, 0))
    return bytes(raw + b"\0" * 4)


class ViewerTests(unittest.TestCase):
    @unittest.skipUnless(LEGACY_FIXTURES, "Private legacy RPH fixture not available; set EAF_RPH_DIR")
    def test_real_file_and_all_presets(self):
        raw = LEGACY_FIXTURES[0].read_bytes()
        recording = read_rph(raw)
        columns = struct.unpack_from("<H", raw, 21)[0]
        offset = 23
        for _ in range(columns):
            offset += 1 + raw[offset]
        rows = struct.unpack_from("<I", raw, offset)[0]
        self.assertEqual(recording.layout, "legacy")
        self.assertEqual(recording.values.shape, (rows, columns))
        stride = 2 + 4 * columns
        last_row = offset + 4 + (rows - 1) * stride + 2
        expected = struct.unpack_from(f"<{columns}f", raw, last_row)
        np.testing.assert_array_equal(recording.values[-1], expected)
        timestamp_offset = offset + 4 + rows * stride + 2
        timestamps = [seconds * 1000 + milliseconds for seconds, milliseconds in
                      struct.iter_unpack("<IH6x", raw[timestamp_offset:-4])]
        np.testing.assert_array_equal(recording.milliseconds, timestamps)
        self.assertEqual(recording.gaps, sum(b - a > 5000 for a, b in zip(timestamps, timestamps[1:])))
        for view in STANDARD_VIEWS:
            self.assertTrue({signal["name"] for signal in view["signals"]} <= set(recording.names))

    def test_visualkb_header_preserves_recording(self):
        raw = fixture()
        tagged = raw[:20] + b"\x08VisualKB" + raw[21:]
        expected = read_rph(raw)
        actual = read_rph(tagged)
        self.assertEqual(expected.layout, "legacy")
        self.assertEqual(actual.layout, "visualkb")
        self.assertEqual(actual.names, expected.names)
        np.testing.assert_array_equal(actual.values, expected.values)
        np.testing.assert_array_equal(actual.seconds, expected.seconds)
        self.assertEqual(actual.gaps, expected.gaps)
        for bad in (tagged[:29], tagged[:30], tagged[:-1]):
            with self.assertRaises(ValueError):
                read_rph(bad)

    def test_rph_layout_metadata_only_for_valid_recordings(self):
        raw = fixture()
        tagged = raw[:20] + b"\x08VisualKB" + raw[21:]
        with tempfile.TemporaryDirectory() as folder:
            session = Session(Path(folder))
            legacy = session.add("legacy.rph", raw)
            visualkb = session.add("tagged.rph", tagged)
            self.assertEqual(legacy["rph_layout"], "legacy")
            self.assertEqual(session.metadata(visualkb["id"])["rph_layout"], "visualkb")
            with self.assertRaisesRegex(ValueError, "supported RPH headers"):
                session.add("foreign.rph", b"CSV!" + raw[4:])
            self.assertEqual(len(session.files), 2)

    def test_corrupt_files_rejected(self):
        raw=fixture()
        for bad in (raw[:20],raw[:-1],raw+b'\0',b'CSV!'+raw[4:]):
            with self.assertRaises(ValueError):read_rph(bad)
        bad=bytearray(raw);bad[-12:-10]=b'\xff\xff'
        with self.assertRaises(ValueError):read_rph(bad)

    def test_heatmap_shares_aligned_time_bins_and_leaves_unsampled_cells_blank(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Session(Path(folder))
            alpha = engine.add("alpha.rph", sample_fixture(("Y", "Gate", "Trigger"),
                [(1, 1, 0), (2, 1, 1), (4, 1, 1), (99, 0, 1), (10, 1, 1), (float("nan"), 1, 1)],
                [(100, 0), (101, 0), (102, 0), (103, 0), (111, 0), (115, 0)]))
            beta = engine.add("beta.rph", sample_fixture(("Y", "Gate", "Trigger"),
                [(5, 1, 0), (6, 1, 1), (9, 1, 1)], [(200, 0), (202, 0), (212, 0)]))
            missing = engine.add("missing.rph", sample_fixture(("Z", "Gate", "Trigger"),
                [(5, 1, 0), (6, 1, 1)], [(200, 0), (202, 0)]))
            result = engine.heatmap({
                "files": [alpha["id"], beta["id"], missing["id"]],
                "signals": [{"name": "Y"}], "bins": 4,
                "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1},
                "alignment": {"signal": "Trigger", "direction": "rising", "threshold": 1},
            })
            self.assertTrue(result["aligned"])
            self.assertEqual(result["signal"], "Y")
            self.assertEqual(result["missing"], ["missing.rph: Y"])
            np.testing.assert_allclose(result["edges"], np.linspace(-2 / 60, 10 / 60, 5))
            self.assertEqual([row["recording"] for row in result["rows"]], ["alpha.rph", "beta.rph", "missing.rph"])
            self.assertEqual([row["counts"] for row in result["rows"]], [[2, 1, 0, 1], [2, 0, 0, 1], [0, 0, 0, 0]])
            self.assertEqual([row["means"] for row in result["rows"]], [[1.5, 4, None, 10], [5.5, None, None, 9], [None, None, None, None]])

            calculated = engine.heatmap({"files": [alpha["id"]], "bins": 1,
                "calculated_signals": [{"name": "Large", "formula": "Y * 1e307", "label": "Scaled", "unit": "A"}]})
            self.assertFalse(calculated["aligned"])
            self.assertEqual(calculated["signal"], "Scaled (calculated) [A]")
            self.assertEqual(calculated["rows"][0]["counts"], [4])
            self.assertAlmostEqual(calculated["rows"][0]["means"][0] / 1e307, 4.25)
            with self.assertRaisesRegex(ValueError, "Choose one"):
                engine.heatmap({"files": [alpha["id"]]})
            with self.assertRaisesRegex(ValueError, "bins"):
                engine.heatmap({"files": [alpha["id"]], "signals": [{"name": "Y"}], "bins": True})
    def test_heatmap_mean_preserves_samples_when_large_values_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("cancelling.rph", sample_fixture(
                ("Large", "Small"), [(1, 0), (0, 1), (-1, 0), (0, 3), (0, 5), (0, 7)],
                [(1000, 0), (1001, 0), (1002, 0), (1010, 0), (1011, 0), (1012, 0)],
            ))
            request = {"files": [recording["id"]], "signals": [], "bins": 3,
                       "calculated_signals": [{"name": "Balanced", "formula": "Large * 1e16 + Small"}]}
            row = session.heatmap(request)["rows"][0]
            self.assertEqual(row["counts"], [3, 0, 3])
            self.assertEqual(row["means"], [1 / 3, None, 5])

    def test_overlay_preserves_values_and_breaks_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session(d);a=s.add('first.rph',fixture());b=s.add('second.rph',fixture(delta=100))
            request={'files':[a['id'],b['id']], 'signals':[{'name':'Current1','axis':'right','color':'#112233'}]}
            traces=s.data(request)['traces'];self.assertEqual(len(traces),2)
            self.assertEqual(traces[0]['x'],traces[1]['x']);self.assertEqual(traces[0]['y'],[0,1,None,2]);self.assertEqual(traces[1]['y'],[100,101,None,102])
            self.assertEqual(traces[0]['yaxis'], 'y2')
            self.assertEqual([trace['line']['dash'] for trace in traces], ['solid', 'solid'])
            request['x']='clock';t=s.data(request)['traces'];self.assertEqual(t[1]['x'][0]-t[0]['x'][0],100000)
            request['files']=[b['id']];self.assertEqual(len(s.data(request)['traces']),1)
            self.assertEqual(s.add('duplicate.rph',fixture())['id'],a['id']);self.assertEqual(len(s.files),2)

    def test_recording_gap_boundary_uses_exact_milliseconds(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            epoch = 2 ** 31
            recording = session.add("gap-boundary.rph", sample_fixture(
                ("Current1", "Current2", "Current3"),
                [(0, 30, 30), (2, 30, 30), (2, 30, 30)],
                [(epoch - 2, 4), (epoch + 3, 4), (epoch + 8, 5)],
            ))
            view = {"files": [recording["id"]], "signals": [{"name": "Current1"}]}
            self.assertEqual(session.heat_summary(view)["recording"]["gaps"], 1)
            self.assertEqual(session.data(view)["traces"][0]["y"], [0, 2, None, 2])
            aligned = session.data({**view, "alignment": {
                "signal": "Current1", "threshold": 2, "direction": "rising",
            }})
            self.assertEqual(aligned["traces"][0]["x"][1], 0)
            checks = session.recording_checks({"id": recording["id"]})
            self.assertEqual([event["samples"] for event in checks["events"]], [2, 1])

    def test_sample_filter_preserves_xy_pairing_and_excludes_missing_recordings(self):
        raw = bytearray(fixture(("Current1", "Current2")))
        row_start = 23 + sum(1 + len(name) for name in ("Current1", "Current2")) + 4
        struct.pack_into("<f", raw, row_start + 10 + 2, float("nan"))
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)
            first = session.add("first.rph", bytes(raw))
            second = session.add("second.rph", fixture(delta=100))
            missing = session.add("missing.rph", fixture(("Other", "Current2")))
            excluded = session.add("excluded.rph", fixture(delta=-100))
            view = {
                "files": [recording["id"] for recording in (first, second, missing, excluded)],
                "x": "signal",
                "x_signal": "Current2",
                "signals": [{"name": "Current2"}],
                "sample_filter": {"signal": "Current1", "operator": "ge", "threshold": 0},
            }

            result = session.data(view)
            self.assertEqual(result.get("filter_matches"), {
                first["id"]: 2, second["id"]: 3, excluded["id"]: 0,
            })
            self.assertEqual(result["missing"], ["missing.rph: filter signal Current1"])
            self.assertEqual(len(result["traces"]), 2)
            trace = result["traces"][0]
            self.assertEqual(trace["x"], [1, None, None, 3])
            self.assertEqual(trace["y"], [1, None, None, 3])
            self.assertEqual(trace["customdata"][1:3], [None, None])
            self.assertAlmostEqual(trace["customdata"][3][1], 10 / 60)
            self.assertFalse(trace["connectgaps"])
            self.assertEqual(result["traces"][1]["y"], [101, 102, None, 103])

            time_view = {**view, "files": [first["id"]], "x": "elapsed"}
            trace = session.data(time_view)["traces"][0]
            self.assertEqual(trace["x"], [0, None, None, 10 / 60])
            trace = session.data({**time_view, "sample_filter": None})["traces"][0]
            self.assertEqual(trace["y"], [1, 2, None, 3])

    def test_combined_sample_filter_matches_plot_statistics_and_csv(self):
        import csv
        rule = {
            "signal": "Current1", "operator": "between", "threshold": 0, "upper": 2,
            "and": {"source": "elapsed", "operator": "between", "threshold": 1 / 60, "upper": 10 / 60},
        }
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("first.rph", fixture())
            second = session.add("second.rph", fixture(delta=100))
            view = {
                "files": [first["id"], second["id"]], "signals": [{"name": "Current2"}],
                "sample_filter": rule, "include_statistics": True,
            }
            plot = session.data(view)
            self.assertEqual(plot["filter_matches"], {first["id"]: 2, second["id"]: 0})
            self.assertEqual(plot["traces"][0]["y"], [None, 2, None, 3])
            self.assertEqual(plot["statistics"][0]["count"], 2)
            self.assertEqual([row["sample"] for row in session.sample_preview(view)["rows"]], [2, 3])
            export = csv.DictReader(b"".join(session.sample_download(view)).decode().splitlines())
            self.assertEqual([int(row["sample"]) for row in export], [2, 3])
            session.save({**view, "name": "Filtered"})
            self.assertEqual(Session(folder).views["Filtered"]["sample_filter"], rule)
            with self.assertRaises(ValueError):
                validate_view({**view, "sample_filter": {**rule, "upper": -1}})

    def test_elapsed_filter_keeps_exact_minute_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            stamps = [(1_800_000_000, 0), (1_800_000_060, 59),
                      (1_800_000_060, 60), (1_800_000_060, 61)]
            raw = sample_fixture(("Current1",), [(2,), (3,), (4,), (5,)], stamps)
            recording = session.add("Elapsed filter.rph", raw)
            key = recording["id"]
            view = {"files": [key], "signals": [{"name": "Current1"}]}
            rule = {"source": "elapsed", "operator": "between", "threshold": 1.001, "upper": 1.001}
            filtered = {**view, "sample_filter": rule}
            plot = session.data(filtered)
            self.assertEqual(plot["filter_matches"], {key: 1})
            self.assertEqual(plot["traces"][0]["x"], [None, None, None, 1.001, None])
            self.assertEqual(plot["traces"][0]["y"], [None, None, None, 4, None])

            for operator, expected in (("gt", [4]), ("ge", [3, 4]), ("lt", [1, 2]), ("le", [1, 2, 3])):
                with self.subTest(operator=operator):
                    query = {**view, "sample_filter": {**rule, "operator": operator}}
                    self.assertEqual([row["sample"] for row in session.sample_preview(query)["rows"]], expected)

            rows = session.sample_preview(filtered)["rows"]
            self.assertEqual([(row["sample"], row["elapsed_minutes"]) for row in rows], [(3, 1.001)])
            export = csv.DictReader(b"".join(session.sample_download(filtered)).decode().splitlines())
            self.assertEqual([row["elapsed_minutes"] for row in export], ["1.001"])
            summary = session.heat_summary(filtered)
            self.assertEqual(summary["filter_matches"], 1)
            self.assertEqual(summary["recording"]["duration_seconds"], 60.061)

    def test_plot_alignment_and_hover_use_recorded_milliseconds(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            base = 2_147_483_650
            raw = sample_fixture(("Gate", "Response"), [(0, 10), (1, 11), (1, 12)],
                                 [(base, 2), (base, 3), (base, 4)])
            recording = session.add("Alignment.rph", raw)
            view = {"files": [recording["id"]], "signals": [{"name": "Response"}]}
            clock = session.data({**view, "x": "clock"})["traces"][0]
            self.assertEqual(clock["x"], [2_147_483_650_002, 2_147_483_650_003, 2_147_483_650_004])
            alignment = {"signal": "Gate", "direction": "rising", "threshold": 1}
            aligned = session.data({**view, "alignment": alignment})["traces"][0]
            self.assertEqual(aligned["x"], [-1 / 60_000, 0, 1 / 60_000])
            expected_hover = [["2038-01-19T03:14:10.002+00:00", 0],
                              ["2038-01-19T03:14:10.003+00:00", 1 / 60_000],
                              ["2038-01-19T03:14:10.004+00:00", 2 / 60_000]]
            self.assertEqual(aligned["customdata"], expected_hover)
            xy = session.data({**view, "x": "signal", "x_signal": "Gate"})["traces"][0]
            self.assertEqual(xy["customdata"], expected_hover)

    def test_align_recordings_on_first_adjacent_crossing(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            names = ("Gate", "Response")
            times = [(1000 + i, 0) for i in range(4)]
            first = session.add("first.rph", sample_fixture(names, [(0, 10), (2, 11), (0, 12), (2, 13)], times))
            second = session.add("second.rph", sample_fixture(names, [(0, 20), (0, 21), (2, 22), (2, 23)], times))
            broken = session.add("gap.rph", sample_fixture(names, [(0, 30), (2, 31)], [(1000, 0), (1010, 0)]))
            unknown = session.add("missing.rph", fixture(("Other", "Response")))
            nonfinite = session.add("unknown-crossing.rph", sample_fixture(
                names, [(0, 40), (float("nan"), 41), (2, 42), (2, 43)], times))
            rule = {"signal": "Gate", "direction": "rising", "threshold": 2}
            view = {"name": "Aligned", "files": [f["id"] for f in (first, second, broken, unknown, nonfinite)],
                    "signals": [{"name": "Response"}], "mode": "overlay", "x": "elapsed", "alignment": rule}
            result = session.data(view)
            self.assertEqual([trace["x"] for trace in result["traces"]],
                             [[-1/60, 0, 1/60, 2/60], [-2/60, -1/60, 0, 1/60]])
            self.assertEqual([trace["y"] for trace in result["traces"]], [[10, 11, 12, 13], [20, 21, 22, 23]])
            self.assertEqual(len(result["missing"]), 3)
            self.assertEqual(session.save(view)["alignment"], rule)
            self.assertEqual(Session(folder).views["Aligned"]["alignment"], rule)

            filtered = {**view, "files": [first["id"]],
                        "sample_filter": {"source": "elapsed", "operator": "ge", "threshold": 2/60}}
            self.assertEqual(session.data(filtered)["traces"][0]["x"], [None, None, 1/60, 2/60])
            rows = session.sample_preview(filtered)["rows"]
            self.assertEqual([(row["sample"],row["elapsed_minutes"],row["x_value"]) for row in rows],
                             [(3, 2/60, 1/60), (4, 3/60, 2/60)])
            csv_rows = list(csv.DictReader(b"".join(session.sample_download(filtered)).decode("utf-8-sig").splitlines()))
            self.assertEqual([float(row["x_value"]) for row in csv_rows], [1/60, 2/60])
            clock = session.data({**filtered, "x": "clock", "sample_filter": None})["traces"][0]
            self.assertEqual(clock["x"], [1_000_000, 1_001_000, 1_002_000, 1_003_000])
            falling = session.data({**filtered, "sample_filter": None,
                                    "alignment": {**rule, "direction": "falling", "threshold": 0}})
            self.assertEqual(falling["traces"][0]["x"], [-2/60, -1/60, 0, 1/60])
            with self.assertRaises(ValueError):
                validate_view({**view, "alignment": {**rule, "direction": "unknown"}})

    def test_sample_filter_settings_validate_and_roundtrip(self):
        rule = {"signal": "Current1", "operator": "gt", "threshold": 1.25}
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)
            session.save({**STANDARD_VIEWS[0], "name": "Filtered", "sample_filter": rule})
            self.assertEqual(Session(d).views["Filtered"].get("sample_filter"), rule)
            self.assertIsNone(validate_view(STANDARD_VIEWS[0]).get("sample_filter"))
            for bad in ({}, {**rule, "signal": " "}, {**rule, "operator": []},
                        {**rule, "operator": "unknown"}, {**rule, "threshold": True},
                        {**rule, "threshold": float("nan")}, {**rule, "threshold": 10**400}):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    validate_view({**STANDARD_VIEWS[0], "sample_filter": bad})

    def test_multiple_toggleable_filter_conditions(self):
        conditions = [
            {"signal": "Current1", "operator": "ge", "threshold": 0, "enabled": True},
            {"source": "elapsed", "operator": "ge", "threshold": 1 / 60, "enabled": True},
            {"signal": "Current2", "operator": "le", "threshold": 2, "enabled": True},
            {"signal": "Missing", "operator": "gt", "threshold": 5, "enabled": False},
        ]
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("generated.rph", fixture())
            view = {"name": "Filtered", "files": [recording["id"]],
                    "signals": [{"name": "Current2"}], "sample_filter": {"conditions": conditions}}
            plot = session.data(view)
            self.assertEqual(plot["filter_matches"], {recording["id"]: 1})
            self.assertEqual(plot["missing"], [])
            self.assertEqual([row["sample"] for row in session.sample_preview(view)["rows"]], [2])
            session.save(view)
            self.assertEqual(Session(folder).views["Filtered"]["sample_filter"], {"conditions": conditions})
            unfiltered = {"conditions": [{**row, "enabled": False} for row in conditions]}
            self.assertEqual(session.data({**view, "sample_filter": unfiltered}),
                             session.data({**view, "sample_filter": None}))
            self.assertEqual(session.heat_summary({**view, "sample_filter": unfiltered})["filter_matches"],
                             recording["rows"])
        for invalid in ([], conditions * 9, [{**conditions[0], "enabled": 1}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_view({**view, "sample_filter": {"conditions": invalid}})

    def test_stale_view_deletion_preserves_recreated_definition(self):
        with tempfile.TemporaryDirectory() as folder:
            reader = Session(folder)
            writer = Session(folder)
            name = "Heat review"
            writer.save({"name": name, "signals": [{"name": "Current1"}]})
            server, url = make_server(reader)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def current_revision():
                with urlopen(url + "state") as response:
                    state = json.load(response)
                return next(view for view in state["views"] if view["name"] == name).get("revision", "")

            def delete(revision):
                body = json.dumps({"name": name, "expected_revision": revision}).encode()
                headers = {"Content-Type": "application/json"}
                with urlopen(Request(url + "delete-view", data=body, headers=headers)) as response:
                    return json.load(response)

            try:
                stale_revision = current_revision()
                writer.delete_view(name)
                updated = writer.save({"name": name, "signals": [{"name": "Current2"}]})
                settings = Path(folder) / "views.json"
                before = settings.read_bytes()
                with self.assertRaises(HTTPError) as conflict:
                    delete(stale_revision)
                with conflict.exception as response:
                    self.assertEqual(response.code, 400)
                    self.assertIn("changed in another window", json.load(response)["error"])
                self.assertEqual(settings.read_bytes(), before)
                self.assertEqual(Session(folder).views[name], updated)

                fresh_revision = current_revision()
                self.assertNotEqual(fresh_revision, stale_revision)
                self.assertEqual(delete(fresh_revision), {"ok": True})
                self.assertEqual(Session(folder).views, {})
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_delete_saved_view_preserves_other_windows_saves(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Session(folder)
            first.save({"name": "Delete me", "signals": [{"name": "Current1"}]})
            second = Session(folder)
            second.save({"name": "Keep me", "signals": [{"name": "Current2"}]})
            self.assertEqual(first.delete_view("Delete me"), {"ok": True})
            self.assertEqual(list(Session(folder).views), ["Keep me"])
            with self.assertRaisesRegex(ValueError, "no longer exists"):
                first.delete_view("Delete me")

    def test_chart_appearance_roundtrips_without_changing_plot_data(self):
        legacy = {"name": "Comparison", "signals": [{"name": "Current1"}]}
        defaults = validate_view(legacy)
        self.assertIs(defaults.get("show_grid"), True)
        self.assertEqual(defaults["legend"], "auto")
        appearance = {**legacy, "show_grid": False, "legend": "hide"}
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("generated.rph", fixture())
            session.save(appearance)
            saved = Session(folder).views["Comparison"]
            self.assertIs(saved["show_grid"], False)
            self.assertEqual(saved["legend"], "hide")
            files = [recording["id"]]
            self.assertEqual(session.data({**appearance, "files": files}), session.data({**legacy, "files": files}))
        for field, invalid in (("show_grid", 0), ("show_grid", "no"), ("legend", True), ("legend", "off")):
            with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                validate_view({**legacy, field: invalid})

    def test_polynomial_fit_uses_only_eligible_pairs_and_preserves_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            names = ("Drive", "Response", "Gate")
            rows = [(2, 11, 1), (0, 3, 1), (1, 6, 1), (2, 11, 1), (4, 999, 0),
                    (float("nan"), 100, 1), (3, 18, 1), (1, float("inf"), 1)]
            stamps = [(1000 + i, 0) for i in range(len(rows))]
            rich = session.add("curve.rph", sample_fixture(names, rows, stamps))
            repeated = session.add("repeated.rph", sample_fixture(names, [(1, i, 1) for i in range(len(rows))], stamps))
            view = {"name": "Fit comparison", "files": [rich["id"], repeated["id"]],
                    "x": "signal", "x_signal": "Drive", "signals": [{"name": "Response", "axis": "right"}],
                    "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1},
                    "include_statistics": True}
            baseline = session.data(view)
            result = session.data({**view, "fit_degree": 2})
            self.assertEqual(result["traces"], baseline["traces"])
            self.assertEqual(result["statistics"], baseline["statistics"])
            self.assertEqual(len(result["fits"]), 1)
            fit = result["fits"][0]
            self.assertEqual(fit["trace_uid"], baseline["traces"][0]["uid"])
            self.assertEqual(fit["count"], 5)
            self.assertAlmostEqual(fit["r_squared"], 1)
            self.assertEqual([fit["x"][0], fit["x"][-1]], [0, 3])
            self.assertAlmostEqual(fit["y"][0], 3)
            self.assertAlmostEqual(fit["y"][-1], 18)
            self.assertIn("repeated.rph", result["fit_warnings"][0])
            normal = {**view, "x": "elapsed"}
            self.assertEqual(session.data({**normal, "fit_degree": 2}), session.data(normal))
            self.assertEqual(session.sample_preview({**view, "fit_degree": 2}), session.sample_preview(view))
            self.assertEqual(b"".join(session.sample_download({**view, "fit_degree": 2})),
                             b"".join(session.sample_download(view)))
            self.assertAlmostEqual(session.data({**view, "fit_degree": 3})["fits"][0]["r_squared"], 1)
            session.save({**view, "fit_degree": 2})
            self.assertEqual(Session(folder).views["Fit comparison"]["fit_degree"], 2)
            for invalid in (True, "1", 4):
                with self.subTest(degree=invalid), self.assertRaises(ValueError):
                    validate_view({**view, "fit_degree": invalid})

    def test_polynomial_fit_preserves_small_changes_on_large_calculated_values(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("close-fit.rph", sample_fixture(
                ("Drive",), [(0,), (1,), (2,), (3,), (4,)],
                [(1000 + index, 0) for index in range(5)],
            ))
            view = {
                "files": [recording["id"]], "signals": [], "x": "signal", "x_signal": "Drive",
                "calculated_signals": [
                    {"name": "Large offset", "formula": "1000000000000 + Drive / 8192"},
                    {"name": "Negative offset", "formula": "-1000000000000 - Drive / 8192"},
                    {"name": "Constant", "formula": "1e308"},
                ],
            }
            for degree in (1, 2, 3):
                with self.subTest(degree=degree):
                    result = session.data({**view, "fit_degree": degree})
                    self.assertEqual(result["fit_warnings"], [])
                    for fit, sign in zip(result["fits"][:2], (1, -1), strict=True):
                        self.assertAlmostEqual(fit["r_squared"], 1.0, places=12)
                        self.assertEqual(fit["y"][0], sign * 1e12)
                        self.assertEqual(fit["y"][-1], sign * (1e12 + 4 / 8192))
                    constant = result["fits"][2]
                    self.assertIsNone(constant["r_squared"])
                    self.assertTrue(all(value == 1e308 for value in constant["y"]))

    def test_overlay_omits_nonfinite_pairs_without_shifting_samples(self):
        names = ("X tag", "Y tag", "Other Y")
        raw = sample_fixture(names, [
            (0.0, 1.25, 2.0), (float("nan"), 3.0, 4.0),
            (-0.0, float("inf"), 5.0), (2.0, 8.0, float("-inf")),
        ], [(1000, 0), (1001, 0), (1002, 0), (1010, 0)])
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            file = session.add("overlay.rph", raw)
            view = {"files": [file["id"]], "x": "signal", "x_signal": "X tag",
                    "signals": [{"name": "Y tag"}, {"name": "Other Y"}],
                    "include_statistics": True}
            data = session.data(view)
            expected_x = "[0.0, null, -0.0, null, 2.0]"
            self.assertEqual([json.dumps(t["x"], allow_nan=False) for t in data["traces"]], [expected_x] * 2)
            self.assertEqual([t["y"] for t in data["traces"]],
                             [[1.25, None, None, None, 8.0], [2.0, None, 5.0, None, None]])
            self.assertEqual([t["count"] for t in data["statistics"]], [2, 2])

    def test_guarded_view_save_checks_current_normalized_name(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            server, url = make_server(session)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def save(route, view):
                with urlopen(Request(url + route, data=json.dumps(view).encode(),
                                     headers={"Content-Type": "application/json"})) as response:
                    return json.load(response)

            original = {"name": "Heat review", "signals": [{"name": "Current1"}]}
            replacement = {"name": " Heat review ", "signals": [{"name": "Current2"}]}
            settings = Path(folder) / "views.json"
            try:
                Session(folder).save(original)
                self.assertNotIn("Heat review", session.views)
                before = settings.read_bytes()
                with self.assertRaises(HTTPError) as conflict:
                    save("save?replace=false", replacement)
                with conflict.exception as response:
                    self.assertEqual(response.code, 409)
                    self.assertEqual(json.load(response)["name"], "Heat review")
                self.assertEqual(settings.read_bytes(), before)

                fresh = save("save?replace=false", {"name": "Other heat", "signals": []})
                self.assertEqual(fresh["name"], "Other heat")
                confirmed = save("save", replacement)
                self.assertEqual(confirmed["signals"][0]["name"], "Current2")
                self.assertEqual(Session(folder).views,
                                 {"Heat review": validate_view(confirmed), "Other heat": validate_view(fresh)})
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_confirmed_view_replacement_preserves_an_intervening_save(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            writer = Session(folder)
            original = {"name": "Heat review", "signals": [{"name": "Current1"}]}
            intended = {"name": "Heat review", "signals": [{"name": "Current2"}]}
            writer.save(original)
            server, url = make_server(session)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def save(route):
                data = json.dumps(intended).encode()
                request = Request(url + route, data=data, headers={"Content-Type": "application/json"})
                with urlopen(request) as response:
                    return json.load(response)

            def current_conflict():
                with self.assertRaises(HTTPError) as conflict:
                    save("save?replace=false")
                with conflict.exception as response:
                    self.assertEqual(response.code, 409)
                    return json.load(response)

            try:
                approval = current_conflict().get("revision", "")
                writer.save({**original, "group": "Other window"})
                settings = Path(folder) / "views.json"
                before = settings.read_bytes()
                with self.assertRaises(HTTPError) as conflict:
                    save("save?" + urlencode({"expected_revision": approval}))
                with conflict.exception as response:
                    self.assertEqual(response.code, 400)
                    self.assertIn("changed in another window", json.load(response)["error"])
                self.assertEqual(settings.read_bytes(), before)

                latest = current_conflict()["revision"]
                self.assertNotEqual(latest, approval)
                saved = save("save?" + urlencode({"expected_revision": latest}))
                self.assertEqual(saved["signals"][0]["name"], "Current2")
                self.assertEqual(Session(folder).views["Heat review"], validate_view(saved))
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_saved_view_groups_roundtrip_and_preserve_name_identity(self):
        legacy = {"name": "Comparison", "signals": [{"name": "Current1"}]}
        self.assertEqual(validate_view(legacy).get("group"), "")
        grouped = {**legacy, "group": "  Heat comparison  "}
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            saved = session.save(grouped)
            self.assertEqual(saved["group"], "Heat comparison")
            self.assertEqual(Session(folder).views["Comparison"]["group"], "Heat comparison")
            session.save({**saved, "group": "Shift review"})
            self.assertEqual(list(session.views), ["Comparison"])
            self.assertEqual(session.views["Comparison"]["group"], "Shift review")
        for invalid in (None, [], "Wrong\nGroup", "x" * 61, "\ud800"):
            with self.subTest(group=invalid), self.assertRaises(ValueError):
                validate_view({**legacy, "group": invalid})

    def test_chart_layout_roundtrips_without_changing_plot_data(self):
        legacy = {"name": "Comparison", "signals": [{"name": "Current1"}, {"name": "Current2", "axis": "right"}]}
        stacked = {**legacy, "chart_layout": "stacked"}
        self.assertEqual(validate_view(legacy)["chart_layout"], "single")
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("generated.rph", fixture())
            saved = session.save(stacked)
            self.assertEqual(Session(folder).views["Comparison"]["chart_layout"], "stacked")
            self.assertEqual(saved["chart_layout"], "stacked")
            files = [recording["id"]]
            self.assertEqual(session.data({**stacked, "files": files}), session.data({**legacy, "files": files}))
        with self.assertRaises(ValueError):
            validate_view({**legacy, "chart_layout": "unknown"})

    def test_signal_display_text_preserves_plot_identity_and_statistics(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            record = session.add("generated.rph", fixture())
            request = {
                "files": [record["id"]],
                "x": "signal",
                "x_signal": "Current1",
                "signals": [{"name": "Current2"}],
                "calculated_signals": [{"name": "Ratio", "formula": "Current2 / Current1"}],
                "sample_filter": {"signal": "Current1", "operator": "gt", "threshold": 0},
                "include_statistics": True,
            }
            original = session.data(request)
            customized = session.data({
                **request,
                "signals": [{"name": "Current2", "label": " Phase <B> & C ", "unit": " kA "}],
                "calculated_signals": [
                    {"name": "Ratio", "formula": "Current2 / Current1", "label": "Phase <B> & C", "unit": "%"}
                ],
            })
            expected_labels = ["Phase <B> & C [kA]", "Phase <B> & C (calculated) [%]"]
            for trace, before, label in zip(customized["traces"], original["traces"], expected_labels, strict=True):
                self.assertEqual(trace, {**before, "name": f"generated.rph · {label}",
                                         "meta": {"signal": label, "recording": "generated.rph",
                                                  "recording_id": record["id"]}})
            for row, before, label in zip(customized["statistics"], original["statistics"], expected_labels, strict=True):
                self.assertEqual(row, {**before, "signal": label})
            self.assertNotEqual(customized["traces"][0]["uid"], customized["traces"][1]["uid"])
            self.assertEqual(customized["filter_matches"], original["filter_matches"])
            self.assertEqual(customized["missing"], original["missing"])

    def test_signal_display_text_roundtrips_and_old_views_keep_defaults(self):
        recorded = {"name": "Current2", "axis": "right", "color": "#123456", "unit": "µA"}
        calculated = {"name": "Delta", "formula": "Current2 - Current1", "axis": "left", "color": "#654321",
                      "label": "Phase difference"}
        view = {"name": "Signal display", "signals": [{**recorded, "label": "  "}],
                "calculated_signals": [{**calculated, "label": " Phase difference ", "unit": ""}]}
        with tempfile.TemporaryDirectory() as folder:
            saved = Session(folder).save(json.loads(json.dumps(view)))
            self.assertEqual(Session(folder).views["Signal display"], saved)
            self.assertEqual(saved["signals"], [recorded])
            self.assertEqual(saved["calculated_signals"], [calculated])
        for preset in STANDARD_VIEWS:
            self.assertEqual(validate_view(preset)["signals"], preset["signals"])

    def test_signal_display_fields_reject_invalid_types_and_lengths(self):
        for field, limit in (("label", 100), ("unit", 40)):
            for bad in (None, 5, {}, "\nmultiline\nlabel", "x" * (limit + 1)):
                for collection, signal in (
                    ("signals", {"name": "Current1"}),
                    ("calculated_signals", {"name": "Formula", "formula": "Current1"}),
                ):
                    with self.subTest(field=field, bad=bad, collection=collection), self.assertRaises(ValueError):
                        validate_view({"name": "Invalid", "signals": [], collection: [{**signal, field: bad}]})

    def test_calculated_signal_stays_aligned_and_respects_sample_filters(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("first.rph", fixture())
            second = session.add("second.rph", fixture(delta=100))
            missing = session.add("missing.rph", fixture(("Other", "Current2")))
            view = {
                "name": "Ratio view",
                "files": [first["id"], second["id"], missing["id"]],
                "x": "signal",
                "x_signal": "Current1",
                "signals": [],
                "calculated_signals": [{
                    "name": "Ratio",
                    "formula": 'signal("Current2") / Current1',
                    "axis": "right",
                    "color": "#112233",
                }],
            }
            result = session.data(view)
            self.assertEqual(len(result["traces"]), 2)
            first_trace, second_trace = result["traces"]
            self.assertEqual(first_trace["x"], [0, 1, None, 2])
            self.assertEqual(first_trace["y"], [None, 2, None, 1.5])
            self.assertEqual(first_trace["yaxis"], "y2")
            self.assertEqual(first_trace["line"]["color"], "#112233")
            self.assertEqual(first_trace["customdata"][1][1], 1 / 60)
            self.assertAlmostEqual(second_trace["y"][0], 1.01)
            self.assertIn("Current1", result["missing"][0])
            self.assertIn("missing.rph", result["missing"][0])

            rule = {"signal": "Current2", "operator": "gt", "threshold": 2}
            filtered = session.data({**view, "files": [first["id"]], "sample_filter": rule})
            self.assertEqual(filtered["traces"][0]["y"], [None, None, None, 1.5])
            session.save(view)
            self.assertEqual(Session(folder).views["Ratio view"]["calculated_signals"],
                             view["calculated_signals"])
            raw = session.data({**view, "files": [first["id"]],
                                "calculated_signals": [], "signals": [{"name": "Current2"}]})
            self.assertEqual(raw["traces"][0]["y"], [1, 2, None, 3])

    def test_calculated_signals_with_punctuation_and_nonfinite_values(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            raw = bytearray(fixture(("Current1", "Line / A")))
            row_start = 23 + sum(1 + len(name) for name in ("Current1", "Line / A")) + 4
            struct.pack_into("<f", raw, row_start + 10 + 6, float("inf"))
            record = session.add("values.rph", bytes(raw))
            view = {"files": [record["id"]], "signals": [], "calculated_signals": [
                {"name": "Adjusted", "formula": '1 / signal("Line / A") - (-Current1 + 2)'},
                {"name": "Baseline", "formula": "1 + 2 * 3"},
                {"name": "Nested division", "formula": "1 / (1 / (Current1 - 1))"},
            ]}
            result = session.data(view)
            self.assertEqual([t["y"] for t in result["traces"]],
                             [[-1, None, None, 1 / 3], [7, 7, None, 7], [-1, None, None, 1]])

    def test_calculated_signal_validation_rejects_unsupported_expressions(self):
        invalid = ("Current1.real", "sin(Current1)", "Current1 ** 2", "signal(Current1)",
                   "signal('')", "Current1 +", "True", "1e400", "1" * 257)
        view = {**STANDARD_VIEWS[0], "calculated_signals": []}
        for formula in invalid:
            with self.subTest(formula=formula), self.assertRaises(ValueError):
                validate_view({**view, "calculated_signals": [{"name": "Value", "formula": formula}]})
        with self.assertRaises(ValueError):
            validate_view({**view, "calculated_signals": [
                {"name": "Same", "formula": "Current1"},
                {"name": " Same ", "formula": "Current2"},
            ]})

    def test_statistics_follow_filtered_traces_by_recording_and_signal(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("first.rph", fixture())
            second = session.add("second.rph", fixture(delta=100))
            view = {
                "files": [first["id"], second["id"]],
                "signals": [{"name": "Current2"}],
                "calculated_signals": [{"name": "Ratio", "formula": "Current2 / Current1"}],
                "sample_filter": {"signal": "Current1", "operator": "gt", "threshold": 0},
            }

            self.assertNotIn("statistics", session.data(view))
            result = session.data({**view, "include_statistics": True})
            rows = result.get("statistics", [])
            self.assertEqual([(row["recording"], row["signal"]) for row in rows], [
                ("first.rph", "Current2"), ("first.rph", "Ratio (calculated)"),
                ("second.rph", "Current2"), ("second.rph", "Ratio (calculated)"),
            ])
            first_raw, first_calculated, second_raw, _ = rows
            self.assertEqual(first_raw["count"], 2)
            self.assertEqual((first_raw["min"], first_raw["max"], first_raw["final"]), (2, 3, 3))
            self.assertAlmostEqual(first_raw["mean"], 2.5)
            self.assertAlmostEqual(first_raw["stddev"], 0.5)
            self.assertEqual(first_calculated["count"], 2)
            self.assertEqual(first_calculated["final"], 1.5)
            self.assertAlmostEqual(first_calculated["mean"], 1.75)
            self.assertAlmostEqual(first_calculated["stddev"], 0.25)
            self.assertEqual(second_raw["count"], 3)
            self.assertAlmostEqual(second_raw["mean"], 102)
            self.assertAlmostEqual(second_raw["stddev"], (2 / 3) ** 0.5)

    def test_historical_report_applies_utc_dates_before_sample_budget(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("first.rph", sample_fixture(
                ("Power",), [(1,), (2,), (3,)], [(1000 + i, 0) for i in range(3)]))
            second = session.add("second.rph", sample_fixture(
                ("Power",), [(4,), (5,), (6,)], [(87400 + i, 0) for i in range(3)]))
            view = {"files": [first["id"], second["id"]], "signals": [{"name": "Power"}]}
            with patch("graph_viewer.MAX_SAMPLE_POINTS", 3):
                report = session.historical_report({**view, "from_date": "1970-01-02", "through_date": "1970-01-02"})
                self.assertEqual(report["periods"], [{
                    "period": "1970-01-02", "recordings": 1, "contributing_recordings": 1,
                    "samples": 3, "min": 4, "mean": 5, "max": 6,
                }])
                with self.assertRaisesRegex(ValueError, "exceeds 5 million"):
                    session.historical_report(view)
                with self.assertRaisesRegex(ValueError, "exceeds 5 million"):
                    session.data(view)

    def test_historical_report_uses_recording_start_utc_and_finite_weighted_samples(self):
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)

            def recording(name, month, day, hour, minute, second, rows, names=("A", "Gate", "XAxis")):
                year = 2026 if month == 12 else 2027
                start = int(datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc).timestamp())
                stamps = [(start + i, 250) for i in range(len(rows))]
                return session.add(name, sample_fixture(names, rows, stamps))["id"]

            across_midnight = recording("late.rph", 12, 31, 23, 59, 59,
                                        [[2, 1, 1], [4, 1, 3], [10, 0, 4]])
            earlier = recording("early.rph", 12, 31, 12, 0, 0, [[8, 1, 5]])
            ineligible = recording("ineligible.rph", 1, 1, 1, 0, 0, [[10, 1, np.nan], [12, 0, 3]])
            later = recording("later.rph", 1, 3, 1, 0, 0, [[20, 1, 1]])
            missing = recording("missing.rph", 1, 3, 2, 0, 0, [[30, 1, 1]], ("B", "Gate", "XAxis"))
            query = {
                "files": [later, earlier, ineligible, across_midnight, missing, earlier],
                "group_by": "day", "signals": [{"name": "A", "label": "Drive", "unit": "A"}],
                "x": "signal", "x_signal": "XAxis",
                "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1},
            }
            report = session.historical_report(query)
            self.assertEqual(report["signal"], "Drive [A]")
            self.assertEqual(report["missing"], ["missing.rph: A"])
            dec, empty, jan = report["periods"]
            self.assertEqual(dec, {
                "period": "2026-12-31", "recordings": 2, "contributing_recordings": 2,
                "samples": 3, "min": 2, "mean": 14 / 3, "max": 8,
            })
            self.assertEqual(empty, {
                "period": "2027-01-01", "recordings": 1, "contributing_recordings": 0,
                "samples": 0, "min": None, "mean": None, "max": None,
            })
            self.assertEqual(jan, {
                "period": "2027-01-03", "recordings": 2, "contributing_recordings": 1,
                "samples": 1, "min": 20, "mean": 20, "max": 20,
            })

            monthly = session.historical_report({
                **query, "group_by": "month", "signals": [],
                "calculated_signals": [{"name": "Double A", "formula": "A * 2"}],
            })
            self.assertEqual(monthly["signal"], "Double A (calculated)")
            self.assertEqual(monthly["periods"][0], {**dec, "period": "2026-12", "min": 4, "mean": 28 / 3, "max": 16})
            self.assertEqual(monthly["periods"][1], {**jan, "period": "2027-01", "recordings": 3,
                                                     "min": 40, "mean": 40, "max": 40})
            same_day = session.historical_report({**query, "from_date": "2026-12-31", "through_date": "2026-12-31"})
            self.assertEqual(same_day["periods"], [dec])
            self.assertEqual(same_day["missing"], [])
            after = session.historical_report({**query, "from_date": "2027-01-04"})
            self.assertEqual(after["periods"], [])
            for invalid in ({"group_by": "week"}, {"from_date": "2026-02-30"},
                            {"from_date": "2027-01-04", "through_date": "2027-01-03"},
                            {"signals": []}, {"signals": [{"name": "A"}, {"name": "B"}]}):
                with self.assertRaises(ValueError):
                    session.historical_report({**query, **invalid})

    def test_heat_summary_preserves_recording_bounds_and_uses_eligible_statistics(self):
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)
            first = session.add("heat-one.rph", sample_fixture(
                ("A", "Gate", "XAxis"),
                [[10, 1, 1], [20, 1, np.nan], [30, 1, 3], [100, 0, 4]],
                [(1000, 250), (1001, 250), (1010, 250), (1015, 750)]))
            other = session.add("heat-two.rph", fixture(("A", "Gate", "XAxis"), delta=100))
            query = {
                "files": [first["id"]],
                "signals": [{"name": "A", "label": "Drive", "unit": "A"}],
                "calculated_signals": [{"name": "Double A", "formula": "A * 2"}],
                "x": "signal", "x_signal": "XAxis",
                "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1},
            }
            report = session.heat_summary(query)
            self.assertEqual(report["recording"], {
                "name": "heat-one.rph", "start_utc": "1970-01-01T00:16:40.250+00:00",
                "end_utc": "1970-01-01T00:16:55.750+00:00", "duration_seconds": 15.5,
                "samples": 4, "gaps": 2,
            })
            self.assertEqual(report["filter_matches"], 3)
            self.assertEqual(report["eligible_samples"], 2)
            self.assertEqual(report["statistics"], session.data({
                **query, "include_statistics": True,
            })["statistics"])
            self.assertEqual([row["mean"] for row in report["statistics"]], [20, 40])
            self.assertEqual(report["missing"], [])

            no_matches = session.heat_summary({**query, "sample_filter": {
                "signal": "Gate", "operator": "gt", "threshold": 2,
            }})
            self.assertEqual(no_matches["recording"], report["recording"])
            self.assertEqual(no_matches["eligible_samples"], 0)
            self.assertEqual(no_matches["filter_matches"], 0)
            self.assertEqual(no_matches["statistics"], [])
            missing_filter = session.heat_summary({**query, "sample_filter": {
                "signal": "Missing", "operator": "ge", "threshold": 0,
            }})
            self.assertEqual(missing_filter["recording"], report["recording"])
            self.assertEqual(missing_filter["filter_matches"], None)
            self.assertEqual(missing_filter["eligible_samples"], 0)
            self.assertEqual(missing_filter["missing"], ["heat-one.rph: filter signal Missing"])
            # An operator can review the recording itself with no selected Y traces.
            overview = session.heat_summary({"files": [other["id"]], "signals": []})
            self.assertEqual(overview["recording"]["name"], "heat-two.rph")
            self.assertEqual(overview["filter_matches"], 3)
            self.assertEqual(overview["eligible_samples"], 3)
            self.assertEqual(overview["statistics"], [])
            with self.assertRaisesRegex(ValueError, "one recording"):
                session.heat_summary({**query, "files": [first["id"], other["id"]]})
            with self.assertRaisesRegex(ValueError, "one recording"):
                session.heat_summary({**query, "files": []})

    def test_statistics_preserve_recorded_order_and_skip_invalid_xy_samples(self):
        raw = bytearray(fixture(("Drive", "Response")))
        start = 23 + sum(1 + len(name) for name in ("Drive", "Response")) + 4
        for row, (x, y) in enumerate(((9, 8), (float("nan"), 100), (1, 4))):
            struct.pack_into("<ff", raw, start + row * 10 + 2, x, y)
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("drive.rph", bytes(raw))
            view = {
                "files": [recording["id"]], "x": "signal", "x_signal": "Drive",
                "signals": [{"name": "Response"}], "include_statistics": True,
                "calculated_signals": [{"name": "Undefined", "formula": "1 / 0"}],
            }
            rows = session.data(view).get("statistics", [])
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["count"], 2)
            self.assertEqual(rows[0]["min"], 4)
            self.assertEqual(rows[0]["max"], 8)
            self.assertEqual(rows[0]["final"], 4)
            self.assertEqual(rows[1]["count"], 0)
            self.assertTrue(all(rows[1][key] is None for key in ("min", "max", "mean", "stddev", "final")))

    def test_correlation_uses_same_recording_pairwise_and_filtered_samples(self):
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)
            records = [
                [1, 12, 5, 1, 1], [2, 8, 5, 1, 2], [3, 4, 5, 1, 3],
                [4, np.nan, 5, 1, 4], [5, 99, 5, 0, 5], [6, 99, 5, 1, np.nan],
            ]
            first = session.add("heat-one.rph", sample_fixture(
                ("A", "B", "C", "Mask", "XAxis"), records,
                [(1000, 0), (1001, 0), (1002, 0), (1006, 50), (1007, 0), (1008, 0)]))
            second = session.add("heat-two.rph", sample_fixture(
                ("A", "B", "Mask", "XAxis"), [[11, 11, 1, 1], [12, 22, 1, 2], [13, 33, 1, 3]],
                [(2000, 0), (2001, 0), (2002, 0)]))
            request = {
                "files": [first["id"]],
                "signals": [{"name": "A", "label": "Drive", "unit": "A"}, {"name": "B"}, {"name": "C"}],
                "calculated_signals": [{"name": "Scaled", "formula": "A * 1e307"}],
                "x": "signal", "x_signal": "XAxis",
                "sample_filter": {"signal": "Mask", "operator": "ge", "threshold": 1},
            }
            matrix = session.correlation(request)
            self.assertEqual(matrix["labels"], ["Drive [A]", "B", "C", "Scaled (calculated)"])
            self.assertEqual(matrix["recording"], "heat-one.rph")
            self.assertEqual(matrix["cells"][0][0], {"count": 4, "r": 1})
            self.assertEqual(matrix["cells"][0][1], matrix["cells"][1][0])
            self.assertEqual(matrix["cells"][0][1]["count"], 3)
            self.assertAlmostEqual(matrix["cells"][0][1]["r"], -1)
            self.assertEqual(matrix["cells"][0][2], {"count": 4, "r": None})
            self.assertEqual(matrix["cells"][1][3]["count"], 3)
            self.assertAlmostEqual(matrix["cells"][1][3]["r"], -1)
            self.assertEqual(matrix["missing"], [])

            other = session.correlation({**request, "files": [second["id"]]})
            self.assertEqual(other["recording"], "heat-two.rph")
            self.assertAlmostEqual(other["cells"][0][1]["r"], 1)
            self.assertEqual(other["cells"][2][0], {"count": 0, "r": None})
            self.assertEqual(other["missing"], ["heat-two.rph: C"])
            fewer = session.correlation({**request, "sample_filter": {
                "signal": "XAxis", "operator": "ge", "threshold": 3,
            }})
            self.assertEqual(fewer["cells"][0][0], {"count": 3, "r": 1})
            self.assertEqual(fewer["cells"][0][1], {"count": 2, "r": None})
            empty = session.correlation({**request, "sample_filter": {
                "signal": "Mask", "operator": "gt", "threshold": 2,
            }})
            self.assertEqual(empty["cells"][0][0], {"count": 0, "r": None})

            with self.assertRaises(ValueError):
                session.correlation({**request, "files": [first["id"], second["id"]]})
            with self.assertRaises(ValueError):
                session.correlation({**request, "signals": [{"name": str(i)} for i in range(12)]})

    def test_statistics_are_finite_for_large_calculated_values(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("first.rph", fixture())
            view = {
                "files": [recording["id"]], "signals": [], "include_statistics": True,
                "calculated_signals": [
                    {"name": "Large range", "formula": "(Current1 - 1) * 1e308"},
                    {"name": "Large constant", "formula": "1e308"},
                    {"name": "Mixed magnitudes", "formula": "1 + 1e16 * (1 - Current1)"},
                ],
            }
            result = session.data(view)
            self.assertEqual(len(result.get("statistics", [])), 3)
            varying, constant, mixed = result["statistics"]
            json.dumps(result, allow_nan=False)
            self.assertEqual((varying["min"], varying["max"], varying["mean"]), (-1e308, 1e308, 0))
            self.assertAlmostEqual(varying["stddev"] / 1e308, (2 / 3) ** 0.5)
            self.assertEqual((constant["mean"], constant["stddev"]), (1e308, 0))
            self.assertAlmostEqual(mixed["mean"], 1 / 3)

    def test_statistics_keep_tiny_residual_after_overflow_and_cancellation(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("extreme-cancellation.rph", sample_fixture(
                ("Big", "Small"), [(1, 0), (1, 0), (0, 1), (-1, 0), (-1, 0)],
                [(1000 + index, 0) for index in range(5)],
            ))
            view = {"files": [recording["id"]], "signals": [], "include_statistics": True,
                    "calculated_signals": [
                        {"name": "Residual", "formula": "Big * 1e308 + Small * 1e-100"},
                    ]}
            for result in (session.data(view), session.heat_summary(view)):
                (stats,) = result["statistics"]
                self.assertEqual(stats["count"], 5)
                self.assertEqual(stats["mean"], 1e-100 / 5)
            heatmap = session.heatmap({**view, "bins": 1})
            self.assertEqual(heatmap["rows"][0]["means"], [1e-100 / 5])

    def test_statistics_preserve_small_changes_on_large_calculated_values(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("close-values.rph", sample_fixture(
                ("Current1",), [(0,), (0,), (1,)], [(1000, 0), (1001, 0), (1002, 0)],
            ))
            view = {
                "files": [recording["id"]], "signals": [], "include_statistics": True,
                "calculated_signals": [
                    {"name": "Large offset", "formula": "1000000000000 + Current1 / 8192"},
                ],
            }
            expected = (2 ** 0.5) / (3 * 8192)
            for result in (session.data(view), session.heat_summary(view)):
                (stats,) = result["statistics"]
                self.assertEqual(stats["count"], 3)
                self.assertEqual(stats["max"] - stats["min"], 1 / 8192)
                self.assertAlmostEqual(stats["stddev"] / expected, 1.0, places=12)

    def test_histogram_uses_shared_bins_and_the_chart_sample_rules(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            tags = ("Drive", "Response", "Gate")
            first = session.add("first.rph", sample_fixture(tags, [
                (0, 0, 1), (1, 1, 1), (float("nan"), 100, 1), (2, 100, 0), (2, 2, 1),
            ], [(990, 0), (991, 0), (992, 0), (993, 0), (999, 0)]))
            second = session.add("second.rph", sample_fixture(tags, [
                (0, 2, 1), (1, 4, 1), (2, float("nan"), 1),
            ], [(1000, 0), (1001, 0), (1002, 0)]))
            view = {
                "files": [first["id"], second["id"]], "x": "signal", "x_signal": "Drive", "signals": [],
                "calculated_signals": [{"name": "Scaled", "formula": "2 * Response", "unit": "V"}],
                "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1},
                "bins": 2,
            }

            chart = session.data({**view, "include_statistics": True})
            result = session.histogram(view)
            self.assertEqual(result["signal"], "Scaled (calculated) [V]")
            self.assertEqual(result["edges"], [0, 4, 8])
            self.assertEqual([row["recording_id"] for row in result["series"]], view["files"])
            self.assertEqual([row["recording_id"] for row in chart["statistics"]], view["files"])
            self.assertEqual(result["missing"], [])
            self.assertEqual([row["recording"] for row in result["series"]], ["first.rph", "second.rph"])
            self.assertEqual([row["counts"] for row in result["series"]], [[2, 1], [0, 2]])
            self.assertEqual([sum(row["counts"]) for row in result["series"]],
                             [row["count"] for row in chart["statistics"]])

    def test_histogram_handles_constant_empty_and_extreme_calculated_values(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("values.rph", fixture())
            view = {"files": [recording["id"]], "bins": 2, "signals": []}

            def distribution(formula):
                return session.histogram({**view, "calculated_signals": [{"name": "Value", "formula": formula}]})

            constant = distribution("1e308")
            self.assertEqual(constant["edges"], [1e308, 1e308])
            self.assertEqual(constant["series"][0]["counts"], [3])
            empty = distribution("1 / 0")
            self.assertEqual(empty["edges"], [])
            self.assertEqual(empty["series"], [])
            extreme = distribution("(Current1 - 1) * 1e308")
            self.assertEqual(extreme["edges"], [-1e308, 0, 1e308])
            self.assertEqual(extreme["series"][0]["counts"], [1, 2])
            json.dumps(extreme, allow_nan=False)
            for invalid in (0, 51, True, 2.5, "2"):
                with self.subTest(bins=invalid), self.assertRaisesRegex(ValueError, "bins"):
                    session.histogram({**view, "signals": [{"name": "Current1"}], "bins": invalid})
            with self.assertRaisesRegex(ValueError, "one signal"):
                session.histogram({**view, "signals": [{"name": "Current1"}, {"name": "Current2"}]})

    def test_heat_aggregate_mean_is_independent_of_recording_order(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("first42.rph", sample_fixture(("Power",), [(1e16,), (1,)], [(1000, 0), (1001, 0)]))
            second = session.add("second42.rph", sample_fixture(("Power",), [(-1e16,)], [(1002, 0)]))
            for files in ([first, second], [second, first]):
                result = session.heat_aggregates({"files": [file["id"] for file in files],
                                                 "variables": [{"name": "Power"}]})
                self.assertEqual(result["heats"], [42])
                self.assertEqual(result["series"][0]["counts"], [3])
                self.assertEqual(result["series"][0]["values"], [1 / 3])

    def test_heat_aggregates_group_rows_and_duplicate_recordings(self):
        columns = ("HeatNumber0LSW", "AvgSF", "Power", "Current", "Energy")
        stamps = [(1000, 0), (1001, 0), (1002, 0), (1003, 0)]
        rows = [(41, 2, 30, 5, 9), (41, 4, 10, 2, 6),
                (42, float("nan"), 40, 4, 8), (0, 100, 1, 99, 110)]
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("wrong-number-999.rph", sample_fixture(columns, rows, stamps))
            later = session.add("fallback41.rph", sample_fixture(columns[1:],
                                [(6, 20, 15, 4), (float('nan'), float('nan'), float('nan'), 3)],
                                [(2000, 0), (2001, 0)]))
            req = {"files": [later["id"], first["id"]],
                   "variables": [{"name": "AvgSF"}, {"name": "Power", "method": "min"},
                                 {"name": "Current", "method": "max"}, {"name": "Energy", "method": "final"}]}
            result = session.heat_aggregates(req)
            self.assertEqual(result["heats"], [41, 42])
            by_name = {row["name"]: row for row in result["series"]}
            self.assertEqual(by_name["AvgSF"]["values"], [4, None])
            self.assertEqual(by_name["AvgSF"]["counts"], [3, 0])
            self.assertEqual(by_name["Power"]["values"], [10, 40])
            self.assertEqual(by_name["Current"]["values"], [15, 4])
            self.assertEqual(by_name["Energy"]["values"], [3, 8])
            self.assertTrue(any("without a valid heat number" in text for text in result["missing"]))
            with self.assertRaises(ValueError):
                session.heat_aggregates({**req, "variables": [{"name": "AvgSF", "method": "sum"}]})

    def test_heat_aggregate_filename_fallback_uses_whole_number(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            oversized = session.add("capture-100000000042.rph", sample_fixture(
                ("Power",), [(100,)], [(1000, 0)]))
            upper_limit = session.add("capture-2147483647.rph", sample_fixture(
                ("Power",), [(200,)], [(1001, 0)]))
            padded = session.add("capture-00042.rph", sample_fixture(
                ("Power",), [(300,)], [(1002, 0)]))
            result = session.heat_aggregates({"files": [oversized["id"], upper_limit["id"], padded["id"]],
                                              "variables": [{"name": "Power"}]})
            self.assertEqual(result["heats"], [42, 2147483647])
            self.assertEqual(result["series"][0]["values"], [300, 200])
            self.assertEqual(result["series"][0]["counts"], [1, 1])
            self.assertEqual(result["missing"], ["capture-100000000042.rph: heat number unavailable."])

    def test_heat_aggregate_final_reports_conflicting_latest_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            names = ("Power",)
            first = session.add("first42.rph", sample_fixture(names, [(10,), (20,)], [(1000, 0), (1001, 0)]))
            same = session.add("same42.rph", sample_fixture(names, [(20,)], [(1001, 0)]))
            conflict = session.add("conflict42.rph", sample_fixture(names, [(30,)], [(1001, 0)]))
            later = session.add("later42.rph", sample_fixture(names, [(40,)], [(1002, 0)]))
            def aggregate(*files):
                return session.heat_aggregates({"files": [file["id"] for file in files],
                                                "variables": [{"name": "Power", "method": "final"}]})
            agreed = aggregate(first, same)
            self.assertEqual(agreed["series"][0]["values"], [20])
            self.assertEqual(agreed["missing"], [])
            for files in ((first, same, conflict), (conflict, same, first)):
                ambiguous = aggregate(*files)
                self.assertEqual(ambiguous["series"][0]["values"], [None])
                self.assertEqual(ambiguous["series"][0]["counts"], [4])
                self.assertEqual(ambiguous["missing"], [
                    "Heat 42 · Power: conflicting values at 1970-01-01T00:16:41.000+00:00.",
                ])
                resolved = aggregate(later, *files)
                self.assertEqual(resolved["series"][0]["values"], [40])
                self.assertEqual(resolved["missing"], [])

    def test_heat_aggregates_use_alternate_tag_for_invalid_primary_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("fallback999.rph", sample_fixture(
                ("HeatNo", "HeatNumber0LSW", "Power"),
                [(41, 51, 10), (0, 42, 20), (float("nan"), 43, 30), (0, 0, 40)],
                [(1000 + index, 0) for index in range(4)]))
            result = session.heat_aggregates({"files": [recording["id"]],
                                             "variables": [{"name": "Power"}]})
            self.assertEqual(result["heats"], [41, 42, 43])
            self.assertEqual(result["series"][0]["values"], [10, 20, 30])
            self.assertEqual(result["series"][0]["counts"], [1, 1, 1])
            self.assertEqual(result["missing"], [
                "fallback999.rph: skipped 1 rows without a valid heat number.",
            ])

    def test_recording_checks_find_phase_events_and_local_metrics(self):
        names = ("Current1", "Current2", "Current3", "ChargeNumber", "ChrgMWH", "OperKwhPerTon")
        rows = [(2, 30, 31, 1, 3, 100), (1, 25, 30, 1, 6, 105),
                (21, 2, 30, 2, 4, 110), (0, 0, 0, 2, 8, 108)]
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            rec = session.add("generated.rph", sample_fixture(names, rows, [(1000, 0), (1001, 0), (1015, 0), (1016, 0)]))
            result = session.recording_checks({"id": rec["id"]})
            self.assertEqual(result["event_count"], 2)
            self.assertEqual([(row["samples"], row["phases"]) for row in result["events"]],
                             [(2, ["1"]), (1, ["2"])])
            self.assertEqual(result["first_charge_mwh"], 6)
            self.assertEqual(result["px3_kwh_per_ton"], 110)
            self.assertEqual(session.recording_checks({"id": rec["id"], "high": 40})["event_count"], 0)
            with self.assertRaises(ValueError):
                session.recording_checks({"id": rec["id"], "low": 20, "high": 3})

    def test_first_charge_energy_uses_alternate_tag_only_when_primary_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("generated-charge.rph", sample_fixture(
                ("ChargeNumber", "ChargeNumb", "ChrgMWH"),
                [(float("nan"), 1, 6.5), (1, 2, 5), (0, 1, 99), (float("nan"), 2, 100)],
                [(1000 + index, 0) for index in range(4)],
            ))
            checks = session.recording_checks({"id": recording["id"]})
            self.assertEqual(checks["first_charge_mwh"], 6.5)

    def test_recording_checks_compare_full_precision_thresholds(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("threshold.rph", sample_fixture(
                ("Current1", "Current2", "Current3"),
                [(2, 20, 20), (3, 25, 25)], [(1000, 0), (1001, 0)],
            ))
            request = {"id": recording["id"]}
            self.assertEqual(session.recording_checks(request)["events"][0]["samples"], 1)
            self.assertEqual(session.recording_checks({**request, "high": 20.0000001})["event_count"], 0)
            self.assertEqual(session.recording_checks({**request, "low": 3.0000001})["events"][0]["samples"], 2)

    def test_three_signal_scatter_preserves_finite_filtered_triplets(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            tags = ("Drive", "Response", "Heat", "Gate")
            first = session.add("first.rph", sample_fixture(tags, [
                (2, 10, 100, 1), (2, 30, 300, 1), (3, 90, 900, 0),
                (1, 20, float("nan"), 1), (2, float("inf"), 400, 1), (float("nan"), 50, 500, 1),
            ], [(1000 + i, 250) for i in range(6)]))
            second = session.add("second.rph", sample_fixture(tags, [(1, 20, 200, 1)], [(2000, 0)]))
            missing = session.add("missing.rph", sample_fixture(
                ("Drive", "Response", "Gate"), [(1, 10, 1)], [(3000, 0)]))
            view = {"files": [first["id"], second["id"], missing["id"]],
                    "x_signal": "Drive", "y_signal": "Response", "third_signal": "Heat",
                    "sample_filter": {"signal": "Gate", "operator": "ge", "threshold": 1}}

            result = session.three_signal_scatter(view)
            a, b = result["series"]
            self.assertEqual([a["recording_id"], b["recording_id"]], view["files"][:2])
            self.assertEqual((a["recording"], b["recording"]), ("first.rph", "second.rph"))
            self.assertEqual(list(zip(a["x"], a["y"], a["third"])), [(2, 10, 100), (2, 30, 300)])
            self.assertEqual(list(zip(b["x"], b["y"], b["third"])), [(1, 20, 200)])
            self.assertEqual(a["samples"], [1, 2])
            self.assertEqual(a["utc"], ["1970-01-01T00:16:40.250+00:00", "1970-01-01T00:16:41.250+00:00"])
            self.assertEqual(result["missing"], ["missing.rph: Heat"])
            for invalid in (None, "", "Drive"):
                with self.subTest(third=invalid), self.assertRaisesRegex(ValueError, "three different recorded signals"):
                    session.three_signal_scatter({**view, "third_signal": invalid})

    def test_three_signal_scatter_bounds_eligible_points_without_reducing_them(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            count = 25_001
            recording = session.add("large.rph", sample_fixture(
                ("X", "Y", "Third"), [(i, 2, 3) for i in range(count)], [(1000 + i, 0) for i in range(count)]))
            view = {"files": [recording["id"]], "x_signal": "X", "y_signal": "Y", "third_signal": "Third"}
            with self.assertRaisesRegex(ValueError, "25,000"):
                session.three_signal_scatter(view)
            result = session.three_signal_scatter({**view, "sample_filter": {"signal": "X", "operator": "gt", "threshold": 24_998}})
            self.assertEqual(result["series"][0]["x"], [24_999, 25_000])
            self.assertEqual(result["series"][0]["samples"], [25_000, 25_001])

    def test_four_y_axes_route_recorded_and_calculated_signals_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("four-axes.rph", fixture(("A", "B", "C", "D")))
            view = {
                "name": "Four axes",
                "files": [recording["id"]],
                "signals": [{"name": "A"}, {"name": "B", "axis": "right"},
                            {"name": "C", "axis": "left2"}],
                "calculated_signals": [{"name": "Derived", "formula": "D * 10", "axis": "right2"}],
                "axes": {"left2": {"min": 0, "max": 8, "tick": 2}, "right2": {"tick": 5}},
            }
            result = session.data(view)
            self.assertEqual([trace["yaxis"] for trace in result["traces"]], ["y", "y2", "y3", "y4"])
            self.assertEqual([trace["y"] for trace in result["traces"]], [
                [0, 1, None, 2], [1, 2, None, 3], [2, 3, None, 4], [30, 40, None, 50],
            ])
            saved = session.save(view)
            self.assertEqual(Session(folder).views["Four axes"], saved)
            self.assertEqual(saved["signals"][2]["axis"], "left2")
            self.assertEqual(saved["calculated_signals"][0]["axis"], "right2")
            self.assertEqual(saved["axes"], view["axes"])

    def test_manual_axis_settings_roundtrip_without_changing_plot_data(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            recording = session.add("first.rph", fixture())
            view = {
                "name": "Manual scales",
                "files": [recording["id"]],
                "signals": [{"name": "Current2", "axis": "right"}],
                "axes": {
                    "x": {"min": -0.1, "max": 0.2, "tick": 0.05},
                    "left": {"min": -10, "max": 10},
                    "right": {"tick": 0.25},
                },
                "include_statistics": True,
            }
            session.save(view)
            self.assertEqual(Session(folder).views["Manual scales"].get("axes"), view["axes"])
            automatic = {**view, "axes": {}}
            self.assertEqual(session.data(view), session.data(automatic))
            self.assertEqual(validate_view(STANDARD_VIEWS[0]).get("axes"), {})

    def test_utc_axis_preserves_epoch_millisecond_bounds_and_second_spacing(self):
        limits = {"min": 1_000_250, "max": 1_010_250, "tick": 0.25}
        view = {**STANDARD_VIEWS[0], "x": "clock", "axes": {"x": limits}}
        self.assertEqual(validate_view(view).get("axes"), {"x": limits})

    def test_invalid_manual_axis_settings_are_rejected(self):
        for axes in ([], {"z": {}}, {"x": {"start": 1}}, {"x": {"min": 0}},
                     {"x": {"min": 1, "max": 1}}, {"x": {"min": 2, "max": 1}},
                     {"x": {"min": 10**30, "max": 10**30 + 1}},
                     {"left": {"min": -1e308, "max": 1e308}}, {"left": {"tick": 0}},
                     {"right": {"tick": float("nan")}}, {"right": {"tick": True}},
                     {"right": {"tick": 10**400}}):
            with self.subTest(axes=axes), self.assertRaises(ValueError):
                validate_view({**STANDARD_VIEWS[0], "axes": axes})
        for limits in ({"min": 0.5, "max": 2}, {"tick": 0.0001},
                       {"min": 0, "max": 253_402_300_800_000}, {"tick": 1e306}):
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                validate_view({**STANDARD_VIEWS[0], "x": "clock", "axes": {"x": limits}})

    def test_missing_signal_and_view_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session(d);a=s.add('first.rph',fixture())
            v=copy.deepcopy(STANDARD_VIEWS[1]);v['name']='Sergio / phase comparison';s.save(v)
            self.assertEqual(Session(d).views[v['name']]['signals'],v['signals'])
            second=Session(d)
            s.save({**v,'name':'First window'})
            second.save({**v,'name':'Second window'})
            self.assertIn('First window',Session(d).views)
            result=s.data({**v,'files':[a['id']]});self.assertEqual(len(result['missing']),2)
            self.assertEqual(len(result['traces']),2)
            self.assertEqual(list(Path(d).glob('*.tmp')),[])
            (Path(d)/'views.json').write_text('broken')
            broken=Session(d)
            with self.assertRaises(ValueError):broken.save(v)
            self.assertEqual((Path(d)/'views.json').read_text(),'broken')

    def test_http_routes_and_origin(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session(d);server,url=make_server(s);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with urlopen(url) as r:
                    self.assertEqual(r.headers["Cache-Control"], "no-store")
                    page = r.read()
                    self.assertIn(b'Overlay files', page)
                    self.assertEqual(page.count(b'integrity="sha384-'), 2)
                with urlopen(url+'cursor_tools.js') as r:self.assertIn(b'PinStore',r.read())
                meta = upload_recording(url, "test.rph", fixture())
                with self.assertRaises(UploadRejected):
                    upload_recording(url, "incomplete.rph", fixture()[:-1])
                with self.assertRaises(HTTPError) as blocked:
                    urlopen(Request(url + "upload", data=b""))
                self.assertEqual(blocked.exception.code, 400)
                with urlopen(url+'state') as r:state=json.load(r)
                self.assertEqual(len(state['presets']),5);self.assertEqual(state['files'][0]['id'],meta['id'])
                with self.assertRaises(HTTPError):urlopen(Request(url+'state',headers={'Origin':'https://example.org'}))
                with self.assertRaises(HTTPError):urlopen(url.replace(url.split('/')[-2],'wrong'))
            finally:server.shutdown();server.server_close();thread.join()

    def test_configured_folder_loads_fresh_top_level_matches_and_keeps_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "Recordings Test"
            folder.mkdir()
            (folder / "nested").mkdir()
            settings = root / "settings"

            def recording(name, day, hour, raw):
                path = folder / name
                path.write_bytes(raw)
                modified = datetime(2026, 11, day, hour).timestamp()
                os.utime(path, (modified, modified))

            recording("older.rph", 1, 23, fixture(delta=1))
            recording("first.RPH", 2, 0, fixture(delta=2))
            recording("last.rph", 3, 23, fixture(delta=3))
            recording("invalid.rph", 2, 12, b"invalid")
            recording("nested/ignore.rph", 2, 12, fixture(delta=4))
            recording("ignore.csv", 2, 12, b"example")
            session = Session(settings)
            self.assertEqual(session.recording_folder(), "")
            if os.name == "nt":
                unc = r"\\example.invalid\recordings"
                self.assertEqual(session.save_recording_folder(unc), str(Path(unc)))
                with self.assertRaisesRegex(ValueError, "ordinary Windows folder"):
                    session.save_recording_folder(r"\\.\C:\recordings")
            session.save_recording_folder(str(folder))

            reopened = Session(settings)
            self.assertEqual(reopened.recording_folder(), str(folder))
            self.assertFalse(reopened.files)
            report = reopened.load_recording_folder("2026-11-02", "2026-11-03", str(folder))
            self.assertEqual((report["matched"], report["added"]), (3, 2))
            self.assertEqual(len(report["errors"]), 1)
            self.assertIn("invalid.rph", report["errors"][0])
            self.assertEqual({file["name"] for file in reopened.files.values()}, {"first.RPH", "last.rph"})
            recording("new.rph", 3, 10, fixture(delta=5))
            report = reopened.load_recording_folder("2026-11-03", "", str(folder))
            self.assertEqual((report["matched"], report["added"]), (2, 1))
            self.assertEqual(reopened.load_recording_folder("2026-12-01", "", str(folder))["matched"], 0)
            with self.assertRaisesRegex(ValueError, "valid dates"):
                reopened.load_recording_folder("2026-11-03", "2026-11-02", str(folder))
            with self.assertRaisesRegex(ValueError, "valid dates"):
                reopened.load_recording_folder("2026-02-30", "", str(folder))
            with self.assertRaisesRegex(ValueError, "absolute folder path"):
                session.save_recording_folder("relative/path")
            session.save_recording_folder(str(root / "offline"))
            with self.assertRaisesRegex(ValueError, "changed in another window"):
                reopened.load_recording_folder("", "", str(folder))
            with self.assertRaisesRegex(ValueError, "could not be opened"):
                reopened.load_recording_folder("", "", str(root / "offline"))
            session.save_recording_folder("")
            self.assertEqual(reopened.recording_folder(), "")
            (settings / "recording-folder.json").write_text("broken", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Original settings retained"):
                reopened.save_recording_folder(str(folder))
            self.assertEqual((settings / "recording-folder.json").read_text(encoding="utf-8"), "broken")

    def test_configured_folder_caps_entries_before_opening_any_recording(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "recordings"
            folder.mkdir()
            (folder / "valid.rph").write_bytes(fixture())
            (folder / "ignored.txt").touch()
            session = Session(Path(temp) / "settings")
            session.save_recording_folder(str(folder))
            with patch.object(graph_viewer, "MAX_FOLDER_ENTRIES", 1):
                with self.assertRaisesRegex(ValueError, "Choose a smaller recording folder"):
                    session.load_recording_folder("", "", str(folder))
            self.assertFalse(session.files)

    def test_configured_folder_caps_matches_error_details_and_duplicate_reads(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "recordings"
            folder.mkdir()
            session = Session(Path(temp) / "settings")
            session.save_recording_folder(str(folder))
            for index in range(4):
                (folder / f"{index}.rph").write_bytes(b"invalid")
            with patch.object(graph_viewer, "MAX_FOLDER_MATCHES", 3), patch.object(
                graph_viewer, "MAX_FOLDER_ERROR_DETAILS", 2
            ):
                report = session.load_recording_folder("", "", str(folder))
            self.assertEqual((report["matched"], report["added"], report["error_count"]), (3, 0, 3))
            self.assertTrue(report["limited"])
            self.assertEqual([detail.split(":")[0] for detail in report["errors"]], ["0.rph", "1.rph"])

            raw = fixture()
            (folder / "0.rph").write_bytes(raw)
            (folder / "1.rph").write_bytes(raw)
            with patch.object(graph_viewer, "MAX_FOLDER_READ_BYTES", len(raw)), patch.object(
                session, "add", wraps=session.add
            ) as add:
                session.add("existing.rph", raw)
                add.reset_mock()
                report = session.load_recording_folder("", "", str(folder))
                add.assert_called_once_with("0.rph", raw)
            self.assertEqual(report["added"], 0)
            self.assertTrue(report["limited"])
            self.assertEqual(report["errors"], [])

    def test_local_server_caps_handlers_and_sets_timeout_on_accept(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(graph_viewer, "MAX_LOCAL_HANDLERS", 1):
            server, _ = make_server(Session(temp))
            with server:
                address = ("127.0.0.1", 1)
                connection = Mock()
                with patch.object(ThreadingHTTPServer, "get_request", return_value=(connection, address)):
                    self.assertEqual(server.get_request(), (connection, address))
                    connection.settimeout.assert_called_once_with(graph_viewer.LOCAL_SOCKET_TIMEOUT)

                first, overflow, next_request = Mock(), Mock(), Mock()
                with patch.object(ThreadingHTTPServer, "process_request") as launch, patch.object(
                    ThreadingHTTPServer, "process_request_thread"
                ) as handle, patch.object(server, "shutdown_request") as shutdown:
                    server.process_request(first, address)
                    server.process_request(overflow, address)
                    launch.assert_called_once_with(first, address)
                    shutdown.assert_called_once_with(overflow)
                    server.process_request_thread(first, address)
                    handle.assert_called_once_with(first, address)
                    server.process_request(next_request, address)
                    self.assertEqual(launch.call_count, 2)
                    launch.assert_called_with(next_request, address)

    def run_local_request(self, build_chunks):
        # Exercise the real handler with a clock and a socket stream held in memory.
        class RequestInput(io.RawIOBase):
            now = 0

            def readable(self):
                return True

            def readinto(self, buffer):
                self.timeouts_used.append(connection.settimeout.call_args.args[0])
                self.now, chunk = next(self.chunks, (self.now, b""))
                buffer[:len(chunk)] = chunk
                return len(chunk)

        with tempfile.TemporaryDirectory() as temp:
            session = Session(temp)
            server, url = make_server(session)
            with server:
                raw = RequestInput()
                raw.chunks = iter(build_chunks(url))
                raw.timeouts_used = []
                connection = Mock()
                connection.settimeout(graph_viewer.LOCAL_SOCKET_TIMEOUT)
                connection.makefile.side_effect = lambda mode, size: io.BufferedReader(raw) if size else raw
                with patch.object(graph_viewer, "monotonic", lambda: raw.now, create=True):
                    server.RequestHandlerClass(connection, ("127.0.0.1", 1), server)
                writes = b"".join(call.args[0] for call in connection.sendall.call_args_list)
                return writes, list(session.files), raw.timeouts_used

    def test_local_request_deadline_covers_request_line_and_headers(self):
        for field in ("request line", "headers"):
            with self.subTest(field=field):
                def chunks(url):
                    host, path = url.removeprefix("http://").split("/", 1)
                    line = f"GET /{path}state HTTP/1.1\r\n".encode()
                    headers = f"Host: {host}\r\n\r\n".encode()
                    if field == "request line":
                        return [(0, line[:5]), (10, line[5:10]), (21, line[10:] + headers)]
                    return [(0, line), (10, headers[:5]), (21, headers[5:])]

                writes, files, timeouts = self.run_local_request(chunks)
                self.assertEqual(writes, b"")
                self.assertEqual(files, [])
                self.assertEqual(timeouts, [20, 20, 10])

    def test_local_request_restores_body_timeout_after_headers(self):
        def chunks(url):
            host, path = url.removeprefix("http://").split("/", 1)
            body = json.dumps({"name": "Timeout check", "signals": [{"name": "Current1"}]}).encode()
            headers = (f"POST /{path}save HTTP/1.1\r\n"
                       f"Host: {host}\r\nContent-Length: {len(body)}\r\n\r\n").encode()
            return [(0, headers[:5]), (18, headers[5:] + body[:5]),
                    (30, body[5:10]), (42, body[10:])]

        writes, _, timeouts = self.run_local_request(chunks)
        self.assertIn(b"200 OK", writes)
        self.assertIn(b'"name": "Timeout check"', writes)
        self.assertEqual(timeouts[-2:], [graph_viewer.LOCAL_SOCKET_TIMEOUT] * 2)

    def test_configured_folder_save_and_forget_reject_stale_path(self):
        with tempfile.TemporaryDirectory() as temp:
            settings = Path(temp) / "settings"
            session = Session(settings)
            server, url = make_server(session)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            headers = {"Origin": url.rsplit("/", 2)[0], "Content-Type": "application/json"}

            def save(path, expected):
                data = json.dumps({"path": path, "expected_path": expected}).encode()
                with urlopen(Request(url + "save-recording-folder", data=data, headers=headers)) as response:
                    return json.load(response)["path"]

            first, second, replacement = (str(Path(temp) / name) for name in ("first", "second", "replacement"))
            try:
                self.assertEqual(save(first, ""), first)
                Session(settings).save_recording_folder(second)
                settings_file = settings / "recording-folder.json"
                before = settings_file.read_bytes()
                for desired in ("", replacement):
                    with self.subTest(desired=desired):
                        with self.assertRaises(HTTPError) as conflict:
                            save(desired, first)
                        with conflict.exception as response:
                            self.assertEqual(response.code, 400)
                            self.assertIn("The saved folder changed in another window", json.load(response)["error"])
                        self.assertEqual(settings_file.read_bytes(), before)

                self.assertEqual(save(replacement, second), replacement)
                self.assertEqual(save("", replacement), "")
                self.assertEqual(Session(settings).recording_folder(), "")
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_configured_folder_routes_require_same_origin_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "recordings"
            folder.mkdir()
            (folder / "example.rph").write_bytes(fixture())
            session = Session(root / "settings")
            server, url = make_server(session)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            origin = url.rsplit("/", 2)[0]

            def post(route, data, headers):
                return urlopen(Request(url + route, data=json.dumps(data).encode(), headers=headers))

            headers = {"Origin": origin, "Content-Type": "application/json"}
            path = {"path": str(folder)}
            dates = {"from": "", "through": "", **path}
            try:
                with post("save-recording-folder", path, headers) as response:
                    self.assertEqual(json.load(response)["path"], str(folder))
                for invalid in ({}, {"Origin": origin}, {**headers, "Origin": "https://example.org"}):
                    with self.assertRaises(HTTPError) as error:
                        post("load-recording-folder", dates, invalid)
                    self.assertEqual(error.exception.code, 403)
                self.assertFalse(session.files)
                with urlopen(url + "state") as response:
                    self.assertEqual(json.load(response)["recording_folder"], str(folder))
                with post("load-recording-folder", dates, headers) as response:
                    self.assertEqual(json.load(response)["added"], 1)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_sample_table_keeps_filter_pairing_and_recording_order(self):
        names = ("Drive", "Response", "Gate")
        rows = [(9, -1.25, 1), (7, 20, 0), (float("nan"), 50, 1),
                (8, float("nan"), 1), (2, 5, 1)]
        stamps = [(1000, 125), (1001, 250), (1002, 375), (1003, 500), (1010, 999)]
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            first = session.add("First.rph", sample_fixture(names, rows, stamps))
            second = session.add("Missing.rph", fixture(("Drive", "Response")))
            third = session.add("First.rph", fixture(names, delta=100))
            view = {
                "files": [first["id"], second["id"], third["id"]],
                "x": "signal", "x_signal": "Drive",
                "signals": [{"name": "Response"}],
                "calculated_signals": [{"name": "Twice", "formula": "Response * 2"}],
                "sample_filter": {"signal": "Gate", "operator": "gt", "threshold": 0},
            }
            result = session.sample_preview(view)
            self.assertEqual(result["total"], 10)
            self.assertEqual(result["missing"], ["Missing.rph: filter signal Gate"])
            self.assertEqual(
                [(row["recording_id"], row["sample"], row["utc"], row["x_value"], row["signal"],
                  row["kind"], row["value"]) for row in result["rows"][:4]],
                [(first["id"], 1, "1970-01-01T00:16:40.125+00:00", 9, "Response", "recorded", -1.25),
                 (first["id"], 1, "1970-01-01T00:16:40.125+00:00", 9, "Twice", "calculated", -2.5),
                 (first["id"], 5, "1970-01-01T00:16:50.999+00:00", 2, "Response", "recorded", 5),
                 (first["id"], 5, "1970-01-01T00:16:50.999+00:00", 2, "Twice", "calculated", 10)],
            )
            self.assertEqual({row["recording_id"] for row in result["rows"][4:]}, {third["id"]})
            clock = session.sample_preview({**view, "x": "clock"})
            self.assertEqual(clock["total"], 12)
            self.assertIn(3, [row["sample"] for row in clock["rows"][:6]])
            self.assertIsNone(clock["rows"][0]["x_value"])

    def test_sample_csv_download_is_complete_and_spreadsheet_safe(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            raw = sample_fixture(
                (" +Drive", "@signal, quoted\"", "Gate"),
                [(1, -1.25 - i, 1) for i in range(103)],
                [(1000 + i, 250) for i in range(103)],
            )
            recording = session.add(' =Heat, "A".rph', raw)
            view = {
                "files": [recording["id"]], "x": "signal", "x_signal": " +Drive",
                "signals": [{"name": '@signal, quoted"'}],
                "calculated_signals": [{"name": "-Alias", "formula": "Gate * -2"}],
            }
            server, url = make_server(session)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(url) as response:
                    self.assertEqual(response.headers["Referrer-Policy"], "same-origin")
                query = json.dumps(view).encode()
                with urlopen(Request(url + "sample-preview", data=query)) as response:
                    preview = json.load(response)
                self.assertEqual(preview["total"], 206)
                self.assertEqual(len(preview["rows"]), 100)
                self.assertEqual(preview["rows"][0]["recording"], ' =Heat, "A".rph')
                self.assertEqual(preview["rows"][0]["signal"], '@signal, quoted"')
                post = urlencode({"selection": query}).encode()
                origin = url.rsplit("/", 2)[0]
                with urlopen(Request(url + "samples.csv", data=post, headers={"Origin": origin})) as response:
                    self.assertEqual(response.headers.get_content_type(), "text/csv")
                    self.assertIn("attachment", response.headers["Content-Disposition"])
                    csv_text = response.read().decode("utf-8-sig")
                rows = list(csv.DictReader(io.StringIO(csv_text)))
                self.assertEqual(len(rows), 206)
                self.assertEqual(rows[0]["recording"], "' =Heat, \"A\".rph")
                self.assertEqual(rows[0]["x_signal"], "' +Drive")
                self.assertEqual(rows[0]["signal"], "'@signal, quoted\"")
                self.assertEqual(rows[1]["signal"], "'-Alias")
                self.assertEqual([float(row["value"]) for row in rows[:2]], [-1.25, -2])
                self.assertEqual((rows[-1]["sample"], rows[-1]["utc"], rows[-1]["kind"]),
                                 ("103", "1970-01-01T00:18:22.250+00:00", "calculated"))
                with self.assertRaises(HTTPError) as caught:
                    urlopen(Request(url + "samples.csv", data=post, headers={"Origin": "https://example.org"}))
                self.assertEqual(caught.exception.code, 403)
                with self.assertRaises(HTTPError) as caught:
                    urlopen(Request(url + "samples.csv", data=b"selection=%7B%7D"))
                self.assertEqual(caught.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_calculated_names_must_be_valid_unicode_for_csv_export(self):
        definition = {"name": "Bad\ud800", "formula": "1"}
        with self.assertRaises(ValueError):
            validate_view({"name": "Imported", "signals": [], "calculated_signals": [definition]})

    def test_bad_view_shapes_and_settings(self):
        for broken in ({}, {'unexpected':'shape'}, None, 'text'):
            with tempfile.TemporaryDirectory() as d:
                file=Path(d)/'views.json';original=json.dumps(broken);file.write_text(original,encoding='utf-8')
                session=Session(d)
                self.assertTrue(session.warning)
                with self.assertRaises(ValueError):session.save(STANDARD_VIEWS[0])
                self.assertEqual(file.read_text(encoding='utf-8'),original)
        for field,bad in [('width',True),('width',float('nan')),('width',0),('chart','bad'),('mode','bad'),('x','bad'),('lines','bad')]:
            with self.assertRaises(ValueError):validate_view({**STANDARD_VIEWS[0],field:bad})
        with self.assertRaises(ValueError):validate_view({'name':'Bad','signals':[{'name':'Current1','axis':'oops'}]})

    @unittest.skipUnless(len(LEGACY_FIXTURES) >= 5, "Five private legacy RPH fixtures not available; set EAF_RPH_DIR")
    def test_real_recordings_and_stable_file_styles(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session(d)
            for path in LEGACY_FIXTURES[:5]:
                s.add(path.name, path.read_bytes())
            self.assertEqual(len(s.files),5)
            ids=list(s.files);view={**STANDARD_VIEWS[3],'files':ids,'chart':'scatter'}
            together=s.data(view)['traces'];count=len(view['signals'])
            self.assertEqual(len(together),5*count)
            alone=s.data({**view,'files':[ids[3]]})['traces']
            self.assertEqual(alone[0]['line'],together[count*3]['line'])
            self.assertEqual(alone[0]['marker'],together[count*3]['marker'])
            self.assertEqual(alone[0]['uid'],together[count*3]['uid'])
            for trace in together:self.assertRegex(trace['uid'],r'^t[0-9a-f]{24}$')

    def test_annotations_restore_for_matching_chart_and_preserve_other_window_saves(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            second_window = Session(folder)
            raw = fixture()
            other = fixture(delta=100)
            keys = [session.add("one.rph", raw)["id"], session.add("two.rph", other)["id"]]
            second_window.add("renamed.rph", other)
            second_window.add("another-name.rph", raw)
            signals = [["Current1", "left", None]]
            context = json.dumps([keys, signals, "elapsed", "", None, "single"])
            reverse = json.dumps([keys[::-1], signals, "elapsed", "", None, "single"])
            aligned = json.dumps([keys, signals, "elapsed", "", None, "single", {"tag": "Current2"}])
            first = {"x": 0.5, "left": 1, "anchor": "left", "type": "linear", "xLabel": ""}
            last = {**first, "x": 1.5, "left": 4}
            note = session.save_annotation({"context": context, "label": "Start", "points": [first]})
            measurement = second_window.save_annotation({"context": reverse, "label": "Spacing", "points": [first, last]})
            self.assertEqual(session.list_annotations(context), [note, measurement])
            self.assertEqual(session.list_annotations(aligned), [])
            reopened = Session(folder)
            self.assertEqual(reopened.list_annotations(context), [])
            reopened.add("one.rph", raw)
            reopened.add("two.rph", other)
            self.assertEqual(reopened.list_annotations(context), [note, measurement])
            reopened.remove_annotation({"context": aligned, "id": note["id"]})
            self.assertEqual(reopened.list_annotations(context), [note, measurement])
            reopened.remove_annotation({"context": context, "id": note["id"]})
            self.assertEqual(session.list_annotations(context), [measurement])
            self.assertFalse((Path(folder) / "views.json").exists())

    def test_annotations_reject_invalid_coordinates_and_do_not_rewrite_damaged_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            key = session.add("test.rph", fixture())["id"]
            context = json.dumps([[key], [["Current1", "left", None]], "elapsed", "", None, "single"])
            point = {"x": 0, "left": 1, "anchor": "left", "type": "linear", "xLabel": ""}
            entry = {"context": context, "label": "Point", "points": [point]}
            for bad in ({"label": " "}, {"points": [{**point, "x": float("nan")}]},
                        {"points": [{**point, "anchor": "right"}]}, {"points": [point, {**point, "type": "date"}]},
                        {"context": "[[]]"}, {"context": json.dumps([["f" * 24]])}):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    session.save_annotation({**entry, **bad})
            saved = Path(folder) / "annotations.json"
            saved.write_text("damaged data", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Original settings retained"):
                session.save_annotation(entry)
            self.assertEqual(saved.read_text(encoding="utf-8"), "damaged data")

    def test_duplicate_saved_view_names_block_rewrites_and_preserve_file(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            settings = Path(folder) / "views.json"
            duplicate = [
                {"name": "Heat review", "group": "First", "signals": [{"name": "Current1"}]},
                {"name": " Heat review ", "group": "Second", "signals": [{"name": "Current2"}]},
            ]
            before = json.dumps(duplicate, indent=4).encode()
            for action, arguments in ((session.save, {"name": "New view", "signals": []}),
                                      (session.delete_view, "Heat review")):
                with self.subTest(action=action.__name__):
                    settings.write_bytes(before)
                    with self.assertRaisesRegex(ValueError, "Saved view names must be unique"):
                        action(arguments)
                    self.assertEqual(settings.read_bytes(), before)

            settings.write_bytes(before)
            reopened = Session(folder)
            self.assertIn("Original settings retained", reopened.warning)
            self.assertEqual(reopened.views, {})
            duplicate[1]["name"] = "Second heat review"
            settings.write_text(json.dumps(duplicate), encoding="utf-8")
            reopened.reload_views()
            self.assertEqual(reopened.warning, "")
            self.assertEqual(set(reopened.views), {"Heat review", "Second heat review"})

    def test_external_view_changes_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            first=Session(d);second=Session(d)
            second.save({**STANDARD_VIEWS[0],'name':'Second window'})
            first.reload_views();self.assertIn('Second window',first.views)
            file=Path(d)/'views.json';file.write_text('{}',encoding='utf-8')
            first.reload_views();self.assertTrue(first.warning)
            file.write_text('[]',encoding='utf-8');first.reload_views();self.assertFalse(first.warning)
            first.save(STANDARD_VIEWS[0])

    def test_xy_pairs_preserve_sample_order_gaps_and_timestamps(self):
        raw=bytearray(fixture(('Drive','Response')))
        offset=23+sum(1+len(n) for n in ('Drive','Response'))+4
        for i,(x,y) in enumerate([(3,30),(1,10),(3,31)]):
            struct.pack_into('<ff',raw,offset+i*10+2,x,y)
        with tempfile.TemporaryDirectory() as d:
            s=Session(d);a=s.add('loop.rph',bytes(raw))
            view={'name':'X-Y','files':[a['id']],'x':'signal','x_signal':'Drive','chart':'scatter','signals':[{'name':'Response','axis':'right'}]}
            t=s.data(view)['traces'][0]
            self.assertEqual(t['x'],[3,1,None,3]);self.assertEqual(t['y'],[30,10,None,31])
            self.assertEqual(t['yaxis'],'y2');self.assertEqual(t['mode'],'markers')
            self.assertEqual(t['customdata'][0],['1970-01-01T00:16:40.250+00:00',0])
            self.assertIsNone(t['customdata'][2]);self.assertEqual(t['customdata'][3][1],10/60)
            for chart,mode in [('lines','lines'),('both','lines+markers')]:
                line=s.data({**view,'chart':chart})['traces'][0]
                self.assertEqual(line['x'],t['x']);self.assertFalse(line['connectgaps']);self.assertEqual(line['mode'],mode)
            s.save(view);saved=Session(d).views['X-Y'];self.assertEqual(saved['x_signal'],'Drive');self.assertEqual(saved['x'],'signal')
            identity=s.data({**view,'signals':[{'name':'Drive'}]})['traces'][0]
            self.assertEqual(identity['x'],identity['y'])

    def test_xy_missing_and_nonfinite_samples_and_file_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session(d);a=s.add('A.rph',fixture());b=s.add('B.rph',fixture(delta=100));c=s.add('C.rph',fixture(('Other','Current2')))
            view={'files':[a['id'],b['id'],c['id']],'x':'signal','x_signal':'Current1','signals':[{'name':'Current2'}]}
            result=s.data(view);self.assertEqual(len(result['traces']),2)
            self.assertEqual(result['missing'],['C.rph: X signal Current1'])
            self.assertEqual(result['traces'][1]['x'],[100,101,None,102]);self.assertEqual(result['traces'][1]['y'],[101,102,None,103])
            empty=s.data({**view,'x_signal':'Absent'});self.assertEqual(empty['traces'],[]);self.assertEqual(len(empty['missing']),3)
            s.files[a['id']]['recording'].values[0,0]=np.nan;s.files[a['id']]['recording'].values[1,1]=np.inf
            t=s.data({**view,'files':[a['id']]})['traces'][0]
            self.assertEqual(t['x'],[None,1,None,2]);self.assertEqual(t['y'],[None,None,None,3])
            json.dumps(t,allow_nan=False)

    def test_xy_validation_and_legacy_views(self):
        for bad in (None,False,123,[],{},'', '   ', 'x'*256):
            with self.assertRaises(ValueError):validate_view({'name':'Bad','signals':[],'x':'signal','x_signal':bad})
        with self.assertRaises(ValueError):validate_view({'name':'Bad','signals':[],'x':'signal'})
        old=validate_view(STANDARD_VIEWS[0]);self.assertEqual(old['x'],'elapsed');self.assertEqual(old['x_signal'],'')
        with tempfile.TemporaryDirectory() as d:
            s=Session(d)
            for bad in ([],None,'bad'):
                with self.assertRaises(ValueError):s.data(bad)


class ReleaseVerifierTests(unittest.TestCase):
    def test_verifier_refuses_python_optimization(self):
        import subprocess
        import sys

        verifier = Path(__file__).with_name("verify_windows_release.py")
        result = subprocess.run(
            [sys.executable, "-O", str(verifier), "0.0.0"],
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("without Python optimization", result.stderr)

    def test_verifier_checks_engine_from_the_zip_even_with_an_older_extraction(self):
        from unittest.mock import patch
        from zipfile import ZipFile
        import verify_windows_release

        app = "Dauch EAF Graph Viewer"
        engine = f"{app}/engine/EAFGraphEngine.exe"
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            stale = root / "outputs" / "graph-extracted-release" / engine
            stale.parent.mkdir(parents=True)
            stale.write_bytes(b"engine from older extraction")
            with ZipFile(root / "Dauch_EAF_Graph_Viewer_Windows.zip", "w") as archive:
                archive.writestr(engine, b"engine from the current ZIP")
                archive.writestr(f"{app}/engine/_internal/test-asset.txt", b"bundled asset")
                archive.writestr(f"{app}/VERSION.txt", "0.0.0\n")
                for name in (f"{app}.exe", "LICENSE", "CHANGELOG.md"):
                    archive.writestr(f"{app}/{name}", "generated fixture")
            with ZipFile(root / "Dauch_EAF_Graph_Viewer_Source.zip", "w") as archive:
                for name in ("LICENSE", "CHANGELOG.md", "build_windows_release.ps1", "verify_windows_release.py",
                             "iis/package_release.py", "iis/requirements.txt", "iis/server.py", "iis/test_server.py",
                             "iis/web.config", "docs/IIS_PROTOTYPE.md"):
                    archive.writestr(name, "generated fixture")

            checked = []

            def check_engine(path, scratch):
                asset = path.parent / "_internal" / "test-asset.txt"
                checked.append((path.read_bytes(), asset.read_bytes()))

            with patch.object(verify_windows_release, "__file__", str(root / "verify_windows_release.py")), \
                 patch("sys.argv", ["verify_windows_release.py", "0.0.0"]), \
                 patch.object(verify_windows_release, "verify_engine", side_effect=check_engine):
                verify_windows_release.main()
            self.assertEqual(checked, [(b"engine from the current ZIP", b"bundled asset")])


if __name__=='__main__':unittest.main()
