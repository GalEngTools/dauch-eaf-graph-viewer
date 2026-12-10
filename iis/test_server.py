import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from flask import Request
from pathlib import Path
from xml.etree import ElementTree

from graph_viewer import MAX_FILE, evaluate_formula
from iis.server import PROXY_ADDRESS_HEADER, REQUEST_BODY_LIMIT, ROOT, Workspaces, create_app
from test_viewer import sample_fixture

ORIGIN = "https://eaf-test.example"
SOURCE = "192.0.2.10"


class IisViewerTests(unittest.TestCase):
    def setUp(self):
        self.now = 10
        self.sessions = Workspaces(idle_seconds=60, limit=4, clock=lambda: self.now, lease_seconds=90)
        self.app = create_app(ORIGIN, self.sessions)
        self.app.testing = True
        self.a = self.app.test_client()
        self.b = self.app.test_client()
        self.addCleanup(self.cleanup_workspaces)

    def cleanup_workspaces(self):
        self.now += 61
        self.sessions.reap()

    def get(self, client, path=""):
        return client.get("/eaf/" + path, base_url=ORIGIN, headers={PROXY_ADDRESS_HEADER: SOURCE})

    def post(self, client, path, **kwargs):
        return client.post("/eaf/" + path, base_url=ORIGIN, headers={"Origin": ORIGIN, PROXY_ADDRESS_HEADER: SOURCE}, **kwargs)

    def open_workspace(self, client, address=SOURCE):
        return client.post("/eaf/workspace", base_url=ORIGIN,
                           headers={"Origin": ORIGIN, PROXY_ADDRESS_HEADER: address}, json={})

    def load(self, client, name, values):
        recording = sample_fixture(("Power",), [(value,) for value in values], [(1000, 0), (1001, 0)])
        return self.post(client, "upload", query_string={"name": name}, data=recording)

    def test_landing_and_external_requests_cannot_allocate_a_workspace(self):
        for path in ("/eaf", "/eaf/"):
            for method in ("GET", "HEAD"):
                response = self.a.open(path, method=method, base_url=ORIGIN,
                                       headers={PROXY_ADDRESS_HEADER: SOURCE, "Sec-Fetch-Site": "cross-site"},
                                       follow_redirects=True)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("Set-Cookie", response.headers)
                self.assertEqual(response.headers["Content-Security-Policy"], "frame-ancestors 'none'")
                self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertFalse(self.sessions.entries)
        for headers in ({}, {"Origin": "null"}, {"Origin": "https://elsewhere.example"}):
            response = self.a.post("/eaf/workspace", base_url=ORIGIN,
                                   headers={PROXY_ADDRESS_HEADER: SOURCE, **headers})
            self.assertEqual(response.status_code, 403)
            self.assertNotIn("Set-Cookie", response.headers)
        self.assertFalse(self.sessions.entries)
        self.assertEqual(self.open_workspace(self.a).status_code, 200)
        self.assertEqual(self.open_workspace(self.a).status_code, 200)
        self.assertEqual(len(self.sessions.entries), 1)

    def test_two_anonymous_sessions_isolate_data_and_settings(self):
        self.assertEqual(self.get(self.a, "state").status_code, 410)
        landing = self.get(self.a)
        self.assertIn(b'data-hosted="true"', landing.data)
        self.assertNotIn(b'<meta name="upload-session"', landing.data)
        self.assertIn(b'id="openHostedWorkspace"', landing.data)
        self.assertNotIn("Set-Cookie", landing.headers)
        opened = self.open_workspace(self.a)
        cookie = opened.headers["Set-Cookie"]
        for flag in ("Path=/eaf/", "Secure", "HttpOnly", "SameSite=Strict"):
            self.assertIn(flag, cookie)
        self.assertEqual(self.open_workspace(self.b).status_code, 200)
        first = self.load(self.a, "alpha.rph", [1, 2]).json["id"]
        second = self.load(self.b, "beta.rph", [9, 10]).json["id"]
        self.assertEqual(self.post(self.a, "save", json={"name": "Workspace A", "signals": []}).status_code, 200)
        self.assertEqual(self.post(self.b, "save", json={"name": "Workspace B", "signals": []}).status_code, 200)
        a_state, b_state = (self.get(browser, "state") for browser in (self.a, self.b))
        self.assertEqual(a_state.headers["Cache-Control"], "no-store")
        self.assertEqual([item["id"] for item in a_state.json["files"]], [first])
        self.assertEqual([item["id"] for item in b_state.json["files"]], [second])
        self.assertEqual([view["name"] for view in a_state.json["views"]], ["Workspace A"])
        self.assertEqual([view["name"] for view in b_state.json["views"]], ["Workspace B"])
        selection = {"files": [first], "signals": [{"name": "Power"}]}
        self.assertEqual(self.post(self.a, "plot", json=selection).json["traces"][0]["y"], [1, 2])
        self.assertEqual(self.post(self.b, "plot", json=selection).status_code, 400)
        self.assertEqual(self.get(self.a).status_code, 200)
        self.assertEqual(self.get(self.a, "state").json["files"][0]["id"], first)

    def test_origin_guards_folder_routes_and_partial_load(self):
        self.open_workspace(self.a)
        self.assertEqual(self.load(self.a, "good.rph", [1, 2]).status_code, 200)
        self.assertEqual(self.post(self.a, "upload?name=bad.rph", data=b"truncated").status_code, 400)
        self.assertEqual([item["name"] for item in self.get(self.a, "state").json["files"]], ["good.rph"])
        for origin in (None, "https://other.example"):
            headers = {PROXY_ADDRESS_HEADER: SOURCE}
            if origin:
                headers["Origin"] = origin
            response = self.a.post("/eaf/save", json={"name": "Other"}, base_url=ORIGIN, headers=headers)
            self.assertEqual(response.status_code, 403)
        for route in ("save-recording-folder", "load-recording-folder"):
            self.assertEqual(self.post(self.a, route, json={}).status_code, 404)
        self.assertEqual(self.get(self.a, "state").json["views"], [])
        self.assertEqual(self.post(self.a, "upload?name=big.rph", data=b"x",
                                   environ_overrides={"CONTENT_LENGTH": str(MAX_FILE + 1)}).status_code, 413)

    def test_idle_cleanup_and_workspace_limit(self):
        self.open_workspace(self.a)
        self.open_workspace(self.b)
        c = self.app.test_client()
        self.assertEqual(self.open_workspace(c).status_code, 503)
        old = [Path(item.directory.name) for item in self.sessions.entries.values()]
        self.now += 61
        self.assertEqual(self.get(self.a, "state").status_code, 410)
        self.assertTrue(all(not path.exists() for path in old))
        self.assertEqual(self.open_workspace(c).status_code, 200)

    def test_two_browser_limit_leaves_room_for_a_different_client(self):
        self.assertEqual(self.open_workspace(self.a).status_code, 200)
        self.assertEqual(self.open_workspace(self.b).status_code, 200)
        third = self.app.test_client()
        self.assertEqual(self.open_workspace(third).status_code, 503)
        self.assertEqual(self.open_workspace(third, "192.0.2.11").status_code, 200)
        state = third.get("/eaf/state", base_url=ORIGIN, headers={PROXY_ADDRESS_HEADER: "192.0.2.11"})
        self.assertEqual(state.status_code, 200)
        self.assertEqual(self.get(third, "state").status_code, 410)
        # A mapped IPv6 spelling remains in the original client's bucket.
        self.assertEqual(self.open_workspace(third, "::ffff:192.0.2.10").status_code, 503)

    def test_activity_cannot_extend_absolute_lease(self):
        self.open_workspace(self.a)
        old = next(iter(self.sessions.entries.values()))
        self.now += 45
        self.assertEqual(self.get(self.a, "state").status_code, 200)
        self.now += 46
        self.assertEqual(self.get(self.a, "state").status_code, 410)
        self.assertFalse(Path(old.directory.name).exists())
        self.assertEqual(self.open_workspace(self.a).status_code, 200)

    def test_secure_mode_requires_valid_address_from_loopback_proxy(self):
        self.assertEqual(self.a.get("/eaf/health", base_url=ORIGIN).status_code, 503)
        for value in ("", "192.0.2.10, 192.0.2.11", "fe80::10%3"):
            response = self.a.get("/eaf/health", base_url=ORIGIN, headers={PROXY_ADDRESS_HEADER: value})
            self.assertEqual(response.status_code, 503)
        self.assertEqual(self.a.get("/eaf/health", base_url=ORIGIN, headers={PROXY_ADDRESS_HEADER: SOURCE},
                                    environ_overrides={"REMOTE_ADDR": "192.0.2.30"}).status_code, 503)
        self.assertEqual(self.get(self.a, "health").json, {"ok": True})
        head = self.a.head("/eaf/", base_url=ORIGIN, headers={PROXY_ADDRESS_HEADER: SOURCE})
        self.assertEqual(head.status_code, 200)
        self.assertNotIn("Set-Cookie", head.headers)
        self.assertFalse(self.sessions.entries)

    def test_direct_loopback_cannot_use_forwarded_address_to_expand_quota(self):
        app = create_app("http://127.0.0.1:8765", self.sessions)
        for address, expected in (("192.0.2.10", 200), ("192.0.2.11", 200), ("192.0.2.12", 503)):
            with self.subTest(address=address):
                reply = app.test_client().post("/eaf/workspace",
                                               headers={PROXY_ADDRESS_HEADER: address, "Origin": "http://127.0.0.1:8765"},
                                               json={})
                self.assertEqual(reply.status_code, expected)

    def test_upload_capacity_is_checked_before_reading_body(self):
        self.open_workspace(self.a)
        workspace = next(iter(self.sessions.entries.values()))
        workspace.session.max_bytes = 3
        with patch.object(Request, "get_data", autospec=True) as read:
            too_large = self.post(self.a, "upload?name=generated.rph", data=b"mock")
            wrong_name = self.post(self.a, "upload?name=generated.txt", data=b"mock")
            self.assertEqual(too_large.status_code, 413)
            self.assertEqual(wrong_name.status_code, 400)
            read.assert_not_called()
        workspace.session.max_bytes = MAX_FILE
        self.assertEqual(self.load(self.a, "generated.rph", [2, 4]).status_code, 200)

    def test_parallel_uploads_reject_before_reading_and_leave_state_available(self):
        self.open_workspace(self.a)
        self.open_workspace(self.b)
        reading, release_read = Event(), Event()
        original = Request.get_data

        def wait_for_release(request, *args, **kwargs):
            if request.args.get("name") == "first.rph":
                reading.set()
                if not release_read.wait(5):
                    raise RuntimeError("test did not release the first upload")
            return original(request, *args, **kwargs)

        with patch.object(Request, "get_data", autospec=True, side_effect=wait_for_release) as read:
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(self.load, self.a, "first.rph", [1, 2])
                try:
                    self.assertTrue(reading.wait(5))
                    busy = self.load(self.b, "second.rph", [3, 4])
                    self.assertEqual(busy.status_code, 429)
                    self.assertEqual(busy.headers["Retry-After"], "1")
                    self.assertEqual(self.get(self.b, "state").status_code, 200)
                    self.assertEqual(read.call_count, 1)
                finally:
                    release_read.set()
                self.assertEqual(first.result().status_code, 200)
        self.assertEqual(self.load(self.b, "second.rph", [3, 4]).status_code, 200)

    def test_hosted_plot_budget_counts_gap_slots_and_hover_entries(self):
        self.open_workspace(self.a)
        file = sample_fixture(("Power",), [(1,), (2,), (3,)], [(1000, 0), (1010, 0), (1020, 0)])
        recording = self.post(self.a, "upload?name=gaps.rph", data=file)
        request = {"files": [recording.json["id"]], "signals": [{"name": "Power"}]}
        with patch("graph_viewer.MAX_HOSTED_PLOT_VALUES", 8):
            response = self.post(self.a, "plot", json=request)
            self.assertEqual(response.status_code, 400)
            self.assertIn("hosted output limit", response.json["error"])
        with patch("graph_viewer.MAX_HOSTED_PLOT_VALUES", 24):
            ordinary = self.post(self.a, "plot", json=request)
            self.assertEqual(ordinary.json["traces"][0]["y"], [1, None, 2, None, 3])
            xy = self.post(self.a, "plot", json={**request, "x": "signal", "x_signal": "Power"})
            self.assertIn("hosted output limit", xy.json["error"])
        with patch("graph_viewer.MAX_HOSTED_PLOT_VALUES", 25):
            xy = self.post(self.a, "plot", json={**request, "x": "signal", "x_signal": "Power"})
            self.assertEqual(xy.status_code, 200)
            self.assertEqual(len(xy.json["traces"][0]["customdata"]), 5)

    def test_hosted_recording_metadata_counts_json_bytes_and_releases_capacity(self):
        self.open_workspace(self.a)
        names = ('Power"\\', "Other")
        first_body = sample_fixture(names, [(1, 2), (3, 4)], [(1000, 0), (1001, 0)])
        first = self.post(self.a, "upload?name=caf%C3%A9.rph", data=first_body)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json["signals"], list(names))
        with patch("graph_viewer.recording_metadata", side_effect=AssertionError("state rescanned recording")):
            state = self.get(self.a, "state")
        self.assertEqual(state.json["files"], [first.json])
        metadata_bytes = len(json.dumps(state.json["files"]))
        with patch("graph_viewer.MAX_HOSTED_METADATA_BYTES", metadata_bytes - 1):
            denied = self.get(self.a, "state")
            self.assertEqual(denied.status_code, 413)
            self.assertIn("recording metadata limit", denied.json["error"])
        with patch("graph_viewer.MAX_HOSTED_METADATA_BYTES", metadata_bytes):
            second = self.load(self.a, "second.rph", [5, 6])
            self.assertEqual(second.status_code, 400)
            self.assertIn("recording metadata limit", second.json["error"])
            duplicate = self.post(self.a, "upload?name=duplicate.rph", data=first_body)
            self.assertEqual(duplicate.json, first.json)
            self.assertEqual(self.get(self.a, "state").json["files"], [first.json])
            self.assertEqual(self.post(self.a, "remove", json={"id": first.json["id"]}).status_code, 200)
            self.assertEqual(self.load(self.a, "second.rph", [5, 6]).status_code, 200)

    def test_hosted_recording_metadata_counts_signals_in_staged_upload(self):
        self.open_workspace(self.a)
        with patch("graph_viewer.MAX_HOSTED_METADATA_SIGNALS", 1):
            first = self.load(self.a, "first.rph", [1, 2])
            self.assertEqual(first.status_code, 200)
            body = sample_fixture(("Power",), [(3,), (4,)], [(1000, 0), (1001, 0)])
            body = body[:20] + b"\x08VisualKB" + body[21:]
            started = self.post(self.a, "upload-start", json={"name": "second.rph", "size": len(body)})
            query = "?id=" + started.json["id"]
            self.assertEqual(self.post(self.a, "upload-part" + query + "&offset=0", data=body).status_code, 200)
            self.assertEqual(self.post(self.a, "upload-finish" + query).status_code, 400)
            self.assertEqual(self.get(self.a, "state").json["files"], [first.json])

    def test_hosted_plot_bounds_missing_details_and_keeps_available_trace(self):
        self.open_workspace(self.a)
        recording = self.load(self.a, "simple.rph", [2, 4]).json
        selected = {"files": [recording["id"]], "signals": [{"name": name} for name in
                    ("Power", "Missing A", "Missing B", "Missing C")]}
        with patch("graph_viewer.MAX_HOSTED_PLOT_DIAGNOSTICS", 2):
            result = self.post(self.a, "plot", json=selected)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["traces"][0]["y"], [2, 4])
            self.assertEqual(result.json["missing"], [
                "simple.rph: Missing A", "simple.rph: Missing B", "1 additional detail omitted."
            ])
            alternate = self.post(self.a, "plot", json={**selected, "x": "signal", "x_signal": "Missing X"})
            self.assertEqual(alternate.json["missing"], ["simple.rph: X signal Missing X"])

    def test_hosted_plot_bounds_curve_fit_details_without_losing_traces(self):
        self.open_workspace(self.a)
        body = sample_fixture(("Power", "Other", "Aux"), [(1, 2, 3), (3, 4, 5)], [(1000, 0), (1001, 0)])
        recording = self.post(self.a, "upload?name=simple.rph", data=body).json
        selected = {"files": [recording["id"]], "signals": [{"name": "Other"}, {"name": "Aux"}],
                    "x": "signal", "x_signal": "Power", "fit_degree": 3}
        with patch("graph_viewer.MAX_HOSTED_PLOT_DIAGNOSTICS", 1):
            result = self.post(self.a, "plot", json=selected)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json["traces"]), 2)
        self.assertEqual(result.json["fits"], [])
        detail, summary = result.json["fit_warnings"]
        self.assertIn("Other", detail)
        self.assertEqual(summary, "1 additional detail omitted.")

    def test_hosted_calculation_budget_checks_before_evaluating(self):
        self.open_workspace(self.a)
        recording = self.load(self.a, "simple.rph", [2, 4]).json
        request = {"files": [recording["id"]], "signals": []}
        with patch("graph_viewer.MAX_HOSTED_ANALYSIS_WORK", 20):
            small = {**request, "calculated_signals": [{"name": "Derived", "formula": "Power + 1"}]}
            self.assertEqual(self.post(self.a, "plot", json=small).json["traces"][0]["y"], [3, 5])
            for formula in ("Power + Power + Power + Power", "Power + Power + Power + Missing"):
                large = {**request, "calculated_signals": [{"name": "Derived", "formula": formula}]}
                with self.subTest(formula=formula), patch("graph_viewer.evaluate_formula", wraps=evaluate_formula) as evaluate:
                    for route in ("plot", "heat-summary", "historical-report"):
                        response = self.post(self.a, route, json=large)
                        self.assertEqual(response.status_code, 400)
                        self.assertIn("hosted calculation limit", response.json["error"])
                    evaluate.assert_not_called()
            large["from_date"] = "2000-01-01"
            scoped = self.post(self.a, "historical-report", json=large)
            self.assertEqual(scoped.status_code, 200)
            self.assertEqual(scoped.json["periods"], [])

    def test_hosted_constant_formula_uses_work_budget(self):
        self.open_workspace(self.a)
        recording = self.load(self.a, "simple.rph", [2, 4]).json
        request = {"files": [recording["id"]], "signals": [],
                   "calculated_signals": [{"name": "Constant", "formula": "1e308"}]}
        with patch("graph_viewer.MAX_HOSTED_ANALYSIS_WORK", 7):
            with patch("graph_viewer.evaluate_formula", wraps=evaluate_formula) as evaluate:
                response = self.post(self.a, "historical-report", json=request)
                self.assertEqual(response.status_code, 400)
                self.assertIn("hosted calculation limit", response.json["error"])
                evaluate.assert_not_called()
        with patch("graph_viewer.MAX_HOSTED_ANALYSIS_WORK", 8):
            with patch("graph_viewer.sample_mean", side_effect=AssertionError("uniform samples do not need summing")):
                response = self.post(self.a, "historical-report", json=request)
            self.assertEqual(response.status_code, 200)
            period, = response.json["periods"]
            self.assertEqual((period["samples"], period["mean"]), (2, 1e308))

    def test_hosted_recording_count_checks_before_read_and_allows_replacement(self):
        self.open_workspace(self.a)
        with patch("graph_viewer.MAX_HOSTED_RECORDINGS", 1):
            first = self.load(self.a, "first.rph", [2, 4])
            self.assertEqual(first.status_code, 200)
            with patch.object(Request, "get_data", side_effect=AssertionError("upload body was read")):
                denied = self.load(self.a, "second.rph", [5, 9])
            self.assertEqual(denied.status_code, 413)
            self.assertIn("recording limit", denied.json["error"])
            self.assertEqual(self.open_workspace(self.a).status_code, 200)
            self.assertEqual([item["id"] for item in self.get(self.a, "state").json["files"]], [first.json["id"]])
            self.assertEqual(self.post(self.a, "remove", json={"id": first.json["id"]}).status_code, 200)
            self.assertEqual(self.load(self.a, "second.rph", [5, 9]).status_code, 200)

    def test_hosted_saved_view_count_allows_replace_and_delete(self):
        self.open_workspace(self.a)
        with patch("graph_viewer.MAX_HOSTED_SAVED_VIEWS", 2):
            view = {"name": "First", "signals": []}
            for name in ("First", "Second"):
                self.assertEqual(self.post(self.a, "save", json={**view, "name": name}).status_code, 200)
            denied = self.post(self.a, "save", json={**view, "name": "Third"})
            self.assertEqual(denied.status_code, 400)
            self.assertIn("saved-view limit", denied.json["error"])
            self.assertEqual(self.post(self.a, "save", json={**view, "group": "Updated"}).status_code, 200)
            self.assertEqual(self.post(self.a, "delete-view", json={"name": "Second"}).status_code, 200)
            self.assertEqual(self.post(self.a, "save", json={**view, "name": "Third"}).status_code, 200)
            self.assertEqual([item["name"] for item in self.get(self.a, "state").json["views"]], ["First", "Third"])

    def test_hosted_saved_view_bytes_reject_before_overwriting(self):
        self.open_workspace(self.a)
        self.assertEqual(self.post(self.a, "save", json={"name": "Keep", "signals": []}).status_code, 200)
        settings = next(iter(self.sessions.entries.values())).session.path / "views.json"
        original = settings.read_bytes()
        with patch("graph_viewer.MAX_HOSTED_VIEW_BYTES", len(original)):
            denied = self.post(self.a, "save", json={"name": "Keep", "signals": [], "group": "Extra"})
            self.assertEqual(denied.status_code, 400)
            self.assertIn("storage limit", denied.json["error"])
            self.assertEqual(settings.read_bytes(), original)
            self.assertEqual(self.get(self.a, "state").json["views"][0]["group"], "")
        with patch("graph_viewer.MAX_HOSTED_VIEW_BYTES", len(original) - 1):
            state = self.get(self.a, "state").json
            self.assertEqual([view["name"] for view in state["views"]], ["Keep"])
            self.assertIn("Original settings retained", state["warning"])
        self.assertEqual(settings.read_bytes(), original)

    def test_admitted_upload_parts_keep_the_full_file_limit(self):
        self.open_workspace(self.a)
        self.open_workspace(self.b)
        data = sample_fixture(("Power",), [(1,), (2,)], [(1000, 0), (1001, 0)])
        start = self.post(self.a, "upload-start", json={"name": "parts.rph", "size": len(data)})
        self.assertEqual(start.status_code, 200)
        query = "?id=" + start.json["id"]
        self.assertEqual(self.post(self.b, "upload-cancel" + query).status_code, 404)
        self.assertEqual(self.post(self.a, "upload-start", json={"name": "again.rph", "size": len(data)}).status_code, 429)
        self.assertEqual(self.load(self.b, "b.rph", [5, 6]).status_code, 200)
        other = self.post(self.b, "upload-start", json={"name": "other.rph", "size": len(data)})
        self.assertEqual(other.status_code, 200)
        other_query = "?id=" + other.json["id"]
        self.assertEqual(self.post(self.b, "upload-part" + other_query + "&offset=0", data=data).status_code, 200)
        self.assertEqual(self.post(self.b, "upload-finish" + other_query).status_code, 200)
        self.assertEqual(self.post(self.a, "upload-finish" + query).status_code, 400)
        self.assertEqual(self.post(self.a, "upload-part" + query + "&offset=1", data=data[:10]).status_code, 409)
        with patch("iis.server.REQUEST_BODY_LIMIT", 48):
            self.assertEqual(self.post(self.a, "upload?name=raw.rph", data=data).status_code, 413)
            self.assertEqual(self.post(self.a, "upload-part" + query + "&offset=0", data=data[:1]).status_code, 400)
            for offset in range(0, len(data), 48):
                part = data[offset:offset + 48]
                self.assertEqual(self.post(self.a, "upload-part" + query + f"&offset={offset}", data=part).json,
                                 {"received": offset + len(part)})
        with self.sessions.decode_slot:
            waiting = self.post(self.a, "upload-finish" + query)
        self.assertEqual(waiting.status_code, 429)
        self.assertEqual(waiting.headers["Retry-After"], "1")
        final = self.post(self.a, "upload-finish" + query)
        self.assertEqual((final.status_code, final.json["rows"]), (200, 2))
        self.assertTrue(all(item.upload is None for item in self.sessions.entries.values()))

    def test_oversized_requests_and_expired_uploads_are_bounded(self):
        self.open_workspace(self.a)
        oversized = self.post(self.a, "save", json={"name": "Large", "signals": []},
                              environ_overrides={"CONTENT_LENGTH": str(REQUEST_BODY_LIMIT + 1)})
        self.assertEqual(oversized.status_code, 413)
        start = self.post(self.a, "upload-start", json={"name": "retry.rph", "size": 200})
        self.assertEqual(start.status_code, 200)
        workspace = next(iter(self.sessions.entries.values()))
        upload = workspace.upload
        self.now += 30
        self.assertEqual(self.get(self.a, "state").status_code, 200)
        self.now += 31
        self.sessions.reap()
        self.assertTrue(upload.body.closed)
        self.assertIsNone(workspace.upload)
        self.assertIn(workspace, self.sessions.entries.values())
        self.assertEqual(self.open_workspace(self.b).status_code, 200)
        self.assertEqual(self.load(self.b, "valid.rph", [7, 8]).status_code, 200)

    def test_proxy_template_paths_and_limit(self):
        config = ElementTree.parse(ROOT / "iis" / "web.config")
        route = config.find("./system.webServer/rewrite/rules/rule[@name='EAF test backend']")
        self.assertEqual(route.find("action").get("url"), "http://127.0.0.1:8765/{R:0}")
        header = route.find("serverVariables/set")
        self.assertEqual(header.attrib, {"name": "HTTP_X_EAF_CLIENT_ADDRESS", "value": "{REMOTE_ADDR}", "replace": "true"})
        limits = config.find("./system.webServer/security/requestFiltering/requestLimits")
        self.assertEqual(int(limits.get("maxAllowedContentLength")), REQUEST_BODY_LIMIT)
        self.assertEqual(self.a.get("/eaf", base_url=ORIGIN).headers["Location"], "/eaf/")
        self.assertEqual(self.a.get("/", base_url=ORIGIN).status_code, 404)


if __name__ == "__main__":
    unittest.main()
