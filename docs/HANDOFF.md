# Maintainer role and current handoff

Reviewed November 13, 2026 (America/Chicago). This is the concise continuation sheet; [README](../README.md) routes to the full technical guides.

Optional legacy RPH checks use explicit local inputs. See [fixture setup and package checks](DEVELOPMENT.md#automated-source-checks).

Desktop browser and launcher uploads verify the current engine on the connected WebSocket before sending recording data. Use the packaged verifiers from the source revision that built the Windows engine, including when checking older releases. See [architecture](ARCHITECTURE.md#components) and [validation](VALIDATION.md#desktop-recording-upload-session--2026-12-10).

The main chart now keeps at least 360 CSS pixels of plotting space. The main column scrolls to make room for reports and controls. See the [layout check](VALIDATION.md#main-chart-height--2026-12-09). The Heat aggregates chart also follows window size while its tab is active. See the [resize check](VALIDATION.md#heat-aggregates-chart-resize--2026-12-09). Reselecting the active chart tab preserves its zoom. See [validation](VALIDATION.md#active-chart-tab--2026-12-09). Rapid clicks at separate plot locations keep the current zoom. See the [pinning check](VALIDATION.md#quick-pin-placement--2026-12-09).

The main graph shows variable names on its Y axes and in a legend that moves below the plot when the window or variable labels leave too little width. **Set Y and X scale ranges** exposes independent left and right bounds above the chart. Previous and Next use numeric filename order. The sidebar starts with **Loaded recordings** collapsed. The viewer omits the Sample data and Heatmap comparison panels. See [validation](VALIDATION.md#main-graph-labels-and-recording-navigation--2026-12-09).

The left sidebar groups toggleable sample conditions under **Sample filters**. Saved views retain checkbox states, and **Delete view** removes a named selection after confirmation.

Signal statistics and Heat summary now retain small changes on large calculated baselines when computing population standard deviation. See [validation](VALIDATION.md#v16-standard-deviation-precision--2026-12-09).

The report and heatmap mean preserves a finite residual even when the intermediate floating-point sum overflows. See [validation](VALIDATION.md#v16-mean-after-overflow--2026-12-09).

X–Y curve fits also retain small variations on large calculated baselines when computing the curve and R². See [validation](VALIDATION.md#v16-curve-fit-precision--2026-12-09).

Gap classification uses original integer milliseconds across plots, heat alignment, reports, and phase checks. See [validation](VALIDATION.md#v16-recording-gap-boundary--2026-12-09).

Choosing a new X signal clears the saved-view selection and disables **Delete view** until a saved view is selected. The chart renders recorded X-axis names as literal text. See [validation](VALIDATION.md#v16-recording-navigation-and-saved-view-controls--2026-12-09).

Selecting a heat-check interval pauses active sample filters and plots the three phase currents if no Y signals are selected. Saved views retain their stored settings. See [validation](VALIDATION.md#heat-interval-navigation--2026-12-09).

An interval also adds the phase currents when the selected Y signals contain no finite values within that window.

Appearance changes retain the heat interval’s UTC zoom. Selecting a different recording resets the chart to that recording’s extent.

Heat recording checks use the entered precision for both current thresholds. See [validation](VALIDATION.md#heat-recording-checks--2026-12-09).

The v1.6 bug hunt checked report PDF rendering, view JSON transfer and packaged recording recovery. The [backlog](BACKLOG.md) records the removal of the EAF-06 sample table and CSV controls and the EAF-20 heatmap panel. See [validation](VALIDATION.md#v16-exports-and-recovery--2026-12-09).

The offline README in the Windows ZIP now follows the same sample-table and CSV controls removal.

The **Heat aggregates** workspace compares checked recordings at the heat level. It retains a per-variable aggregation method during the session and uses HeatNo as the X axis.

When both heat tags are present, valid `HeatNo` values take priority and invalid rows can use a valid `HeatNumber0LSW` value.

Filename fallback validates the complete trailing digit run against the supported heat-number range.

The [EAF-28 IIS test guide](IIS_PROTOTYPE.md) covers the login-free test deployment. The prototype isolates recordings and temporary settings by browser workspace and keeps the browser pickers. The test proxy must set the client-address header from IIS connection metadata. The landing page does not reserve a workspace. An explicit **Open workspace** action creates one. The backend bounds workspace leases and admits one upload at a time. Hosted analysis and saved views also have per-request and per-workspace limits. Verify the test site's IIS proxy and representative upload sizes before production deployment.

## Current publication and licensing

As of November 13, 2026, GitHub reports this repository public, matching the owner's publication instruction. The owner subsequently authorized MIT for original project code. See [LICENSING](../LICENSING.md); the older private-publication checks below are historical, not the current visibility. v1.1.0 includes project/Python/distribution notices and the tested X–Y runtime; earlier release assets remain unchanged.

The source reader now recognizes the VisualKB header variant reported under EAF-25. See the dated validation entry for test coverage.

Overlay traces use solid lines for every recording. The legend still shows recording names and point modes retain their per-file markers.

Sample filtering now supports inclusive ranges and a second AND condition on recorded tags or elapsed time.

EAF-08 adds a saved [stacked chart layout](USER_GUIDE.md#stack-synchronized-charts) that shares X navigation across up to four Y panels.

EAF-09 adds [elapsed-time alignment](USER_GUIDE.md#align-recordings-to-an-event) to the first recorded threshold crossing in each heat.

EAF-13 adds optional groups and search under [My saved views](USER_GUIDE.md#customize-and-save-a-view).

EAF-19 adds a [correlation matrix](USER_GUIDE.md#compare-signals-in-the-correlation-matrix) with Pearson coefficients and paired sample counts for recorded and calculated signals in one recording at a time.

The Correlation recording picker uses the main picker’s labels for matching filenames. See [validation](VALIDATION.md#v16-correlation-recording-picker--2026-12-09).

EAF-14 adds [saved grid and legend choices and chart-only PNG/JPEG downloads](USER_GUIDE.md#chart-controls). Right-only and outer-axis-only charts now draw horizontal grid lines when enabled. See [validation](VALIDATION.md#v16-chart-grid-lines--2026-12-09).

EAF-15 reduces trace conversion time for large overlays. See the [packaged overlay measurements](VALIDATION.md#eaf-15-overlay-performance--2026-12-08).

EAF-16 adds optional [polynomial fits for X–Y charts](USER_GUIDE.md#fit-a-curve-to-xy-samples).

EAF-17 adds [histograms](USER_GUIDE.md#view-a-signal-histogram) with shared bin boundaries and per-recording counts for a selected Y signal.

The histogram uses exact bin-edge labels when rounded labels would repeat. See [validation](VALIDATION.md#eaf-17-histograms--2026-12-08).

EAF-18 adds [three-signal scatter](USER_GUIDE.md#compare-three-recorded-signals) in a separate panel. The panel follows the current file selection and sample filter.

EAF-11 adds [recording search and bulk overlay controls](USER_GUIDE.md#open-and-compare-recordings) for files already loaded into the session.

Recordings that share a filename show their UTC start and a number in the picker, loaded list, and main overlay hover details.

Overlapping session refreshes now keep the recording list, picker, and chart on the latest state. See [validation](VALIDATION.md#v16-recording-refresh-order--2026-12-09).

EAF-22 adds a [heat summary](USER_GUIDE.md#review-a-heat-summary) for one recording with original UTC metadata and filtered statistics for selected recorded or calculated signals.

EAF-23 adds [daily and monthly historical reports](USER_GUIDE.md#compare-daily-or-monthly-history) with recording counts, eligible sample counts and sample-weighted trends for one selected signal.

The historical report applies the UTC date range before counting samples toward its processing limit.

EAF-24 adds [PDF export](USER_GUIDE.md#save-a-report-as-pdf) for the heat summary and historical trend table through the browser's print destination.

EAF-25 makes the recognized RPH header visible in the recording tooltip and adds [a packaged compatibility check](DEVELOPMENT.md#test-the-actual-package) for supplied legacy or VisualKB recordings. Additional layouts still need representative examples.

## Current implementation — v1.1.0

Sergio clarified that X must be a chosen recorded variable and Y another variable. v1.1.0 adds that workflow: the sidebar X button or X signal dropdown selects one horizontal tag; checkboxes select Y variables with Y-L/Y-R scales. Views persist the X tag, tooltips retain sample timestamps, and pins label the chosen variable. Pairing is within each file and sample, without sorting or interpolation.

Source checks, five-real-file browser checks, the fresh packaged engine (all 644 tags on each axis), and the native six-file drop harness passed. See the dated [v1.1.0 evidence](VALIDATION.md#v110-xy-plots--2026-11-13). Operator/local guides are updated. Historian retains organization ownership after the release handoff. Sergio end-user acceptance and the open items below remain outstanding.

Old time views load in v1.1.0. Older v1.0.x apps cannot read new X–Y views; preserve a pre-upgrade settings backup for rollback.

## Ownership and accepted baseline

Erik owns product scope and acceptance. Reporter Recreation owns implementation and packaging. Work Historian owns documentation and project-record organization following the completed publication handoff.

Originally private v1.0.0 was published at source commit `b121b18ecb78b2f718d2642738cc88cdb1c9a94f`. The annotated tag resolves to that commit. [Release](https://github.com/TheIlluminate92/dauch-eaf-graph-viewer/releases/tag/v1.0.0) includes Windows/source ZIPs and SHA256SUMS.txt. Current main may contain later documentation; those edits do not replace the v1.0.0 assets.

Historian independently checked repository privacy, source/tag identity, release metadata and remote operator documentation. Package redownloads, archive inspection and runtime tests remain the publisher's evidence in [VALIDATION](VALIDATION.md). No new runtime acceptance was performed by documentation review.

## Operate, build and recover

Use [the Sergio walkthrough](USER_GUIDE.md#walkthrough-sergios-first-comparison), [architecture](ARCHITECTURE.md), [build and test guide](DEVELOPMENT.md) and [troubleshooting/recovery](OPERATIONS.md). The settings contract is in [saved-view reference](SAVED-VIEWS.md). Read [worker instructions](../AGENTS.md) before edits.

**Save** and **Import view** now ask before replacing an existing saved name, even with an older view list open or an imported name padded with spaces. See [validation](VALIDATION.md#v16-saved-view-replacement--2026-12-09).

The standard view buttons and the saved-view picker now keep separate selections when a saved copy shares a standard view’s name. See [validation](VALIDATION.md#v16-saved-view-picker-identity--2026-12-09).

The viewer preserves a settings file with duplicate trimmed names and blocks saved-view writes until the file is repaired or moved aside. See [validation](VALIDATION.md#v16-duplicate-saved-view-names--2026-12-09).

Delete now preserves a saved view that changed in another window after it was selected. See [validation](VALIDATION.md#v16-stale-saved-view-deletion--2026-12-09).

Confirming a Save or Import replacement now applies only to the version identified by the conflict. See [validation](VALIDATION.md#v16-confirmed-saved-view-replacement--2026-12-09).

## Open work and owners

| Gap | Owner and next evidence |
|---|---|
| Sergio's end-user acceptance | Erik/Sergio: confirm real workflow and report exact release, symptoms and expected behavior. |
| Clean-machine installation and broader Windows/browser support | Implementation owner: test a defined target and record exact environment. Current evidence covers the documented build machine. |
| Code signing | Erik and implementation owner: decide distribution needs; signing is not established. |
| Repeat settings recovery and rollback | Implementation owner: use the [acceptance checklist](OPERATIONS.md#eaf-27-acceptance-checks). Packaged settings recovery, native batch loading and installer rollback passed on the Windows development PC. |
| Additional RPH formats, units/scaling | Implementation owner with site/vendor evidence: validate formats and meanings before broadening claims. |
| Future release packaging | Implementation owner: preserve notices, review the explicit root documentation list and exclude private fixtures; bind tests/hashes to the new revision. |

The [third-party notice check](VALIDATION.md#windows-third-party-notice-collection--2026-12-09) verifies which files ship in the Windows ZIP's notice folder.

Saved annotations and measurements preserve distinct cursor coordinates in the local settings folder. When showing a saved measurement, identical endpoints share a temporary pin. See [validation](VALIDATION.md#v16-annotation-pin-capacity--2026-12-09). Pins in PNG exports and process-event heat alignment remain follow-up items.

Cursor readouts, pins and saved measurements now display very small nonzero values in scientific notation. See [validation](VALIDATION.md#v16-cursor-precision--2026-12-09). UTC cursor positions also retain fractions of a millisecond at close zoom levels. See the [UTC zoom check](VALIDATION.md#utc-cursor-at-sub-millisecond-zoom--2026-12-09). The chart toolbar leaves the pin list intact. See [validation](VALIDATION.md#chart-toolbar-pin-handling--2026-12-09). Double-click reset and pin creation use the same timing. See the [double-click check](VALIDATION.md#chart-double-click-pin-handling--2026-12-09).

## Continue safely

EAF-12 loads top-level RPH files by [local modification date](USER_GUIDE.md#add-recordings-by-modification-date) from a remembered folder or the browser picker. The saved-folder workflow was tested with generated files in local Windows folders. The plant share and the original AMI Reporter date basis still need confirmation.

Save and Forget now preserve a folder setting that changed in another viewer window and ask the older page to refresh. See [validation](VALIDATION.md#v16-saved-folder-changes-across-windows--2026-12-09).

Documentation/package update, November 13, 2026: v1.0.1 includes the expanded repository README and adds a local program README, full program walkthrough and VS Code guide opener to the Windows ZIP. This incorporates the historian's documentation baseline without removing its navigation. All original v1.0.0 archive files were byte-compared and are unchanged. Fresh extraction/startup, guide links and opener checks passed; see [validation](VALIDATION.md#v101-local-program-guides--2026-11-13). The prior full runtime test evidence remains v1.0.0 evidence. The Teams announcement is a draft for Erik to send. Erik stated he will make GitHub public for the recipient; the implementation owner does not change repository visibility as part of packaging.

Read current source and changed guides, identify the affected contract, and preserve evidence dates. Update current instructions and dated evidence in the same batch. No server, controller or plant change is authorized by this repository's documentation ownership.

## Sample filtering in source — 2026-12-08

EAF-01 started with a single recorded-signal threshold and gained a range and a second AND condition in v1.3.0. See the [operator steps](USER_GUIDE.md#filter-recorded-samples) and [saved-view fields](SAVED-VIEWS.md).

Elapsed filters and plots use the original millisecond timestamps so that samples at exact inclusive boundaries match. See [validation](VALIDATION.md#v16-elapsed-time-precision--2026-12-09).

## Calculated variables in source — 2026-12-08

EAF-02 adds named arithmetic formulas as Y traces. Saved views retain their formula and styling. The [operator guide](USER_GUIDE.md#plot-a-calculated-signal) covers supported syntax and missing-data behavior.

## Signal labels and units in source — 2026-12-08

EAF-07 adds optional display labels and unit text for recorded and calculated Y signals. Named and exported views retain the overrides. Use the [operator steps](USER_GUIDE.md#customize-a-y-signals-label-and-unit) and [saved-view reference](SAVED-VIEWS.md).

## Signal statistics in source — 2026-12-08

EAF-03 adds per-recording and per-signal summaries for time and X–Y plots, including calculated signals. The statistics follow the sample filter and use the chart's finite pairs before zoom. See the [operator guide](USER_GUIDE.md#view-signal-statistics).

## Four Y axes in source — 2026-12-08

Signals can use two inner and two outer Y scales. Older two-axis settings retain their meaning. The axis editor shows outer settings after a signal is assigned, and the pin readout includes outer coordinates.

## Sample preview and CSV in source — 2026-12-08

EAF-06 adds **Sample data** below the chart and a CSV download for the active recording, signal and filter selection. Time and X–Y modes retain original sample order and UTC timestamps. See the [operator steps](USER_GUIDE.md#view-and-download-sample-data) and [validation](VALIDATION.md#eaf-06-sample-preview-and-csv--2026-12-08).

## Manual axis configuration in source — 2026-12-08

EAF-04 adds saved bounds and tick spacing for X and both Y scales. Review the [operator steps](USER_GUIDE.md#set-manual-axis-bounds-and-tick-spacing) for UTC units and reset behavior.

## Recording comparison heatmaps in source — 2026-12-08

EAF-20 adds a comparison heatmap that groups one recorded or calculated Y signal into shared time bins. The color represents the mean, and the hover shows the sample count. Existing chart, cursor and export data continue to use the original samples.

The retained heatmap engine shares the report mean calculation so opposing large values preserve smaller contributions. See [validation](VALIDATION.md#eaf-20-recording-comparison-heatmaps--2026-12-08).

Heat aggregates applies the same mean calculation to the original samples across checked recordings. See [aggregate averages](VALIDATION.md#heat-aggregate-averages--2026-12-09).

Final heat values are blank with a warning when the latest samples disagree at a shared timestamp.

## Release and RPH follow-up — 2026-12-08

GitHub has a [published v1.1.0 Windows ZIP](https://github.com/TheIlluminate92/dauch-eaf-graph-viewer/releases/tag/v1.1.0) with a matching checksum. The repository had local packaging scripts and no GitHub Actions build at audit time. One newer RPH was reported to fail. Obtain the exact error and a privately available sample before changing the reader. See the [review evidence](VALIDATION.md#release-and-compatibility-review--2026-12-08) and [diagnostic steps](OPERATIONS.md#newer-rph-fails-to-open).

## Windows updater

The versioned Windows launcher can check the latest stable GitHub release and install a matching Windows ZIP after confirmation and SHA-256 verification. The first updater-enabled release must be installed manually. Validate the in-place upgrade and restart with two versioned Windows packages before publishing.

When the GitHub API returns 404 for a private release, the launcher opens the GalEngTools release page for a signed-in download. See [the Windows update instructions](USER_GUIDE.md#update-the-windows-app).

Sergio can run [Build Windows release](DEVELOPMENT.md#build-windows-release-assets-in-github-actions) from main to prepare versioned assets for review. The run summary records the exact source commit. Release publication remains a separate maintainer step.

## Windows launcher mixed-file loading — 2026-12-09

The v1.6 acceptance check reproduced a batch failure in the published v1.4.9 Windows package. The launcher now attempts each selected file and reports rejected filenames together. A fresh local Windows package passed the mixed-file drop and subsequent-load checks. See [dated validation](VALIDATION.md#eaf-27-windows-launcher-mixed-file-loading--2026-12-09). See the later Windows rollback entry for the completed installer check. Clean Windows desktop and operator acceptance remain open.

## Windows launcher engine exit — 2026-12-09

If the local engine stops, the launcher disables session actions and tells the operator to reopen the app and reload recordings. See [launcher validation](VALIDATION.md#windows-launcher-engine-exit--2026-12-09).

When version metadata is temporarily unreadable, the launcher still starts the local viewer. See [version-file validation](VALIDATION.md#windows-launcher-version-file--2026-12-09).

The Windows packager can extract third-party notices from a deeply nested worktree. See [packaging validation](VALIDATION.md#windows-packaging-long-paths--2026-12-09).

Packaging refreshes the manual test extraction so files from an earlier ZIP cannot affect the next manual check. See [extraction validation](VALIDATION.md#windows-manual-test-extraction--2026-12-09).

The release verifier starts the engine from a fresh extraction of the Windows ZIP under test. See [verification evidence](VALIDATION.md#windows-release-archive-verification--2026-12-09).

The verifier requires Python assertions. Runs with optimization enabled stop before opening the release archives.

An incremental Windows build replaces its staged engine directory. See [rebuild verification](VALIDATION.md#windows-engine-rebuild-staging--2026-12-09).

## Windows updater checksum verification — 2026-12-09

The v1.5.0 updater reached the v1.5.1 ZIP but failed when its Windows PowerShell process could not resolve Get-FileHash. The replacement helper verifies the same release checksum with Windows .NET. If an older published helper shows this error, use the Windows ZIP from GitHub Releases to bootstrap a fixed updater.

## Windows rollback acceptance — 2026-12-09

The corrected update helper installed v1.5.1 over v1.5.0 and restarted automatically. A separate Windows rollback test started v1.5.0, reopened views saved by both versions, and preserved settings. The merged apply worker also restored v1.5.0 when the staged replacement was unavailable. See [validation](VALIDATION.md#eaf-26-and-eaf-27-windows-rollback--2026-12-09). Clean Windows desktop and operator acceptance remain open.

## Hosted recording count and formula work — 2026-12-10

The IIS viewer checks both the byte budget and the 256-recording limit before accepting another upload. Removing a recording frees its slot. Calculated results use the work budget even for constant formulas. See [source validation](VALIDATION.md#hosted-recording-count-and-formula-work--2026-12-10).

Each IIS workspace stages its own recording. The server decodes one completed recording at a time and keeps staged data available when the decoder is briefly busy. See [IIS verification](VALIDATION.md#independent-iis-upload-staging--2026-12-10).

## Desktop resource limits — 2026-12-10

Saved-folder loads cap directory entries, matching recordings, bytes read, and displayed error details. The local engine runs up to 12 concurrent request handlers and applies a 20-second inactivity timeout to accepted loopback sockets. See [validation](VALIDATION.md#desktop-resource-limits--2026-12-10).

The desktop engine also allows 20 seconds total for the request line and headers, then restores the inactivity timeout before reading the body. See [header deadline validation](VALIDATION.md#desktop-http-header-deadline--2026-12-10).

## Hosted recording metadata and chart diagnostics — 2026-12-10

IIS admission bounds the combined recording metadata sent with workspace state. Repeated state requests reuse the metadata from admission. Hosted charts retain the first 100 details per diagnostic category and report how many were omitted. See [validation](VALIDATION.md#hosted-recording-metadata-and-chart-diagnostics--2026-12-10).

## EAF-30 Dauch theme — 2026-12-11

The Windows launcher and viewer use a coordinated palette. The launcher honors Windows high contrast for its native controls. Plotly uses the viewer palette for the interactive charts and their image exports. See [validation](VALIDATION.md#eaf-30-dauch-theme--2026-12-11).

## EAF-32 Workspace tabs — 2026-12-11

The viewer separates Graph, Heat aggregates, Analysis, and Reports. Loaded recordings and signal choices remain available in each workspace. An interval selected in Analysis opens Graph at that time range. See [the operator guide](USER_GUIDE.md#move-between-workspaces) and [validation](VALIDATION.md#eaf-32-workspace-tabs--2026-12-11).
