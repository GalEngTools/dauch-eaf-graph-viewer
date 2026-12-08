# Changes

## v1.4.9 — 2026-12-08

### Reports

- **EAF-22 — Individual heat summary.** Review a recording's original UTC bounds, duration, row count and gaps together with filtered statistics for selected recorded or calculated signals.
- **EAF-23 — Daily and monthly trends.** Compare one Y signal across included recordings. Group by the first UTC sample of each recording and apply an inclusive date range. The report shows contributing recordings, eligible samples and a sample-weighted mean.
- **EAF-24 — PDF reports.** Save a heat summary or historical trend table through the browser's PDF destination. The print preview includes its report scope, filters and warnings, and repeats table headings across pages.

### Compatibility and release checks

- **EAF-25 — RPH compatibility.** See the recognized legacy or VisualKB header on a recording's filename tooltip. The package verifier can check a supplied RPH file's signal values, UTC timestamps and gap handling. Additional layouts still need representative files.
- **EAF-26 — Windows release builds.** The GitHub Actions build can package a selected version from `main`, test the extracted engine, and produce the Windows ZIP, source ZIP and SHA-256 manifest for a maintainer to publish. The private-repository update check still opens the signed-in version of GitHub Releases.
- **EAF-27 — Recovery verification.** The packaged engine was checked for rejecting a corrupt recording, preserving damaged settings, and restoring saved views, annotations and the saved recording folder from a backup. Fresh-machine and operator acceptance remain tracked.

EAF-21 RDP and RPM support is waiting on format evidence. App tabbing and organization is tracked under EAF-32 for finalization.

## v1.4.0 — 2026-12-08

### Compare recordings

- **EAF-08 — Synchronized charts.** Stack up to four Y-axis panels with a shared X range and independent Y scales. Save the layout with a view.
- **EAF-09 — Event alignment.** Align elapsed-time plots to the first rising or falling threshold crossing on a recorded signal in each heat. Sample tooltips and exports preserve their original timestamps.
- **EAF-10 — Annotations and measurements.** Save a named cursor point or the signed differences between two pins. Reopen the matching recordings and chart selection to recover them.
- **EAF-11 — Recording management.** Search by filename and include or exclude matching recordings together in overlay mode.
- **EAF-12 — Date-based file loading.** Choose a folder once or remember a local or network folder. On request, load top-level RPH files within an inclusive range of local modification dates. A failed file is reported alongside any successful loads. Site-share access and AMI Reporter's original date rule still need verification.
- **EAF-13 — Saved-view groups.** Add optional groups and search by view or group name. JSON import and export retain the group.
- **EAF-14 — Chart styling and image export.** Save grid and legend preferences. Export the current chart as PNG or JPEG at 1×, 2×, or 3×. Images exclude cursor pins and saved annotations.
- **EAF-15 — Overlay performance.** Reuse validity masks and convert large overlay traces with array operations. Sample values, gaps, and plot responses matched the prior implementation in regression checks.

### Analyze selected samples

- **EAF-16 — Curve fitting.** Add per-recording linear, quadratic, or cubic overlays to X–Y plots. Each fit uses eligible pairs within the observed X range and reports R² and sample count.
- **EAF-17 — Histograms.** Compare one Y signal across recordings using shared bin boundaries and per-recording sample counts.
- **EAF-18 — Three-signal scatter.** View recorded X and Y values with a third signal encoded as color, or rotate a 3D plot of all three. The panel uses filtered same-sample triplets and shows original sample numbers and UTC timestamps.
- **EAF-19 — Correlation matrix.** Inspect Pearson coefficients and finite pair counts for up to 12 recorded or calculated Y signals in one recording at a time.
- **EAF-20 — Heatmap comparisons.** Compare mean values and eligible sample counts for one Y signal across recordings using shared time bins and a common color scale. The heatmap follows the active filter and elapsed-time event alignment. Empty intervals stay blank.

### Documentation and packaging

- Added AMI Reporter coverage mapping and updated the operator guide for the new analysis and comparison workflows. IIS, the final bug hunt, and full Dauch theming remain finalization items.
- Both ZIPs include this changelog and the project license. The Windows ZIP also includes the offline guide and bundled dependency notices.

## v1.3.0 — 2026-12-08

- Recording overlays now use solid lines for all files.
- Sample filters support inclusive ranges and a second condition joined by AND.
- The versioned Windows launcher adds **Check for updates**. The private GalEngTools repository uses the signed-in browser release page for downloads.
- Release validation covered generated legacy and VisualKB recordings, the native launcher drop handler, and packaged Microsoft Edge checks.

## v1.2.0 — 2026-12-08

- Added sample filters, calculated Y signals, and per-recording signal statistics.
- Added exact manual axis bounds and tick spacing and support for four independent Y axes.
- Added sample preview and CSV export for recorded and calculated signals.
- Added custom display labels and units and support for observed RPH recordings with a VisualKB header.
- Published Windows and source ZIPs with a SHA-256 manifest and bundled license notices.

## v1.1.0 — 2026-11-13

- Added true X–Y plotting: choose one recorded signal for X and one or more for Y, with left/right Y scales. Switching from time to a signal starts in Scatter.
- Saved/imported/exported views retain the X signal. Existing time views still load; v1.0.x cannot read the new X–Y view mode.
- Paired values preserve sample/file identity, gaps and missing values. Hover includes the original timestamp; pins use the chosen X label.
- Included source and packaged checks for all 644 X columns, multiple recordings, all plot styles, persistence and invalid requests.
- Disabled the redundant Plotly resize handler and capped long Y descriptions to preserve the viewport.
- Updated the local README and walkthrough for choosing X/Y and rollback compatibility.

### Licensing maintenance included (2026-11-13)

The project now has an MIT license. The v1.1.0 Windows/source ZIPs include it; Windows packaging also collects the matching Python license and available dependency notices. Existing v1.0.0/v1.0.1 releases remain immutable. See [LICENSING.md](LICENSING.md). The licensing change itself does not alter runtime behavior; prior release assets remain unchanged.

## v1.0.1 — 2026-11-13

- Bundled a program-specific local README and full walkthrough as Markdown, including controls, features, saved views, pins, comparison workflow and troubleshooting.
- Added an Open Guides in VS Code shortcut; VS Code remains optional for running the viewer.
- Expanded the repository README with the first-review workflow and chart-control reference.
- Packaging now includes current root instructions and local guides in the appropriate archives. Runtime application files are unchanged from v1.0.0.

### Historian documentation included

- Added current maintainer handoff, repository worker instructions, saved-view field reference and dated Historian standards review.
- Updated ownership/navigation and linked recovery instructions to the settings contract.
- Application code and v1.0.0 release assets are unchanged.

## v1.0.0 — 2026-11-13

First documented private GitHub release of the Windows RPH graph viewer.

- Windows file-drop launcher with a bundled local engine and Dauch browser interface.
- All recorded signals, five starter SmartArc views, editable/reusable views, multiple recording overlays and individual navigation.
- Lines/scatter/both, adjustable line thickness, elapsed/UTC axes and mouse-wheel zoom.
- Crosshair coordinates with up to ten pins, individual removal, clear-all and return-to-live controls.
- Fixed plot/resize races, stale graph display, unsafe trace identifiers, right-only-axis pinning, view validation and launcher failure cleanup.
- Added source, packaged-engine, native drop-event and browser validation evidence, plus operating, build, troubleshooting and recovery documentation.

Known scope: pins are temporary and excluded from PNG exports; CSV input belongs to the separate predecessor workflow; unsupported RPH layouts are rejected rather than guessed.
