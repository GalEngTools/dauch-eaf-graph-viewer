"""Check the release archives and exercise the extracted Windows engine offline."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.request import ProxyHandler, Request, build_opener
from zipfile import ZipFile

from test_viewer import sample_fixture
from verify_graph_package import upload_recording


WINDOWS = "Dauch_EAF_Graph_Viewer_Windows.zip"
SOURCE = "Dauch_EAF_Graph_Viewer_Source.zip"
APP = "Dauch EAF Graph Viewer"


def verify_archives(root, version, windows_destination):
    windows_required = {
        f"{APP}/{APP}.exe", f"{APP}/engine/EAFGraphEngine.exe",
        f"{APP}/VERSION.txt", f"{APP}/LICENSE", f"{APP}/CHANGELOG.md",
    }
    source_required = {
        "LICENSE", "CHANGELOG.md", "build_windows_release.ps1", "verify_windows_release.py",
        "iis/package_release.py", "iis/requirements.txt", "iis/server.py", "iis/test_server.py",
        "iis/web.config", "docs/IIS_PROTOTYPE.md",
    }
    for filename, required in ((WINDOWS, windows_required), (SOURCE, source_required)):
        with ZipFile(root / filename) as archive:
            names = set(archive.namelist())
            assert required <= names, f"{filename} is missing: {sorted(required - names)}"
            damaged = archive.testzip()
            assert damaged is None, f"{filename} contains a damaged entry: {damaged}"
            for name in names:
                path = Path(name)
                assert path.suffix.lower() not in {".rph", ".rdp", ".rpm", ".csv"}, f"Unexpected data in {filename}: {name}"
                assert path.name.lower() not in {".env", "views.json", "annotations.json", "recording-folder.json"}, (
                    f"Unexpected local settings in {filename}: {name}"
                )
            if filename == WINDOWS:
                actual = archive.read(f"{APP}/VERSION.txt").decode("ascii").strip()
                assert actual == version, f"Expected Windows version {version}, found {actual}"
                archive.extractall(windows_destination)


def verify_engine(engine, scratch):
    log = scratch / "engine.log"
    with log.open("wb") as output:
        process = subprocess.Popen(
            [str(engine), "--no-browser", "--views", str(scratch / "settings")],
            stdout=output, stderr=subprocess.STDOUT,
        )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            found = re.search(r"^http://127\.0\.0\.1:\d+/[A-Za-z0-9_-]+/$", log.read_text(encoding="utf-8", errors="replace"), re.M)
            if found:
                break
            assert process.poll() is None, f"Packaged engine exited during startup ({process.returncode})"
            time.sleep(0.1)
        else:
            raise AssertionError("Packaged engine did not start within 30 seconds")

        opener = build_opener(ProxyHandler({}))

        def call(route, body=None):
            data = None if body is None else json.dumps(body).encode("utf-8")
            with opener.open(Request(found.group() + route, data=data), timeout=20) as response:
                payload = response.read()
                return payload if response.headers.get_content_type() != "application/json" else json.loads(payload)

        legacy = sample_fixture(("X", "Y"), [(1, 3), (2, 5), (3, 7)], [(1000 + i, 0) for i in range(3)])
        raw = sample_fixture(("X", "Y"), [(4, 9), (5, 11), (6, 13)], [(1000 + i, 0) for i in range(3)])
        visualkb = raw[:20] + b"\x08VisualKB" + raw[21:]
        first = upload_recording(found.group(), "generated-legacy.rph", legacy)
        second = upload_recording(found.group(), "generated-visualkb.rph", visualkb)
        result = call("plot", {"files": [first["id"], second["id"]], "mode": "overlay", "x": "signal",
                               "x_signal": "X", "signals": [{"name": "Y"}], "fit_degree": 1})
        assert not result["missing"], result["missing"]
        assert [(trace["x"], trace["y"]) for trace in result["traces"]] == [
            ([1, 2, 3], [3, 5, 7]), ([4, 5, 6], [9, 11, 13]),
        ]
        assert len(result["fits"]) == 2
        assert b"Dauch" in call("")
        assert len(call("plotly.js")) > 1_000_000
        assert b"PinStore" in call("cursor_tools.js")
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="Expected X.Y.Z Windows package version")
    version = parser.parse_args().version
    if not __debug__:
        parser.error("Run the release check without Python optimization.")
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="eaf-release-check-") as work:
        scratch = Path(work)
        extracted = scratch / "package"
        verify_archives(root, version, extracted)
        verify_engine(extracted / APP / "engine" / "EAFGraphEngine.exe", scratch)
    print("PASS: archive integrity, version, private data exclusions, generated legacy/VisualKB, X-Y regression and bundled assets.")


if __name__ == "__main__":
    main()
