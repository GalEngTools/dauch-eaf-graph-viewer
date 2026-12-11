# Project history and handoff

## EAF-28 IIS prototype — 2026-12-10

Added a login-free hosted adapter and a dedicated IIS test-site configuration. The prototype reuses the viewer and recording engine and gives each browser session a temporary workspace. The prototype creates a workspace after an explicit same-origin action and prevents the viewer from being framed. It enforces an absolute workspace lease and a per-address allowance. It checks the remaining recording capacity before reading upload bodies and admits one upload at a time. Hosted charts count gap placeholders and hover data before rendering, and hosted analysis and saved views have separate resource limits. See the [IIS test guide](IIS_PROTOTYPE.md).

## Purpose and scope changes

On 2026-12-10, desktop browser and launcher uploads began verifying the engine on the upload connection before transferring recordings.

The project began as a request to repair and explain a Python utility module and EAF analysis notebook using six supporting CSVs. It expanded into a Dauch-themed Windows drag-and-drop report program with readable results. That CSV reporting workflow is the predecessor, not this repository's runtime.

The next request changed the primary input to RPH recordings and clarified the product as a graph viewer for Sergio: all available signals, reusable views, multiple recordings, overlaid comparisons and independent cycling. The supplied RPH proved to be binary, rather than the CSV-like format initially expected.

Five starter views were then added for SmartArc review. Subsequent requests added finer/adjustable lines, crosshairs with both axes and time, a viewport-filling layout, mouse-wheel zoom, scatter plotting and finally up to ten locked points. The user explicitly requested a detailed bug hunt and testing of the packaged application before delivery.

On 2026-11-13 the user requested GitHub publication with all documentation and a check-in with the local historian. The repository was initially private and later made public under the owner’s instruction; recording files and derived plant data are kept out of Git and release assets.

On 2026-12-08, a newer recording reproduced the signal-count failure. The source reader gained support for its VisualKB header variant.

On 2026-12-08, the viewer switched to solid lines for all overlaid recordings.

EAF-01 gained inclusive ranges and a second AND condition on 2026-12-08.

On 2026-12-08, EAF-16 added linear, quadratic, and cubic fits to X–Y charts. Each fit uses the active filter and finite sample pairs from one recording and Y signal. The fit setting can be saved in a view.

On 2026-12-08, EAF-17 added an optional histogram panel. It counts eligible samples for one Y signal with bin boundaries shared across recordings.

On 2026-12-09, the histogram gained exact axis labels when the rounded labels coincide.

On 2026-12-08, EAF-18 added color-coded X–Y and rotating 3D scatter for three recorded signals, with sample number and original UTC in point tooltips.

On 2026-12-08, EAF-19 added a Pearson correlation matrix with per-cell sample counts for 2 to 12 recorded or calculated Y signals.

On 2026-12-09, the Correlation recording picker adopted the main picker’s labels for matching filenames. See [validation](VALIDATION.md#v16-correlation-recording-picker--2026-12-09).

On 2026-12-08, EAF-22 added an in-viewer summary for one recording, including the original recording bounds and signal statistics for the active sample selection.

On 2026-12-08, EAF-23 added historical reports for one signal across loaded recordings, grouped by day or month of first UTC sample.

Historical reports now apply the UTC date range before enforcing the sample budget.

On 2026-12-08, EAF-24 added print-ready heat summaries and historical trend tables that the browser can save as PDF.

Heat summary and its PDF now identify same-name recordings with their disambiguated recording labels.

On 2026-12-08, EAF-25 exposed the recognized legacy or VisualKB RPH header and extended the Windows package verifier to use local examples of either.

## Current handoff

The primary product is the Windows RPH viewer. The entry point is `EAFGraphViewer.cs`; its service is `graph_viewer.py`. See DEVELOPMENT for source/build/test instructions and VALIDATION for the completed evidence. Runtime data remains local, saved views use the per-user application directory, and pins are session-only overlays.

The original CSV notebook/report tools remain in the originating local workspace. They were regression-tested there but are not shipped as part of the graph viewer. The viewer does not support CSV input. Some multi-file RPH tests included derived variants.

The local Work Historian accepted documentation/project organization after verifying the private v1.0.0 publication at `b121b18ecb78b2f718d2642738cc88cdb1c9a94f`. Reporter Recreation retains implementation ownership. Use [current handoff](HANDOFF.md) for responsibilities and next actions, and [the dated standards review](HISTORIAN-REVIEW-2026-11-13.md) for the subsequent documentation changes. Local portfolio records link this repository rather than duplicate its technical handbook.

## November 13, 2026 — local README editing draft

At Erik's request, Reporter Recreation expanded the README for editing in VS Code, adding the first-review workflow, standard-view summary, controls and saved-view instructions. The draft was reconciled with the historian's published documentation commit `29c5b757617e0b8f3bba5e7155ac1f6e73aac5f9`; historian navigation and reference links were retained. It was subsequently included in v1.0.1 alongside local Markdown program guides in the download package. The package adds a VS Code guide opener and does not change the app runtime. Scoped checks are recorded in VALIDATION; the Teams announcement remains a draft for Erik to send.

## Future work must preserve

- Raw readings and recording gaps; no invented units, scale conversions or fault thresholds.
- The distinction between cursor coordinates and actual sample tooltips.
- Safe chart context changes, stable file styles, and serialized Plotly updates.
- Atomic saved-view persistence and preservation of damaged original settings.
- Runtime package validation in addition to source checks.
- Private fixture handling: modified real recordings remain sensitive source data.

Potential extensions such as persisted annotations, including pins in image exports, event-based heat alignment, and additional RPH formats are not implemented or promised by this release.


## November 13, 2026 — X–Y plotting, v1.1.0

Sergio clarified that choosing X versus Y means one recorded variable on the horizontal axis and another on the vertical axis. Added a single X tag selector, Y checkboxes with left/right scales, default Scatter on entering X–Y, sample-paired traces and timestamps, variable-aware cursor/pin labels, and saved/exported X selections. Time-based starter views remain available.

The bug hunt covered same-row pairing, nonmonotonic/duplicate X, missing/nonfinite values, gaps, file isolation, persistence, zoom/pins, stale errors and rapid display changes. The clean Windows build passed source, browser, packaged-engine checks for all recorded axes and an automated native drop check that included a derived variant. Updated the packaged program guides and included the historian's project/Python/distribution notice collection. See VALIDATION for scope and limits. The user-authorized public GitHub release is a new immutable version; prior releases remain intact.

## Sample filtering in source — 2026-12-08

The viewer gained an optional per-sample threshold rule on a recorded tag. Time and X–Y plots preserve sample order and show gaps at excluded rows. Named and exported views carry the applied rule. See the [operator guide](USER_GUIDE.md#filter-recorded-samples).

## v1.6 elapsed-time precision — 2026-12-09

Elapsed-time calculations now subtract integer milliseconds before converting to minutes. This keeps inclusive filter boundaries consistent with the plotted sample, hover metadata, and report durations. See [validation](VALIDATION.md#v16-elapsed-time-precision--2026-12-09).

## Calculated variables in source — 2026-12-08

Added arithmetic formulas on recorded tags. The engine computes each trace by sample and recording, preserves missing values and gaps, and stores the formula in the saved view.

## Signal labels and units in source — 2026-12-08

EAF-07 adds per-Y display labels and units to the chart, statistics, and saved views. Recorded tag identity, formulas and numeric scale remain the same. See the [validation record](VALIDATION.md#eaf-07-signal-labels-and-units--2026-12-08).

## Signal statistics in source — 2026-12-08

Added an on-demand chart table for sample count, minimum, maximum, mean, population standard deviation and final valid value. The table respects sample filtering and reports each trace independently in recording order.

## Four Y axes in source — 2026-12-08

Added two optional outer scales for recorded and calculated signals. Saved views retain scale assignments and bounds. Pins capture coordinates for the visible scales.

## Sample preview and CSV in source — 2026-12-08

EAF-06 added a bounded sample preview and full CSV attachment for the current recording, signal and filter selection. The CSV includes one row per eligible time or X–Y sample pair, including calculated Y traces. The published v1.1.0 assets retain their original feature set.

## Manual axes in source — 2026-12-08

Added optional manual bounds and tick spacing for all three axes. Settings persist in named and exported views. The X entry resets when the X mode or tag changes.

## AMI Reporter comparison and follow-up

A later project discussion compared the viewer with an AMI Reporter archive described as a compiled Windows program, a DLL and a manual. The comparison identified overlapping RPH trend and X–Y plotting workflows and reusable configurations. It proposed adding several analysis and reporting capabilities. The archive and screenshots were unavailable for independent review, so the product comparison is based on the discussion summary.

The discussion also reported one RPH open error after a change to the software that generates the files and asked where to get the first automated Windows build. The exact error and recording were unavailable for this review. See the [release and compatibility evidence](VALIDATION.md#release-and-compatibility-review--2026-12-08) for the verified download and current limits.

On 2026-12-08, the Windows launcher gained a release update check with an explicit install prompt, checksum verification, and restart.

## GalEngTools migration — 2026-12-08

The EAF repository moved to GalEngTools and became private. The Windows launcher opens the organization’s Releases page for downloads that require a GitHub sign-in. See [validation](VALIDATION.md#galengtools-release-candidate--2026-12-08).

## Synchronized charts in source — 2026-12-08

EAF-08 adds an optional layout that stacks occupied Y axes into separate panels with one horizontal range. Saved views retain the chart layout.

## Event alignment in source — 2026-12-08

EAF-09 can align recordings by the first qualifying threshold crossing and retains the alignment rule in a saved view.

## Saved-view organization in source — 2026-12-08

EAF-13 adds searchable saved-view groups. The optional group travels with exported JSON, and existing views appear under Ungrouped.

## v1.6 saved-view replacement — 2026-12-09

Save and import now check the current settings under the shared file lock before prompting to replace a named view. See [validation](VALIDATION.md#v16-saved-view-replacement--2026-12-09).

## v1.6 saved-view picker identity — 2026-12-09

The page tracks whether the applied view came from a standard button or the saved-view picker. The picker uses the exact saved name through search and refresh. See [validation](VALIDATION.md#v16-saved-view-picker-identity--2026-12-09).

## v1.6 duplicate saved-view names — 2026-12-09

The engine checks the whole settings list for duplicate trimmed names before Save or Delete can replace it. See [validation](VALIDATION.md#v16-duplicate-saved-view-names--2026-12-09).

## v1.6 stale saved-view deletion — 2026-12-09

The engine checks the version of the selected saved view before deleting it. An old selection cannot erase a replacement with different settings under the same name. See [validation](VALIDATION.md#v16-stale-saved-view-deletion--2026-12-09).

## v1.6 confirmed saved-view replacement — 2026-12-09

The engine checks the current revision again when a user confirms a Save or Import replacement. See [validation](VALIDATION.md#v16-confirmed-saved-view-replacement--2026-12-09).

## Overlay performance in source — 2026-12-08

EAF-15 replaces per-value trace checks with array masks and reuses the X validity mask per recording. The generated benchmark returned the same plot response bytes before and after the change.

## Saved annotations and measurements in source — 2026-12-08

EAF-10 adds named points and measurements based on temporary chart pins. Stored items match the recording contents and chart context. Measurements retain both endpoints and show signed differences on comparable axes.

## v1.6 annotation pin capacity — 2026-12-09

Restoring a saved measurement now counts distinct coordinates that are not already pinned. See [validation](VALIDATION.md#v16-annotation-pin-capacity--2026-12-09).

## v1.6 cursor precision — 2026-12-09

Cursor coordinates and saved measurement differences with magnitudes below one millionth now use scientific notation. See [validation](VALIDATION.md#v16-cursor-precision--2026-12-09).

## UTC cursor at sub-millisecond zoom — 2026-12-09

UTC chart cursor coordinates now use the fractional milliseconds of the zoomed axis range. See [validation](VALIDATION.md#utc-cursor-at-sub-millisecond-zoom--2026-12-09).

## Quick pin placement — 2026-12-09

Fast clicks at separate plot positions now place both pins without changing the chart range. See [validation](VALIDATION.md#quick-pin-placement--2026-12-09).

## Chart toolbar pin handling — 2026-12-09

Toolbar actions now leave the temporary pin list intact even where a button overlaps the plotting area. See [validation](VALIDATION.md#chart-toolbar-pin-handling--2026-12-09).

## Chart double-click pin handling — 2026-12-09

A single click now waits for the same 500 ms window the chart uses to recognize a double-click reset. See [validation](VALIDATION.md#chart-double-click-pin-handling--2026-12-09).

## Recording management in source — 2026-12-08

EAF-11 adds filename search in the loaded recording list and bulk inclusion or exclusion of matching files in overlay mode.

Same-name recordings now show distinct labels in the picker, loaded list, and main overlay hover details.

## v1.6 recording refresh order — 2026-12-09

Delayed browser responses could restore a recording to the file list after another action removed it. The browser now applies only the latest session refresh. See [validation](VALIDATION.md#v16-recording-refresh-order--2026-12-09).

## Folder date selection in source — 2026-12-08

EAF-12 adds browser folder selection and inclusive local modification-date filtering for RPH recordings. Matched files load through the existing recording validation and deduplication.

The EAF-12 follow-up adds a per-user saved path for local folders, mapped drives, and UNC shares. Selecting **Load matching files** checks the current contents using the same date rule.

## v1.6 saved-folder changes across windows — 2026-12-09

Save and Forget now check the last seen path under the settings lock before replacing it. This preserves a folder changed in another viewer window. See [validation](VALIDATION.md#v16-saved-folder-changes-across-windows--2026-12-09).

## Recording comparison heatmaps in source — 2026-12-08

EAF-20 adds a time-by-recording heatmap with a shared color scale for one Y signal. Active sample filters and elapsed-time event alignment apply to the comparison.

On 2026-12-09, the heatmap engine adopted the report mean calculation so small values remain represented when large values cancel.

Heat aggregates likewise averages original samples across files to preserve small contributions when large values cancel.

## Chart presentation and image downloads in source — 2026-12-08

EAF-14 adds saved grid and legend preferences and chart-only PNG or JPEG downloads at three resolutions.

## v1.6 chart grid lines — 2026-12-09

Single charts now draw horizontal grid lines on the first plotted Y axis, including charts with only right or outer axes. See [validation](VALIDATION.md#v16-chart-grid-lines--2026-12-09).

## Reusable Windows release build — 2026-12-08

EAF-26 adds a manual GitHub Actions build for versioned Windows and source ZIPs. It tests the selected main revision with generated recordings and records the commit and SHA-256 checksums before making the assets available for review.

## Packaged settings recovery check — 2026-12-08

EAF-27 adds an isolated check that exercises the packaged engine through corrupt recording rejection, settings preservation and restoration from copied backups.

## Windows launcher mixed-file loading — 2026-12-09

EAF-27 acceptance found that a rejected file stopped the launcher from loading later files in the batch. The launcher now reports rejected filenames together and makes successfully loaded recordings available in the viewer.

## Main chart height — 2026-12-09

The chart could collapse as analysis and report cards accumulated below it. The main column now scrolls and the plot has a viewport-scaled minimum. The stacked layout retains its panel sizing. See the [layout check](VALIDATION.md#main-chart-height--2026-12-09).

## Heat aggregates chart resize — 2026-12-09

The Heat aggregates chart now follows the window width and height while its tab is active and keeps its current zoom. See [validation](VALIDATION.md#heat-aggregates-chart-resize--2026-12-09).

## Active chart tab — 2026-12-09

Reselecting the active chart tab now preserves the current plot and zoom. See [validation](VALIDATION.md#active-chart-tab--2026-12-09).

## Windows updater checksum compatibility — 2026-12-09

The updater uses the Windows .NET SHA-256 implementation to verify the release ZIP. This keeps checksum verification available when the launcher’s PowerShell process cannot resolve Get-FileHash.

## Windows rollback verified — 2026-12-09

The Windows acceptance run verified the v1.5.0 to v1.5.1 restart, rollback to v1.5.0, and recovery when the staged replacement was unavailable. Both versions reopened the existing saved views.

## Main graph labels and recording navigation — 2026-12-09

The chart labels its Y axes and traces by variable, and one-file navigation follows numeric filename order. The Sample data panel was removed from the viewer. Heat summary and Signal statistics numeric column headings now align with their values. See [validation](VALIDATION.md#main-graph-labels-and-recording-navigation--2026-12-09).

The loaded recording list now starts collapsed in the sidebar. Its header shows the count, and the expanded list scrolls independently.

The Heatmap comparison panel was removed from the viewer.

The existing independent axis bounds are now easier to find under **Set Y and X scale ranges**, directly below the chart layout selector.

## Sidebar sample filters and saved-view deletion — 2026-12-09

The sample filter moved to a collapsible sidebar panel with independent condition checkboxes. Saved views retain the full list. A confirmed Delete view action removes the chosen view from local settings.

The main graph places its variable legend to the right when there is room and moves it below the plot when labels need more width.

## v1.6 curve-fit precision — 2026-12-09

X–Y curve fitting now preserves small changes near large baselines. The fitted curve uses the original Y units and reports R² for the fitted variation. See [validation](VALIDATION.md#v16-curve-fit-precision--2026-12-09).

## v1.6 recording gap boundary — 2026-12-09

Recordings classify gaps using integer milliseconds so an exact five-second interval stays connected. See [validation](VALIDATION.md#v16-recording-gap-boundary--2026-12-09).

## v1.6 standard deviation precision — 2026-12-09

Population standard deviation now preserves small variations around a large baseline in Signal statistics and Heat summary. See [validation](VALIDATION.md#v16-standard-deviation-precision--2026-12-09).

The report and heatmap mean now retains small residual values after cancellation even if the intermediate sum overflows.

## v1.6 saved-view controls — 2026-12-09

Switching to a custom X signal now keeps **Delete view** in sync with the saved-view dropdown. See [validation](VALIDATION.md#v16-recording-navigation-and-saved-view-controls--2026-12-09).

## v1.6 exports and recovery — 2026-12-09

The Windows package README dropped its reference to the removed Sample data panel, its CSV download control, and the retired walkthrough section.

The bug hunt verified report PDF rendering, saved-view JSON transfer and packaged recording recovery. The backlog now records EAF-06 and EAF-20 as engine only after PR #48 removed their viewer controls. See [validation](VALIDATION.md#v16-exports-and-recovery--2026-12-09).

## Heat interval navigation — 2026-12-09

Following a reported heat interval now pauses active filters and fills an empty chart with the three phase currents. See [validation](VALIDATION.md#heat-interval-navigation--2026-12-09).

Heat-interval zoom now persists through chart appearance changes.

Heat interval navigation adds phase currents when the selected variables have no finite points in the interval.

## Heat recording checks — 2026-12-09

Phase checks preserve the entered precision when comparing decimal current thresholds against recorded samples.

Added local checks for first-charge MWh, PX3 kWh/ton, and single-phase intervals with UTC chart navigation.

## Windows launcher engine exit — 2026-12-09

The launcher now disables browser opening, file selection, and drops when its local engine exits. It tells the operator to reopen the launcher and reload recordings. See [validation](VALIDATION.md#windows-launcher-engine-exit--2026-12-09).

## Windows release archive verification — 2026-12-09

The release verifier now extracts the Windows archive under test into a temporary directory and runs its engine there. See [validation](VALIDATION.md#windows-release-archive-verification--2026-12-09).

The verifier rejects optimized Python runs so archive and engine assertions always execute during verification.

## Windows engine rebuild staging — 2026-12-09

PyInstaller now rebuilds directly into the staged engine folder. Rebuilding the app removes leftover runtime files before creating the next Windows ZIP. See [validation](VALIDATION.md#windows-engine-rebuild-staging--2026-12-09).

## Windows launcher version file — 2026-12-09

The launcher can open the viewer and load recordings when it cannot read `VERSION.txt` at startup. The version label and update control are available on the next launch that can read it. See [validation](VALIDATION.md#windows-launcher-version-file--2026-12-09).

## Windows third-party notice collection — 2026-12-09

Windows notice collection now excludes Python modules and bytecode from packages named `licenses`. The actual notices keep their paths in the ZIP. See [validation](VALIDATION.md#windows-third-party-notice-collection--2026-12-09).

## Windows packaging long paths — 2026-12-09

Release packaging now uses extended Windows paths for its file operations so it can preserve nested third-party notices when building from a long checkout path. See [validation](VALIDATION.md#windows-packaging-long-paths--2026-12-09).

The packager replaces the manual test extraction with the current Windows ZIP contents on each run. See [validation](VALIDATION.md#windows-manual-test-extraction--2026-12-09).

## Heat aggregates by recording heat number — 2026-12-09

Added a Heat aggregates workspace with one point per heat and independent Average, Min, Max, or Final selection per recorded variable.

Heat aggregates uses a valid alternate heat tag where a row lacks a valid primary value.

Filename fallback uses the complete trailing number so out-of-range values cannot alias a shorter heat number.

Final aggregation flags conflicting values at the latest recorded timestamp so file order cannot select the result.

## Recorded X-axis labels — 2026-12-10

Recorded X-axis names display literal text in charts, including ampersands, angle brackets, and entity spellings.

## Hosted recording count and formula work — 2026-12-10

Hosted workspaces now count retained recordings as well as their bytes. Hosted analysis charges per-row work for every calculated result. Summary statistics return the value directly as the mean when all finite samples are equal.

Each hosted workspace now stages its own upload. A single decoder still limits the memory used by completed uploads.

## Desktop resource limits — 2026-12-10

Windows saved-folder loads report when they reach a processing limit. The loopback engine bounds concurrent request handlers and retires idle connections.

## Desktop HTTP header deadline — 2026-12-10

The loopback engine allows 20 seconds total to read the request line and headers before routing the request. After parsing the headers, the engine restores the socket inactivity timeout for request bodies and responses. See [validation](VALIDATION.md#desktop-http-header-deadline--2026-12-10).

## Hosted recording metadata and chart diagnostics — 2026-12-10

IIS workspaces now budget their recording metadata as well as recording bytes. Hosted plots bound the number of diagnostics they collect and report how many additional details were omitted.

## EAF-30 Dauch theme — 2026-12-11

Applied the Dauch palette across the launcher, viewer controls, and chart images. The viewer keeps saved signal colors and adds a visible keyboard focus outline.

## EAF-32 Workspace tabs — 2026-12-11

Grouped graph controls, heat aggregation, analysis, and reports into four keyboard-accessible workspaces. The recording and signal controls stack above the workspace on narrow windows.
