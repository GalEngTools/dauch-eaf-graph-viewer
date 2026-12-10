"""Build the IIS deployment ZIP and its offline Windows Python wheelhouse."""
import argparse
import platform
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ASSET = "Dauch_EAF_Graph_Viewer_IIS.zip"
RUNTIME_FILES = (
    "graph_viewer.py", "rph_reader.py", "calculated_signals.py", "standard_views.py",
    "viewer.html", "cursor_tools.js", "LICENSE", "LICENSING.md", "CHANGELOG.md",
    "iis/server.py", "iis/requirements.txt", "iis/web.config", "docs/IIS_PROTOTYPE.md",
)


def build(version, destination):
    if sys.version_info[:2] != (3, 12) or sys.platform != "win32" or platform.machine().upper() != "AMD64":
        raise ValueError("Build the offline IIS package with x64 Windows Python 3.12.")
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / ASSET
    with TemporaryDirectory(prefix="eaf-iis-wheels-") as temporary:
        wheelhouse = Path(temporary)
        subprocess.run(
            [sys.executable, "-m", "pip", "download", "--only-binary=:all:", "--dest", str(wheelhouse),
             "-r", str(ROOT / "iis" / "requirements.txt")],
            check=True,
        )
        staging = destination / (ASSET + ".tmp")
        try:
            with ZipFile(staging, "w", ZIP_DEFLATED) as archive:
                for relative in RUNTIME_FILES:
                    archive.write(ROOT / relative, relative)
                for wheel in sorted(wheelhouse.glob("*.whl")):
                    archive.write(wheel, f"wheelhouse/{wheel.name}")
                archive.writestr("VERSION.txt", version + "\n")
            with ZipFile(staging) as archive:
                damaged = archive.testzip()
                if damaged:
                    raise ValueError(f"IIS archive verification failed for {damaged}.")
            staging.replace(output)
        finally:
            staging.unlink(missing_ok=True)
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "iis-release")
    args = parser.parse_args()
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", args.version):
        parser.error("--version must be X.Y.Z")
    build(args.version, args.output)


if __name__ == "__main__":
    main()
