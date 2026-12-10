"""Check recording and settings recovery against an extracted Windows engine."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from verify_graph_package import UploadRejected, upload_recording


SETTINGS_FILES = ("views.json", "annotations.json", "recording-folder.json")
SIGNALS = [{"name": "Power"}]
VIEW = {"name": "Recovery check", "signals": SIGNALS, "x": "elapsed"}


def generated_recording(value):
    header = struct.pack("<4s17xH", b"\x81\x07\x0f\x2c", 1) + b"\x05Power"
    samples = struct.pack("<IHfHf", 2, 1, value, 1, value + 1)
    timestamps = struct.pack("<HIHHIIHHI", 2, 1000, 0, 0, 0, 1001, 0, 0, 0)
    return header + samples + timestamps + b"\0" * 4


@contextmanager
def run_engine(executable, settings):
    with subprocess.Popen(
        [str(executable), "--no-browser", "--views", str(settings)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    ) as process:
        startup = Queue()
        reader = Thread(target=lambda: startup.put(process.stdout.readline()), daemon=True)
        reader.start()
        try:
            try:
                url = startup.get(timeout=20).strip()
            except Empty:
                raise RuntimeError("The packaged engine did not start within 20 seconds.") from None
            if not re.fullmatch(r"http://127\.0\.0\.1:\d+/[\w-]+/", url):
                raise RuntimeError("The packaged engine did not return a local session address.")
            origin = "http://" + urlsplit(url).netloc
            opener = build_opener(ProxyHandler({}))

            def call(route, body=None):
                data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
                request = Request(url + route, data=data,
                                  headers={"Origin": origin, "Content-Type": "application/json"})
                with opener.open(request, timeout=10) as response:
                    return json.load(response)

            yield call, url
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)
            reader.join(timeout=1)


def check_rejection(operation, expected_message=None):
    try:
        operation()
    except HTTPError as error:
        with error:
            message = json.load(error)["error"]
            assert error.code == 400 and message, "Expected a reported HTTP 400 rejection"
            if expected_message is not None:
                assert expected_message in message, f"Expected rejection containing {expected_message!r}"
    except UploadRejected as error:
        if expected_message is not None:
            assert expected_message in str(error), f"Expected rejection containing {expected_message!r}"
    else:
        raise AssertionError("The engine accepted an invalid input")


def verify_recovery(executable, root):
    settings = root / "settings"
    backup = root / "backup"
    backup.mkdir()
    recordings = root / "recordings"
    recordings.mkdir()
    first = generated_recording(12)
    second = generated_recording(22)
    (recordings / "first.rph").write_bytes(first)
    (recordings / "second.rph").write_bytes(second)
    folder_path = str(recordings)

    with run_engine(executable, settings) as (call, url):
        recording = upload_recording(url, "first.rph", first)
        selection = {"files": [recording["id"]], "signals": SIGNALS}
        original = call("plot", selection)
        check_rejection(lambda: upload_recording(url, "truncated.rph", first[:-1]))
        assert call("state")["files"] == [recording], "A rejected recording changed the loaded files"
        following = upload_recording(url, "second.rph", second)
        assert call("plot", selection) == original, "Loading another file changed the existing plot"
        assert call("state")["files"] == [recording, following], "Upload did not recover after rejection"
        saved_view = call("save", VIEW)
        context = json.dumps([selection["files"], [["Power", "left", None]], "elapsed", "", None, "single"])
        point = {"x": 0, "left": 12, "anchor": "left", "type": "linear", "xLabel": ""}
        annotation_request = {"context": context, "label": "Recovery point", "points": [point]}
        saved_annotation = call("save-annotation", annotation_request)
        assert call("save-recording-folder", {"path": folder_path}) == {"path": folder_path}

    for name in SETTINGS_FILES:
        shutil.copyfile(settings / name, backup / name)

    folder_request = {"path": folder_path, "from": "", "through": ""}

    def check_restored_settings(call):
        state = call("state")
        assert state["views"] == [saved_view] and not state["warning"], "Saved view did not reopen"
        assert state["recording_folder"] == folder_path and not state["recording_folder_warning"]
        assert not state["files"], "Recordings should not persist with settings"
        assert call("load-recording-folder", folder_request) == {"matched": 2, "added": 2, "errors": []}
        assert call("annotations", {"context": context}) == [saved_annotation], "Saved annotation did not reopen"
        assert call("plot", selection) == original, "Recovered settings changed the original plot"

    with run_engine(executable, settings) as (call, _):
        check_restored_settings(call)

    corrupt_bytes = {name: f'{{"incomplete":"{name}"'.encode() for name in SETTINGS_FILES}
    for name, damaged in corrupt_bytes.items():
        (settings / name).write_bytes(damaged)

    with run_engine(executable, settings) as (call, url):
        state = call("state")
        assert state["views"] == [] and "Original settings retained" in state["warning"]
        assert not state["recording_folder"] and "Original settings retained" in state["recording_folder_warning"]
        upload_recording(url, "first.rph", first)
        check_rejection(lambda: call("save", VIEW), "Original settings retained")
        check_rejection(lambda: call("annotations", {"context": context}), "Original settings retained")
        check_rejection(lambda: call("save-annotation", annotation_request), "Original settings retained")
        check_rejection(lambda: call("save-recording-folder", {"path": folder_path}), "Original settings retained")
        assert call("plot", selection) == original, "Damaged settings blocked independent recording use"
        for name, damaged in corrupt_bytes.items():
            assert (settings / name).read_bytes() == damaged, f"The engine modified damaged {name}"

    for name in SETTINGS_FILES:
        (settings / name).rename(settings / (name + ".damaged"))
        shutil.copyfile(backup / name, settings / name)

    with run_engine(executable, settings) as (call, _):
        check_restored_settings(call)
    for name, damaged in corrupt_bytes.items():
        assert (settings / (name + ".damaged")).read_bytes() == damaged, f"Recovery lost damaged {name}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path, help="Extracted engine/EAFGraphEngine.exe")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run the recovery check without Python optimization.")
    executable = args.engine.resolve()
    if executable.name.lower() != "eafgraphengine.exe" or not executable.is_file():
        parser.error("Choose EAFGraphEngine.exe from an extracted Windows package.")
    with TemporaryDirectory(prefix="eaf-recovery-") as directory:
        verify_recovery(executable, Path(directory))
    print("PASS: packaged engine rejected a corrupt RPH and restored views, annotations and a saved folder from backup.")


if __name__ == "__main__":
    main()
