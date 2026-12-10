# Architecture and format

## Components

| File | Responsibility |
| --- | --- |
| `EAFGraphViewer.cs` | WinForms launcher, file-drop/file-picker upload, browser opening, owned service lifetime. |
| `graph_viewer.py` | Local HTTP service, session recordings, trace construction, validation and saved views. |
| `rph_reader.py` | Validates and decodes the observed binary RPH layout. |
| `standard_views.py` | Five starter signal groupings and explanatory text. |
| `calculated_signals.py` | Parses a limited formula grammar and evaluates it against recorded sample columns. |
| `viewer.html` | Dauch interface, file/signal/view controls, serialized Plotly rendering. |
| `cursor_tools.js` | Axis coordinate math, pin store, click/drag distinction and overlays. |

The launcher starts the bundled engine without opening a console, reads its local URL, and opens the user's browser. The browser and launcher send file bytes to that engine. Decoded recordings remain in memory. The engine persists named view settings and saved chart annotations. Closing the launcher terminates the engine it created. If the engine exits first, the launcher discards the session URL, disables session actions, and shows restart instructions once the current operation finishes.

The browser and launcher authenticate a fresh challenge on the upload WebSocket before sending the recording filename or bytes on that socket. The engine supplies the proof using a per-process key delivered in the initial viewer HTML and over the launcher's private process output pipe. The key stays out of the browser address and upload requests. The viewer checks the integrity of its packaged scripts as they load. If the existing page cannot authenticate the connection, open the viewer again from the launcher.

The browser's folder picker supplies file metadata for a local-day modification-date filter. The page ignores nested recordings and retains the folder selection in memory. Only matching files selected for loading enter the normal upload path, which sends the individual filename and bytes.

The saved-folder workflow persists a single path in per-user `recording-folder.json` through the same lock and atomic replacement used for other settings. On explicit load, the engine checks the configured top-level files using local modification dates and sends matches through the standard RPH loader with the existing limits and content deduplication. The folder routes require an exact same-origin JSON POST. The saved path stays out of individual view settings and exports.

For Save and Forget, the browser sends the path it last read alongside the requested new path. The engine compares it to the current setting under the write lock and preserves the setting if the paths differ.

The browser refreshes session state after recording and saved-view changes. If requests overlap, only the latest request updates the controls, and earlier callers wait for that update before continuing.

The engine binds only to `127.0.0.1` on a dynamically assigned port. Every session uses a random URL path; requests require the expected Host and, if provided, Origin. Plotly and page assets are bundled locally. This is a single-computer application, not a network-hosted multi-user service. The URL is a local access secret, not a user authentication system.

The desktop handler allows 20 seconds total to read the request line and headers. The clock runs from the start of request handling, and incoming data does not extend the deadline. Once headers are parsed, the socket returns to the 20-second inactivity timeout for request bodies and responses.

## Observed RPH layout

The VisualKB variant stores a length byte and the ASCII marker `VisualKB` at bytes 20–28. Its signal count starts at byte 29 and its signal list at byte 31. The sample and timestamp layouts are shared. After validation the recording metadata exposes `rph_layout` as `legacy` or `visualkb` for the browser's recording tooltip.

All integer and float fields below are little-endian. This describes the layout implemented from the supplied files, not a vendor-wide format specification.

1. Fixed signature `81 07 0f 2c`; column count is an unsigned 16-bit value at byte offset 21.
2. Signal list starts at offset 23: one-byte name length followed by ASCII bytes for each column.
3. Unsigned 32-bit row count.
4. Each sample row: unsigned 16-bit column count followed by one 32-bit float per column.
5. Unsigned 16-bit timestamp count, which must equal the row count.
6. One 12-byte timestamp record per row: 32-bit seconds, 16-bit milliseconds, 16-bit bias field, 32-bit reserved field.
7. Four zero footer bytes.

The reader checks exact total length, count limits, row widths, ASCII names, unique names, milliseconds below 1000, zero reserved/footer values, and strictly increasing timestamps. The stored seconds plus milliseconds are treated as UTC; the bias field is not applied to shift the recorded instant. Unknown header bytes and the bias field are not otherwise interpreted.

The engine keeps timestamps as integer UTC milliseconds. For elapsed and event-aligned plots, it subtracts the origin in milliseconds before converting to minutes. Elapsed filter thresholds, sample metadata and report durations use the same recorded precision.

Current implementation limits columns to 1–4096 and rows to 1–65535. Nonfinite signal samples become JSON nulls. No engineering-unit conversions, interpolation, smoothing, or sample reduction are performed. A null break is inserted at gaps greater than five seconds.

## Signal versus signal plots

`x: signal` selects `x_signal` from each recording. Every X/Y pair comes from the same row; repeated and decreasing X values retain their recording order. Nonfinite X values suppress their paired Y values. Gap markers are inserted in both coordinates and sample metadata. X–Y tooltips include UTC timestamps and elapsed minutes; those are metadata, not the horizontal coordinate. Missing X skips that recording with an explicit notice. The request limit applies to X–Y plots too.

## Sample filtering

A saved view can filter each file by a recorded tag or elapsed minutes, using a threshold comparison or inclusive bounds. Up to 32 conditions can be stored with individual enabled flags. The engine intersects the masks of the enabled conditions and also accepts the legacy single condition and optional `and` field. Missing tag names skip the file with a notice. Nonfinite values fail the rule. The plot response reports matches by recording ID before X/Y availability is considered, and skips recordings with zero matches.

Filtering replaces excluded sample coordinates and associated X–Y timestamp metadata with nulls, preserving sample order and existing gap markers. It leaves original recording arrays unchanged and retains the full-size plot guard. The active rule is part of chart context, so changing it clears old pins and zoom.

## Calculated signals

The engine accepts a bounded formula containing numeric literals, recorded tag references and arithmetic. It parses and checks the expression tree, then constructs a function using the specific arithmetic operations. It does not execute formula text as Python.

Each recording evaluates the formula independently on original sample rows in float64. A missing source tag skips that calculated trace for the file. Nonfinite input and invalid intermediate results become null output. The trace shares X coordinates, filter exclusions, gap markers and sample timestamps with the recorded traces. Calculated entries count toward the plot size limit. Editing a formula changes chart context and clears old pins and zoom.

## Signal display text

Recorded and calculated Y definitions may carry `label` and `unit` for chart and statistics display. Plot trace IDs, recording lookups, calculation inputs and the sample filter use their original identity. The graph renders label and unit text as text, and uses the same numeric data regardless of display settings.

## Signal statistics

When the table is open, the plot request sets `include_statistics`. The engine reports one summary per returned trace after the sample filter and finite X/Y checks. It excludes gap placeholders and uses the original sample order for the final valid value. Mean and population standard deviation use the eligible samples for that trace. The engine scales the arithmetic to keep finite results for very large calculated values. The frontend renders the summary for the same plot request before any display zoom.

## Historical trend reports

The historical report route receives one recorded or calculated Y signal and a selection of loaded recordings. It accepts daily or monthly grouping and optional inclusive UTC start-date bounds. The first original sample timestamp fixes the period for the whole recording. The route produces sorted rows with total and contributing recording counts, the minimum and maximum, and the sample-weighted mean. It reuses the chart's filter, X eligibility and signal evaluation, caps reports at 500 recordings within the requested range, and applies the existing comparison size guard. The browser only plots periods with valid means. The report is calculated from the local session.

## Heat summary

The heat summary route selects one recording from the session and reports its original UTC bounds, duration, sample count and gaps. The overview remains available when the current chart selection yields no eligible rows. Selected signals reuse the chart's sample inputs and statistics calculation, with one count for filter matches and a separate count after X eligibility. Individual signal statistics omit nonfinite Y values and preserve the original sample order for the final valid value. Missing inputs produce explicit notices. The browser requests the summary only while the panel is open and discards responses for stale selections.

## Report PDFs

The viewer opens a local blank tab from the report button, copies the current report text and table as DOM nodes, and invokes browser printing. The preview has its own print stylesheet, so long tables repeat their column headings and break between rows. The preview uses a blank URL and carries no application session link. Export controls stay disabled while results are incomplete or invalid.

## Three-signal scatter

Three-signal scatter reuses the session recording selection and filter pipeline. It masks the three recorded columns together, preserves row provenance, and serializes at most 25,000 eligible triplets per request. The browser uses the same result shape for color-coded X–Y and 3D projection and discards responses for stale selections.

## Correlation matrix

The correlation route accepts one recording and 2 to 12 selected Y signals. It reuses the plot's filter, X eligibility, and recorded or calculated values before adding any gap markers. Each pair uses the intersection of its two finite sample sets. The engine computes symmetric Pearson coefficients on centered and scaled values and returns each coefficient with its pair count. A missing signal, fewer than three pairs, or no variation in either signal gives a null coefficient. Recording data remain separate, and the browser drops stale responses when the selection changes or the panel closes.

## Histograms

The histogram uses the original eligible samples of one selected Y signal, evaluated with the same recording selection, X mapping and filter as the plot. Its common edges span the observed values across all selected recordings. Counts are computed per recording before any chart zoom. The browser requests compact bin counts only while the histogram panel is open and discards responses for stale selections.

## Sample preview and CSV

The sample preview and CSV remain available through the local service routes.

The preview and CSV reuse the plot's recording selection, sample rule, X mapping and Y evaluation. Both work from the original arrays before line-gap markers are added. The preview returns up to 100 rows and the full count. The CSV streams a UTF-8 attachment in batches, with one row per finite X/Y pair. It uses original sample indexes (one-based), millisecond UTC timestamps and unrounded numeric values. In time modes, the UTC/elapsed columns provide the time coordinates. In X–Y mode, the CSV also includes the raw X tag and value.

The export uses a selected-recording snapshot, so it can finish if the user removes a recording after download starts. Its filename is constant. Recording names, X tags and Y tags or aliases are escaped for use as spreadsheet text. Both routes apply the existing comparison size guard.

## Elapsed-time event alignment

The plot, sample preview and CSV share the first qualifying threshold crossing per recording. Alignment subtracts that sample’s timestamp to set zero without shifting original timestamps or interpolating values. Crossing detection uses adjacent finite raw samples no more than five seconds apart and runs independently of the sample filter. Elapsed-time filter conditions remain relative to file start.

## X–Y curve fitting

The plot route computes an optional least-squares polynomial for each recording and Y trace using eligible finite pairs before gap markers are inserted. The response carries fitted lines separately from the sample traces. Fits are limited to each trace’s observed X range, and numerically rank-deficient inputs are reported as skipped. The sample preview, CSV, and statistics keep their original data contract.

## Recording comparison heatmaps

The heatmap remains available through the local service route.
The heatmap takes one recorded or calculated Y signal and uses the plot's recording and filter selection. The engine reuses elapsed-time alignment and rounds relative times to the recorded millisecond precision for bin assignment. It uses shared equal-width time bins across all eligible pairs. A sample at an interior boundary goes in the next bin, and the last bin includes the final edge. A selection at one timestamp uses one bin centered on that sample. The engine returns per-recording finite-sample means and counts, with null means for empty cells.

## Manual axis settings

Saved views can specify bounds and tick spacing for X and all four Y scales. Outer Y axes overlay the same plot and reserve space for their tick labels when active. The browser maps the settings to Plotly ranges and tick intervals, converting UTC tick seconds to milliseconds. Clearing the settings restores automatic axes. A change to the X mode or selected X signal clears the previous X bounds and tick spacing. Plot viewport revision tracks manual settings separately from the pin context.

## Plot and pin state

Recordings are identified by a truncated SHA-256 content hash. Each receives a stable style index for its session. Trace IDs hash the recording ID plus signal name and start with a letter, so arbitrary tag punctuation cannot break Plotly selectors.

Each requested plot snapshots settings and uses a generation counter to reject stale responses. Plotly render and resize operations share a queue. The built-in responsive resize handler is disabled so it cannot bypass that queue. During updates or failures, the old plot is hidden so it cannot appear to represent the new selection.

In the stacked layout, occupied Y axes get non-overlapping vertical Plotly domains. All traces use the same X axis, so changes to its range apply across the panels without a second plot request. The renderer queue also resizes Plotly when the chart card changes height.

Pin identity is scoped to the recording IDs, signal/axis mapping, chart layout, sample filter and X-axis mode/tag. Color, line width, chart style and zoom do not change that context. A pin stores immutable X and visible Y coordinates plus the X label and is reprojected onto current axis ranges. In stacked mode the pointer's vertical position determines which panel supplies the Y coordinate.

Single clicks wait for the 500 ms double-click window before creating a pin. Movement over four pixels is treated as a drag. Mouse release is observed at the window because Plotly creates a temporary drag cover outside the plot. Pins and crosshairs are HTML overlays outside chart image exports.

Grid and legend choices are saved-view presentation settings. The chart keeps its viewport and pin context while these preferences change. The explicit image download runs on the render queue and uses Plotly's current chart dimensions, chosen format and scale.

Saved chart annotations use a separate `annotations.json` file. Each item stores a name, an opaque hash of its chart context, and one or two original cursor coordinates. File content IDs are sorted for matching when an overlay's files are loaded in a different order. Measurements derive signed deltas at display time and show Y differences only on shared axes. Reads and mutations use the same settings lock, and writes replace the file atomically. A malformed file stays intact.

## Saved views and limits

`views.json` is a list of validated view objects with unique names after trimming. Saves re-read it under an operating-system file lock and replace it atomically. Invalid existing settings are preserved and block saving until repaired or moved aside. Reading session state reloads the saved view file, allowing another window's completed saves to be discovered on refresh.

The browser first requests a guarded save for both **Save** and **Import view**. The engine checks the trimmed name against the current settings under the same lock as the write. If the name exists, the engine returns its revision with the conflict. The browser asks for confirmation and retries with that revision so the approval covers the definition the conflict identified.

Session state and successful saves include a revision derived from each view’s validated settings. The browser keeps the revision of the view it applied. On Delete, the engine compares that revision under the same lock as the write. Revision values stay out of `views.json` and exported view files.

Uploads are limited to 128 MiB per file and 512 MiB total input bytes per session. A plot request is limited to five million samples across selected files/signals. This is a plotted-point limit, not a guarantee that every chart below it renders quickly. The guard is conservative when some requested signals are missing. The engine computes the padded X validity mask once per recording and reuses it when converting Y arrays to JSON. Gap slots and invalid pairs stay blank in their original positions.

## Local routes

All routes are relative to the random session URL. They are implementation details, not a public compatibility contract.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | root, `plotly.js`, `cursor_tools.js` | Bundled page assets. |
| GET | `state` | Recording metadata, starter views, saved views and warnings. |
| POST | `upload?name=...` | Raw RPH bytes. |
| POST | `plot` | JSON settings and recording IDs. Returns traces, missing-tag notices and optional trace statistics. |
| POST | `sample-preview` | JSON settings and recording IDs. Returns a bounded preview, eligible row count and missing-tag notices. |
| POST | `histogram` | JSON settings for one selected Y signal, recording IDs, and optional bin count. Returns shared edges, per-recording counts and missing-tag notices. |
| POST | `three-signal-scatter` | Three distinct recorded tags, recording IDs and an optional sample filter. Returns per-recording finite triplets, original sample numbers and UTC timestamps, and missing-tag notices. |
| POST | `recording-checks` | One recording ID and current thresholds. Returns local first-charge energy, PX3 kWh/ton, and up to 200 single-phase intervals. |
| POST | `correlation` | JSON sample selection for one recording and 2 to 12 selected Y signals. Returns labels, the Pearson coefficient and pair count for each cell, and missing-tag notices. |
| POST | `heat-summary` | JSON sample selection for one recording. Returns original recording metadata, filter and eligibility counts, selected-signal statistics, and missing-input notices. |
| POST | `historical-report` | JSON sample selection for one Y signal, plus daily or monthly grouping and optional inclusive UTC date bounds. Returns period statistics and recording/sample counts. |
| POST | `heat-aggregates` | Recording IDs and recorded variables with a method per variable. Returns sorted heat numbers, values, finite sample counts, and missing-input notices. |
| POST | `samples.csv` | Form field `selection` containing JSON settings and recording IDs. Returns a streamed CSV attachment. |
| POST | `save`, `save?replace=false`, `save?expected_revision=…` | Validated named view JSON. The guarded form returns 409 with the existing name and revision. A confirmed replacement requires the revision to match inside the settings lock. |
| POST | `delete-view` | Saved view name and, for the browser, its expected revision. Removes the entry under the shared settings lock when the revision matches. |
| POST | `annotations`, `save-annotation`, `remove-annotation` | List, add or remove a chart-scoped saved point or measurement. |
| POST | `heatmap` | JSON selection of recordings and one Y signal, plus optional filter, alignment and bin count. Returns shared elapsed-time edges, per-recording mean arrays and sample counts. |
| POST | `remove` | Remove a recording ID from memory. |
