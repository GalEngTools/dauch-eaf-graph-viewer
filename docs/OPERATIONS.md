# Troubleshooting and recovery

## Startup and loading

| Symptom | Check/action |
| --- | --- |
| Launcher cannot find/start the engine | Extract the entire ZIP. Keep `engine` beside the launcher EXE. Do not run just the EXE from inside the ZIP. |
| Version and **Check for updates** are missing | The viewer can still open recordings. If `VERSION.txt` was temporarily unavailable, reopen the launcher once it is readable. |
| Browser page no longer loads | Reopen the launcher and use **Open graph viewer**. Old local session URLs stop working when their launcher closes. |
| Launcher says the local viewer stopped | Close and reopen the launcher, then load the recordings again. Saved views remain available. |
| Recording rejected | Check it is a complete supported `.rph` file. CSV input and unknown binary layouts are not supported. Keep the original file for diagnosis. |
| A file appears only once | Identical contents are deduplicated, even with different filenames. |
| Upload stops partway through a group | Valid files already loaded remain available. Correct the failed file or load the remaining files separately. |
| Saved recording folder could not be opened | Check the full path in Windows File Explorer under the same Windows account. Verify that the mapped drive or UNC share is available and that you have read access. |
| Session is full | Remove recordings before adding more. Limits are 128 MiB per file and 512 MiB of input files per session. |
| Graph could not update / plot limit | Reduce files or selected signals. The five-million-point guard does not reduce raw data. The old chart stays hidden on failure. |
| Scatter controls are disabled | Line thickness and line shape apply to lines, not scatter-only points. |
| Missing X signal / no X–Y graph | Choose a recorded X signal and at least one Y signal. A recording lacking the selected X tag is skipped with a message. |
| Lines double back in X–Y | Lines follow sample time order; X is not sorted. Select Scatter to inspect individual pairs. |
| Pins disappeared | Check whether files, selected signals, axis assignments or X axis changed; these intentionally clear pins. Reloading the page also resets pins. |
| Pin is outside the current zoom | Its saved coordinates remain in the sidebar. Reset zoom or select a different pin. |
| Exported PNG has no pins | Pins/crosshairs are separate HTML overlays. Use the sidebar readings or a local screenshot if those must be retained. |
| Long controls are off-screen | Scroll inside the sidebar/pin list and maximize the window. The main page itself stays within the viewport. |

## Back up and recover saved views

1. Close all viewer launcher windows before making a settings backup or restoring an older file.
2. Copy `%LOCALAPPDATA%\Dauch\EAF Graph Viewer\views.json`, `annotations.json`, and `recording-folder.json` from the same folder, if present, to a dated backup. Individual JSON exports can restore one view.
3. Keep original recording files separately; they are not embedded in the view settings.

If a saved-view warning appears, the app preserves the unreadable original and refuses to save over it. Copy it somewhere safe first. Then either repair the JSON using the [saved-view reference](SAVED-VIEWS.md), restore a known-good backup, or rename the damaged file and reopen the app for a fresh list. Do not discard the only copy.

Another open viewer can save views to the same folder. Saves are locked and atomic. The browser is not a live shared editor: refresh the page to discover another window's changes, which also resets temporary pins.

If annotations fail to load, keep the unreadable file and restore a known-good `annotations.json` backup. Move the damaged file aside to start a new list while preserving it for recovery.

If a saved-folder warning appears, keep the unreadable `recording-folder.json` file and restore a known-good backup or move it aside and reopen the viewer. You can still choose a folder once in the browser.

## Roll back the application

Close the launcher, back up `views.json`, and extract the earlier known-good ZIP into a separate folder. Launch that complete folder; do not mix an older EXE with a newer engine directory. The files are portable but saved views use the same per-user settings location unless source/engine `--views` is explicitly used.

Older versions may not understand newer view fields. Preserve the new settings backup and restore the corresponding older backup if necessary. v1.1.0 reads older time-based views, but v1.0.x cannot read X–Y views (`x: signal`). Restore the pre-upgrade settings copy when rolling back to v1.0.x; keep the newer copy separately.

## Diagnose a report

Record the app release/tag, Windows and browser versions, exact error text, selected signals/axes, comparison mode, and whether the problem happens with one file or only an overlay. Include a view JSON when appropriate; it contains configuration, not the recording samples. Keep RPH files and screenshots with real values in an approved private location.

The service does not maintain a persistent activity log. For startup diagnostics, a maintainer can run the bundled `engine\EAFGraphEngine.exe --no-browser --views <test-folder>` from a terminal. Keep its local session URL private while the process is running. Closing the terminal-launched engine is the maintainer's responsibility; the normal Windows launcher manages its own engine automatically.

## Newer RPH fails to open

First note the exact viewer release and error text. Record the producer version if available. Try one previously accepted recording in the same extracted viewer to distinguish an input-specific failure from a launcher or engine problem. Keep the rejected file unchanged in an approved private location.

The viewer validates the binary layout before plotting. If only the newer file fails, use the error and a privately available sample to compare its header, counts, row widths, timestamp layout and footer with the [implemented format](ARCHITECTURE.md#observed-rph-layout). Confirm the format against an independent export or vendor reference before broadening the reader. The [published v1.1.0 Windows ZIP](https://github.com/TheIlluminate92/dauch-eaf-graph-viewer/releases/tag/v1.1.0) is the verified build for this comparison.

## EAF-27 acceptance checks

Start with the freshly extracted Windows ZIP. From the repository checkout, run the packaged-engine check with the development Python:

```powershell
.\.venv\Scripts\python.exe verify_graph_recovery.py '.\outputs\graph-extracted-release\Dauch EAF Graph Viewer\engine\EAFGraphEngine.exe'
```

The check uses generated recordings and a temporary settings folder. It loads a valid file, rejects a truncated file while keeping the original plot available, and loads another valid file. It verifies that views, annotations and the saved folder survive a restart. It then checks that the engine preserves unreadable JSON byte for byte, and that copying back the saved settings restores the same view, annotation and recording folder. The check reopens the recordings from the saved folder because the recording data lives outside the JSON settings.

| Remaining check | Evidence to record |
| --- | --- |
| Native launcher mixed-file batch | Passed on the Windows development machine using the packaged launcher and generated files. Both good recordings loaded and the warning named the corrupt file. The picker re-enabled and a later drop loaded. See [dated validation](VALIDATION.md#eaf-27-windows-launcher-mixed-file-loading--2026-12-09). |
| Clean Windows and browser coverage | Start with a clean Windows profile on the team's supported Windows build. Extract the ZIP and exercise load, compare, save, reopen and export in Edge and any other browser the team supports. Record the actual OS/browser versions and each result. |
| Installer rollback | Passed on the development Windows PC with disposable installs and isolated settings. The v1.5.0 launcher reopened after rollback, and the apply worker restored the prior installation when the staged replacement was unavailable. See [validation](VALIDATION.md#eaf-26-and-eaf-27-windows-rollback--2026-12-09). |
| Operator acceptance | Have Erik and Sergio repeat the recording and report workflow with an approved site recording. Record the app version, expected and actual results, and any reproducible failure. |
