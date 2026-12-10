# Development and release

## Verified environment

The release was built and tested on x64 Windows, OS build `10.0.26300.0`, with Python `3.12.14`, Node `24.22.1`, and the installed .NET Framework compiler at `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe` (file version `14.8.10001.0`). Browser interaction tests used Microsoft Edge on that machine. No clean Windows VM or broad Windows/browser compatibility matrix was completed.

Pinned Python dependencies are in `requirements-graph.txt`: NumPy `2.3.5`, Plotly `7.1.0`, PyInstaller `6.22.3`. Node is used only for the pin regression tests. The Windows runtime ZIP bundles Python and Python dependencies; users need the Windows .NET Framework runtime and a browser for the launcher/UI.

## Run from source

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-graph.txt
.\.venv\Scripts\python.exe graph_viewer.py
```

Optional engine arguments: recording paths as positional arguments, `--no-browser` to print the URL without opening it, and `--views <folder>` to isolate test settings. Never use the user's normal saved-view folder for destructive test fixtures.

## Automated source checks

```powershell
.\.venv\Scripts\python.exe -m unittest test_viewer -v
node test_cursor_tools.cjs
```

Nine Python methods use recordings generated from scratch. Two more require the private real RPH fixtures and explicitly skip when unavailable. To run all eleven, set `EAF_RPH_DIR` to the local folder containing `Hoeganaes23215.rph` through `Hoeganaes23219.rph`, then repeat the Python command. The default fixture folder is the current user's Downloads folder. Do not commit those recordings.

The X–Y tests cover sample/file pairing, duplicate and decreasing X, gaps, missing/nonfinite values, timestamps and legacy views. The tests validate parsing/corruption, gaps and overlays, HTTP boundaries, saved-view validation and persistence, external view changes, all presets against real tags, and stable file styles/trace IDs. The Node suite validates coordinate math, the ten-pin cap, immutability, ID reuse, context changes, clicks, drags, double-clicks and cancellation. It does not replace browser testing.

## Build and package

```powershell
.\build_graph_viewer.ps1
.\.venv\Scripts\python.exe package_graph_viewer.py
```

The build produces `release\graph-final\Dauch EAF Graph Viewer\`, containing the launcher and `engine` folder. The packager writes the Windows ZIP and source ZIP, checks ZIP integrity, and extracts the Windows ZIP into `outputs\graph-extracted-release\` for release testing. Build in a clean checkout for a release so old files cannot linger in output folders.

The Windows packager uses extended-length paths for local staging and extraction. Third-party notices keep their directory structure in the ZIP even when an extracted path in a nested checkout exceeds 260 characters.

Packaging replaces `outputs\graph-extracted-release\` with the current Windows ZIP contents. Keep test evidence and reusable files outside that generated directory.

Rebuilding replaces the generated `engine` folder in the staged app. Runtime files left behind by an older build no longer carry into the Windows ZIP.

The published v1.0.0 Windows ZIP contains the exact application bytes tested in the browser and fresh-extraction checks. Its source ZIP also includes this documentation. The repository adds portable fixture discovery and documentation after the runtime build; no runtime code changed afterward.

Starting with v1.4.0, both ZIPs include the complete changelog. Check that the Windows README opens the bundled `CHANGELOG.md` and that both copies match the release checkout.

Starting with v1.0.1, packaging refreshes the Windows ZIP's local `README.md` from `docs/PROGRAM-README.md` and builds `PROGRAM-GUIDE.md` from the operator guide plus operator-facing recovery instructions. It also copies `Open Guides in VS Code.cmd`. Check both Markdown files' relative links and headings in the extracted package. The program README links deliberately target package-local filenames, so check them in the package rather than treating `docs/PROGRAM-README.md` as a repository navigation page. Source ZIPs include `AGENTS.md` and the guide opener as well as the full docs folder.

## Test the actual package

To check one or more local recordings with either known RPH header, pass `--recording` once per file:

```powershell
.\.venv\Scripts\python.exe verify_graph_package.py '.\outputs\graph-extracted-release\Dauch EAF Graph Viewer\engine\EAFGraphEngine.exe' --recording 'D:\Private Recordings\example.rph'
```

The check compares the packaged engine's header classification, UTC times, gaps and every signal on both X and Y with the source reader. It verifies a truncated upload is rejected and leaves the supplied file untouched. Keep private examples out of Git and the ZIPs.

With the private `Hoeganaes23217.rph` fixture available:

```powershell
.\.venv\Scripts\python.exe verify_graph_package.py '.\outputs\graph-extracted-release\Dauch EAF Graph Viewer\engine\EAFGraphEngine.exe'
```

This launches the bundled engine, uploads the real recording and five modified comparison variants, plots every one of the 644 signals on Y and as X, checks individual and overlaid presets, checks X–Y pairing/metadata, line thickness/chart modes, rejects truncation, and restarts to verify saved views. The variants derive from real plant data and remain private local test inputs; they are never release assets.

For the launcher drop integration, compile `test_graph_drop.cs` **beside the extracted launcher** because the launcher resolves `engine` relative to its application base directory:

```powershell
$appFolder = Join-Path $PWD 'outputs\graph-extracted-release\Dauch EAF Graph Viewer'
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe "/out:$appFolder\DropCheck.exe" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll test_graph_drop.cs
$recordingPaths = Get-ChildItem -LiteralPath $env:EAF_RPH_DIR -Filter '*.rph' | Select-Object -First 6 -ExpandProperty FullName
& "$appFolder\DropCheck.exe" "$appFolder\Dauch EAF Graph Viewer.exe" "$PWD\outputs\drop-test-settings" @recordingPaths
```

Use distinct recording contents. The harness compares the loaded file count and filenames with the paths passed. For the mixed-file regression, add `--mixed` after the settings path and pass four distinct fixture paths in this order: valid legacy RPH, corrupt RPH, valid VisualKB RPH, and a separate valid RPH for the next drop. The harness reads and closes the Windows warning, verifies both valid files from the batch appear, checks that the picker re-enables, and drops the fourth file. Use `--startup-mixed` with a malformed filename as the second argument to exercise the startup batch. It injects WinForms drag events and runs the real launcher/engine; it is not a physical mouse-drag test. It opens browser tabs through the normal launcher behavior. The harness must not ship in release assets.

For the engine-exit regression, pass `--engine-exit` after the isolated settings path in place of the recording arguments. The harness waits for a live session, ends only the engine it launched, and checks the disabled launcher actions, drop rejection, and recovery message.

For the version-file regression, pass `--locked-version` after the isolated settings path and before the generated recording paths. The harness locks `VERSION.txt` during launcher construction, then checks that the launcher holds back the update control and accepts a recording drop.

## Browser acceptance checks

Use an isolated `--views` folder and the packaged engine. Verify five-file overlays and each starter view; add ten pins and reject the eleventh; remove/select/clear pins; test Live cursor; zoom/pan/reset; ensure drag and double-click do not add pins. Verify exact captured values remain unchanged across zoom, thickness and chart-style changes.

Check right-only and dual-axis views, UTC and elapsed time, signal-based X (including a missing X), file navigation/filtering, empty selections, missing signals, and error messages. Rapidly change chart styles and filters to check stale-render handling. Deliberately exceed the plot limit and verify the old chart is hidden. Check no page overflow at the intended display size and inspect browser errors. Capture a screenshot locally; do not publish screenshots containing real plant data by default.

## Build Windows release assets in GitHub Actions

In the GalEngTools repository, open **Actions → Build Windows release → Run workflow**. Choose the default **main** branch and enter the intended version as `X.Y.Z`, without a leading `v`. The run builds the exact main commit selected at dispatch. After it succeeds, check **Summary** for the commit and checksums and download **Dauch-EAF-Graph-Viewer-vX.Y.Z-…** under **Artifacts**.

The artifact contains `Dauch_EAF_Graph_Viewer_Windows.zip`, `Dauch_EAF_Graph_Viewer_Source.zip` and `SHA256SUMS.txt`. The workflow builds and tests the package without creating a tag or publishing a GitHub release. The workflow's narrow pull request check uses version `0.0.0` and keeps its output off the release artifact list.

Changes to `graph_viewer.py`, `test_viewer.py`, `EAFGraphViewer.cs`, or `test_graph_drop.cs` trigger the pull request build check, including when the browser HTML and packaging scripts are unchanged. Run the native harness on a Windows desktop for launcher behavior checks.

For the same build steps locally, start in a clean checkout with Python dependencies installed in `.venv` and Node on PATH. Run `.\build_windows_release.ps1 -ReleaseVersion X.Y.Z`. The script runs the source suite and Node cursor checks, builds the versioned launcher, verifies both ZIPs, and starts the extracted engine with generated legacy and VisualKB recordings. The two optional private-fixture tests skip in this path. The automated engine check complements the browser, native launcher, and clean-machine acceptance checks for a release.

The release verifier runs the engine from a temporary extraction of the Windows ZIP it checks. The checkout extraction under `outputs\graph-extracted-release\` is available for manual checks.

Run release verification with Python optimization disabled so its assertions run. Omit `-O` and unset `PYTHONOPTIMIZE` for the build session.

## Publish a release

Review staged files for recordings, generated output, secrets, and local paths. Commit source/docs, tag the tested revision, and upload the Windows ZIP, source ZIP and a SHA-256 manifest to a GitHub release under the authorized repository visibility. Verify the remote commit, release tag, uploaded sizes and downloaded checksum. Record any code-versus-runtime differences in the release notes. Keep original ZIPs for rollback.

For a dual IIS and Windows release, use the same tested commit for both packages. From x64 Windows Python 3.12, run `python -m iis.package_release --version X.Y.Z` to create the IIS ZIP with the offline wheelhouse. Extract it into an empty directory, install from its bundled wheels, and complete the [IIS test guide](IIS_PROTOTYPE.md). Add the IIS ZIP digest to the release SHA-256 manifest without changing the Windows asset name. The GitHub release should carry both platform ZIPs under the same version tag.

## Publish an updater-compatible release

For a release tagged `vX.Y.Z`, build with `.\build_graph_viewer.ps1 -ReleaseVersion X.Y.Z` before running the packager. Upload the existing Windows ZIP name and `SHA256SUMS.txt` to the stable GitHub release. The manifest must include the Windows ZIP filename and its SHA-256. Windows update acceptance should exercise declining the prompt, checksum rejection, restart, saved views, and recovery after a locked installation.
