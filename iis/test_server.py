import unittest
from pathlib import Path
from xml.etree import ElementTree

from graph_viewer import MAX_FILE
from iis.server import ROOT, Workspaces, create_app
from test_viewer import sample_fixture

ORIGIN = "https://eaf-test.example"


class IisViewerTests(unittest.TestCase):
    def setUp(self):
        self.now = 10
        self.sessions = Workspaces(idle_seconds=60, limit=2, clock=lambda: self.now)
        self.app = create_app(ORIGIN, self.sessions)
        self.app.testing = True
        self.a = self.app.test_client()
        self.b = self.app.test_client()
        self.addCleanup(self.cleanup_workspaces)

    def cleanup_workspaces(self):
        self.now += 61
        self.sessions.reap()

    def get(self, client, path=""):
        return client.get("/eaf/" + path, base_url=ORIGIN)

    def post(self, client, path, **kwargs):
        return client.post("/eaf/" + path, base_url=ORIGIN, headers={"Origin": ORIGIN}, **kwargs)

    def load(self, client, name, values):
        recording = sample_fixture(("Power",), [(value,) for value in values], [(1000, 0), (1001, 0)])
        return self.post(client, "upload", query_string={"name": name}, data=recording)

    def test_two_anonymous_sessions_isolate_data_and_settings(self):
        self.assertEqual(self.get(self.a, "state").status_code, 410)
        landing = self.get(self.a)
        cookie = landing.headers["Set-Cookie"]
        for flag in ("Path=/eaf/", "Secure", "HttpOnly", "SameSite=Strict"):
            self.assertIn(flag, cookie)
        self.assertIn(b'data-hosted="true"', landing.data)
        self.assertEqual(self.get(self.b).status_code, 200)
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
        self.get(self.a)
        self.assertEqual(self.load(self.a, "good.rph", [1, 2]).status_code, 200)
        self.assertEqual(self.post(self.a, "upload?name=bad.rph", data=b"truncated").status_code, 400)
        self.assertEqual([item["name"] for item in self.get(self.a, "state").json["files"]], ["good.rph"])
        for origin in (None, "https://other.example"):
            headers = {"Origin": origin} if origin else {}
            response = self.a.post("/eaf/save", json={"name": "Other"}, base_url=ORIGIN, headers=headers)
            self.assertEqual(response.status_code, 403)
        for route in ("save-recording-folder", "load-recording-folder"):
            self.assertEqual(self.post(self.a, route, json={}).status_code, 404)
        self.assertEqual(self.get(self.a, "state").json["views"], [])
        self.assertEqual(self.post(self.a, "upload?name=big.rph", data=b"x",
                                   environ_overrides={"CONTENT_LENGTH": str(MAX_FILE + 1)}).status_code, 413)

    def test_idle_cleanup_and_workspace_limit(self):
        self.get(self.a)
        self.get(self.b)
        c = self.app.test_client()
        self.assertEqual(self.get(c).status_code, 503)
        old = [Path(item.directory.name) for item in self.sessions.entries.values()]
        self.now += 61
        self.assertEqual(self.get(self.a, "state").status_code, 410)
        self.assertTrue(all(not path.exists() for path in old))
        self.assertEqual(self.get(c).status_code, 200)

    def test_proxy_template_paths_and_limit(self):
        config = ElementTree.parse(ROOT / "iis" / "web.config")
        route = config.find("./system.webServer/rewrite/rules/rule")
        self.assertEqual(route.find("action").get("url"), "http://127.0.0.1:8765/{R:0}")
        limits = config.find("./location/system.webServer/security/requestFiltering/requestLimits")
        self.assertEqual(int(limits.get("maxAllowedContentLength")), MAX_FILE)
        self.assertEqual(self.a.get("/eaf", base_url=ORIGIN).headers["Location"], "/eaf/")
        self.assertEqual(self.a.get("/", base_url=ORIGIN).status_code, 404)


if __name__ == "__main__":
    unittest.main()
