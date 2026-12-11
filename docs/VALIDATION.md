# Validation and bug hunt — 2026-11-13

## Desktop recording upload session — 2026-12-10

- The source test loaded a generated recording over the authenticated connection, rejected a truncated recording and the retired HTTP POST route, and checked session HTML cache controls and script integrity attributes.
- Edge checked generated recordings against source and the freshly extracted Windows engine. A mismatched key sent no WebSocket application data to the running engine. With the matching key, the browser loaded a valid recording, rejected an invalid recording, and showed restart guidance after the owned engine stopped.
- The packaged WinForms drop harness loaded both valid recordings in a mixed batch, displayed the corrupt recording warning and accepted a later drop. The packaged recovery check restored views, annotations and the configured folder.

## Hosted workspace entry — 2026-12-10

- The original IIS landing page reserved a workspace on GET. The updated landing and redirect do not allocate workspaces. The same-origin workspace action is covered by 15 hosted tests, including missing and foreign origins, framing headers, and repeated opens using the same cookie.
- Edge against a fresh offline IIS extraction showed the workspace button before allocation, then verified two independent browser profiles, file loading, retained settings on refresh, and PDF output.
- The Windows build passed 73 Python tests, the Node suite, and archive and engine checks. Two optional private-recording tests skipped. The Windows package opened directly in Edge and passed mixed-file loading, saved-view restart, and export checks.

## Hosted analysis and saved-view limits — 2026-12-10

- Focused generated-recording checks on the original source showed that the hosted viewer admitted chart output and repeated calculations beyond the new budgets and accepted views beyond the new count and byte limits.
- Fourteen hosted adapter tests passed after the change. Boundary checks cover gaps, X–Y hover metadata, post-date-filter calculation admission, view replacement, deletion, and preserving the prior saved data when a write exceeds storage.
- Edge passed two-profile isolation, plotting, saved views, invalid file handling, and PDF output in a fresh loopback extraction of the IIS ZIP after an offline dependency install. The Windows build passed 73 Python tests, Node, and the archive and engine smoke checks. Two optional private-recording tests skipped.

## Hosted viewer request and workspace limits — 2026-12-10

- Ten IIS adapter tests passed. The tests cover upload admission and preflight, continued state requests during an upload, source-address limits, and idle and absolute expiry.
- Edge used two independent profiles against the freshly extracted IIS package after an offline install. File handling, workspace isolation, saved views, and PDF output passed on loopback.
- The Windows build passed 73 Python tests, Node, and archive and engine checks. Two optional private-recording tests skipped.
- The actual IIS HTTPS test still needs to verify the rewrite rule and its allowed client-address server variable.

## EAF-28 IIS prototype — 2026-12-10

- Four hosted-adapter tests passed on Windows. They cover anonymous workspace isolation, expiry, origin checks, disabled server-folder routes, invalid uploads, and the proxy template's path and size limit.
- Edge against the loopback Waitress site passed with two separate browser profiles, generated RPHs, an invalid RPH mixed with a valid one, distinct plotted values and saved views, session refresh, and a PDF export.
- Waitress accepted a 134,087,183-byte generated RPH and rejected a declared 134,217,729-byte upload with HTTP 413.
- The desktop Windows build passed 73 Python tests, Node, and the archive and engine smoke checks. Two optional private-recording tests skipped.
- A fresh IIS ZIP extraction installed all 12 wheels without a package index. The extracted backend passed the two-profile Edge scenario.
- IIS configuration access was unavailable from the development account. The proxy template was checked as XML. End-to-end IIS routing, HTTPS and upload handling, resource measurements, and rollback remain for the dedicated test server.

## Heat aggregates by recording heat number — 2026-12-09

- The filename fallback regression checks a leading-zero heat number and the maximum supported heat number. The old packaged viewer merged `capture-100000000042.rph` into heat 42 by dropping leading digits. The corrected viewer keeps heat 42's valid recording and warns that the oversized number is unavailable.

- The generated-recording regression exercises mixed heat numbers, duplicate heats across recordings, timestamp-based Final, filename fallback, missing samples, and all four aggregation methods.
- The Final regression checks duplicate timestamps with identical and conflicting values in both file orders and verifies that a later unambiguous sample resolves the conflict. In the packaged browser a conflicting heat leaves a gap and shows the UTC timestamp in the warning.
- A generated file with both heat tags previously lost two rows whose primary value was blank or zero. The alternate tag supplied both heat numbers in the corrected package. Source and packaged checks also confirmed primary-tag precedence and a warning for the one row with two invalid tags.

## Windows packaging long paths — 2026-12-09

- The previous release build compiled the app in a nested worktree, then failed with WinError 206 while extracting a PyInstaller third-party notice. The updated packager completed in the same worktree, and the normal release checks started the extracted engine and plotted generated recordings.

## Windows release archive verification — 2026-12-09

- A disposable Windows ZIP with a deliberately invalid engine file had valid ZIP checksums. The earlier verifier reported a pass because a working engine was already in the checkout extraction. The updated verifier rejected the invalid engine from the ZIP.
- The source regression confirms that both the engine file and a bundled asset come from the archive under test. The full release build ran the fresh engine with generated legacy and VisualKB recordings.
- The previous verifier rejected a generated ZIP with a version mismatch under standard Python but reported a pass with `-O`. The updated verifier rejects optimized runs before opening the ZIPs. The subprocess regression covers that startup behavior.
- A separate extraction verified the notice bytes, relative ZIP paths, and packaged engine from a fresh test location. See the [build guide](DEVELOPMENT.md#build-and-package) for the staging and extraction locations.

## Windows third-party notice collection — 2026-12-09

- The earlier Windows ZIP contained 12 Python module and bytecode files in its notice folder from `packaging` and its vendored copies. The rebuilt ZIP excluded those files, including copies left in staging from an earlier build.
- The remaining notice files kept their relative paths and contents. The regenerated notice index counts the collected notice files, and the packaged engine smoke test passed.

## Windows launcher engine exit — 2026-12-09

- On the previous Windows package, **Open graph viewer** and **Add RPH files** still appeared available after the local engine stopped. The native harness reproduced this by ending only the engine it had launched.
- On the rebuilt package, the harness verified that both actions disabled, the launcher refused drops, and the status told the operator to reopen the app. With a live engine, the mixed-file check still loaded both valid generated recordings, named the corrupt file, and accepted another drop.
- Edge 158 with a disposable profile plotted a generated recording, saved a view, and restored it after a packaged engine restart. Reloading the recording restored the plot and left the saved-view file byte for byte unchanged. The Python suite had 53 passes and two optional private-recording skips. The Node, archive, and packaged engine checks passed.

## v1.6 curve-fit precision — 2026-12-09

- A generated linear calculation with a baseline of `1e12` and a step of `1/8192` exposed a fit error. The previous linear fit returned an R² of −1 even though all five samples fell on the same line.
- The regression verifies linear, quadratic, and cubic fits for positive and negative baselines, including fit endpoints and R². It also verifies that a flat extreme-value trace produces a constant curve with undefined R².
- Edge against the freshly extracted Windows engine showed R² = 1 and the correct curve endpoints for all three fits. Filtered fits, repeated X values, saved fit settings, UTC switching, and the prior standard deviation regression also passed. Of 55 Python tests, 53 passed and the two optional private-recording tests skipped. The Node cursor and archive/engine checks passed.

## v1.6 recording gap boundary — 2026-12-09

- A generated RPH recording crossed a boundary where floating-point seconds changed precision. The old package classified an exact 5.000-second interval as a gap. The next interval, 5.001 seconds, was a genuine gap.
- Source checks verified the heat-summary count, plotted break, heat alignment, and phase interval grouping. Edge with the extracted package showed one gap in the heat summary, one break on the chart, and phase intervals of two samples and one sample.

## v1.6 standard deviation precision — 2026-12-09

- The previous Windows package displayed `9.064933e-5` in Signal statistics and Heat summary for a generated three-sample calculated signal with a baseline of `1e12` and a spread of `1/8192`. Its population standard deviation is √2 divided by `3 × 8192`, displayed as `5.754450e-5`.
- The source regression verifies both report paths. Edge showed the expected value in both tables with the freshly extracted Windows engine. Existing tests still cover constant signals and a range large enough to overflow its direct span.
- The build passed the Node cursor and archive/engine checks. Of 54 Python tests, 52 passed and the two optional private-recording tests skipped.

## v1.6 mean after overflow — 2026-12-09

- With a generated calculated signal ordered as `1e308`, `1e308`, `1e-100`, `-1e308`, and `-1e308`, the previous fallback returned zero. The exact average of those samples is `2e-101`.
- The regression verifies the reported mean in chart statistics, Heat summary, and the engine-only heatmap. Edge checks the displayed Heat summary mean.

## Heat aggregate averages — 2026-12-09

- A generated heat with values `1e16`, `1`, and `-1e16` across two recordings previously plotted zero. The source regression verifies one third for both recording orders and retains the count of three. The packaged browser repeats the plotted-value and count checks.

## v1.6 recording navigation and saved-view controls — 2026-12-09

- With three generated recordings loaded out of numeric order, packaged Edge checked numeric order, Next through the unfiltered list, filename search, excluding and re-including groups, and recovery after excluding every recording.
- On the previous Windows package, choosing a custom X signal cleared the saved-view dropdown while leaving **Delete view** enabled. The regression checks that the control is disabled, the saved view remains in the list, and selecting that view enables deletion again.
- The regression passed in Edge against source and the freshly extracted Windows engine. A separate packaged Edge check confirmed that deleting one named view preserved another. The build passed the Node cursor and archive/engine checks. Of 53 Python tests, 51 passed and the two optional private-recording tests skipped.

## v1.6 exports and recovery — 2026-12-09

- The previous Windows ZIP linked from its local README to a missing Sample data section and listed the removed CSV control. In a fresh rebuilt extraction, every package-local link in `README.md` and `PROGRAM-GUIDE.md` resolved. The generated-recording browser check confirmed the removed controls were absent.

- Against the extracted Windows engine with the same source tree as merged PR #50, Edge loaded the heat summary and historical trend reports. Browser-generated PDFs included the expected recording or UTC period and filter scope. This check used the browser PDF renderer on the report preview content.
- Exporting and reimporting a saved-view JSON in Edge restored the selected signal, active filter and matching plot sample. The packaged recovery verifier rejected an invalid recording and restored views, annotations and the configured folder from a backup.
- The current viewer has no Sample data, sample CSV download or Heatmap comparison controls. PR #48 removed both panels. See [backlog](BACKLOG.md) for the current status of EAF-06 and EAF-20.

## Heat interval navigation — 2026-12-09

- Edge reproduced an empty heat jump with a signal recorded only in another file. The fixed chart adds the phase currents if existing signals have no finite values inside the interval, preserves the existing selections, and leaves a usable trace alone. The regression also covers a recorded signal whose finite samples occur outside the interval.

- Edge reproduced a reset to the full recording after toggling Grid lines in a heat-interval zoom. The fix keeps the same UTC bounds across that style change and resets them when switching recordings.

- Edge reproduced a misleading jump with a generated recording. The first interval zoomed to the reported time, but a current filter left only a sample from a later event in the plot data.
- The browser regression checks the UTC zoom, retention of the chosen signal and filter rule, manual re-enabling of the rule, all three phase currents when no Y signals are selected, and unchanged saved-view files.
- The regression passed in Edge against source and the freshly extracted Windows engine. The local release build passed the Node cursor checks and archive/engine smoke checks. Of 53 Python tests, 51 passed and the two optional private-recording tests skipped.

## Heat recording checks — 2026-12-09

- The generated-recording regression covers the notebook’s low/high current rule, gap boundaries, first-charge energy, PX3 kWh/ton, and invalid thresholds.
- For a generated reading of 20, the prior viewer reported an interval at a high threshold of 20.0000001. Source and packaged Edge checks now exclude that reading and include a reading of 3 when the low threshold is 3.0000001.

## Right-side variable legend — 2026-12-09

- A Chromium fixture using the bundled Plotly library and generated traces verified that the vertical legend stayed within 680 px and 1,000 px charts and cleared the right-axis titles in the two- and four-axis configurations.
- In Edge, a generated long tag reproduced an axis-scaling failure in the initial right-side layout. The fallback retained the full label and plotted both traces. Resizing the window from 1,260 to 760 and back to 1,260 CSS pixels moved the normal legend between positions.

## Sidebar sample filters and saved-view deletion — 2026-12-09

- The source regression covers three active rules, a disabled missing-signal rule, preserving checkbox states, and the unfiltered result when all rules are disabled.
- The saved-view regression exercises deletion across two sessions that share a settings folder and verifies that another session's saved view survives.

## Main graph labels and recording navigation — 2026-12-09

- Check that single and shared Y axes and the legend show variable names, while overlay hover identifies the recording.
- Load same-prefix numbered files in reverse order. Check that Previous and Next move toward lower and higher numbers respectively, the dropdown follows that order, and the Sample data and Heatmap comparison panels are absent.
- Set different minimum and maximum values on Y left and Y right, apply the ranges, and verify that clearing one pair returns only that scale to automatic bounds.
- Check that Heat summary and Signal statistics numeric headings and cells are both right-aligned and that text columns are left-aligned.
- Load a long recording list and check that **Loaded recordings** starts collapsed, displays the loaded count, and scrolls inside its panel after expanding. Verify search, inclusion, and removal remain available.

## Main chart height — 2026-12-09

- A Chromium layout check at 1280 × 720 used the viewer markup with application scripts disabled. The main plot measured 396 CSS pixels with the report cards collapsed and with Historical trend report expanded. A four-panel stacked layout retained 582 pixels. The main column scrolled to keep the report cards reachable.

## Heat aggregates chart resize — 2026-12-09

- With the Heat aggregates tab active in Edge, reducing the viewport narrowed its chart container from 905 × 527 to 665 × 403 CSS pixels. The old canvas stayed at 905 × 527 and was clipped.
- With generated recordings, Edge against source and the freshly extracted Windows package verified that the canvas matched the narrower and wider containers, retained the plotted heat numbers and current zoom, and that the recording chart still resized after switching back.
- The Node cursor suite and Windows archive and engine checks passed. Of 63 Python tests, 61 passed and the two optional private-recording tests skipped.

## Active chart tab — 2026-12-09

- In Edge against the previous source, clicking the already-selected Heat aggregates tab requested the same generated data again and reset a zoomed heat range to the full extent.
- Edge against updated source and the freshly extracted Windows package confirmed that reselecting either chart tab sends no duplicate request and preserves the aggregate zoom. Switching between the two tabs still loads their respective plots.
- The Node cursor suite and Windows archive and engine checks passed. Of 68 Python tests, 66 passed and the two optional private-recording tests skipped.

## EAF-26 Windows release build — 2026-12-08

- Ran the reusable release build locally on Windows with test version `0.0.0`. Forty-seven Python tests and the Node cursor suite passed. Two optional private-fixture tests skipped.
- Checked archive integrity, version, license and changelog entries, exclusions for recordings and local settings, and both ZIP checksums. The extracted engine loaded generated legacy and VisualKB recordings, returned both expected X–Y traces and linear fits, and served offline browser resources.
- PowerShell rejected malformed versions and out-of-range numeric components. Manual Actions dispatch and artifact download are separate from the local build check. Updater installation and rollback remain separate acceptance checks.

## EAF-25 RPH compatibility checks — 2026-12-08

- Forty-eight Python tests and the Node cursor suite passed. Two older private-recording tests skipped. New assertions covered both header classifications, unchanged decoded readings and timestamps, and rejection without disturbing already loaded files.
- The refreshed Windows package verifier passed generated legacy and VisualKB examples. Packaged Edge showed the recognized header on each filename, rendered a mixed overlay, and kept both valid recordings after rejecting an unrecognized file.
- The packaged engine also passed all recorded signals on both axes, UTC timestamps, and truncated-file rejection with local VisualKB recordings. Tests kept the original files local and untouched. Additional layouts still need examples.

## EAF-24 report PDFs — 2026-12-08

- Forty-seven Python tests and the Node cursor suite passed. Two optional private-recording tests skipped. Heat summary and historical report regression checks passed against the freshly extracted Windows package.
- Packaged Edge opened report-only print previews for both reports. The checks verified active scope and rows, literal display labels, a metadata-only heat summary, and disabled export after an invalid history date range. Edge generated PDFs from those previews. The rendered pages showed readable tables and repeated column headings across the four-page, 105-signal report.

## EAF-23 historical trend reports — 2026-12-08

- On December 9, the previous Windows engine rejected a one-day report when the session held 5,005,000 samples across 77 generated recordings. The fixed engine returned the chosen day's 65,000 samples and still rejected the unbounded request. A focused source test also checks that the ordinary plot limit stays in effect.

- Forty-seven Python tests and the Node cursor suite passed. Two optional private-recording tests skipped. Generated inputs verified UTC midnight and year rollover, sample-weighted aggregation, recorded and calculated signals, finite X and sample filtering, duplicate recording selection, empty periods, missing inputs and date bounds.
- Edge against a fresh Windows extraction verified daily and monthly results, recording inclusion independent of main chart mode, changing date ranges and signal selections, eligible mean points, zero-count periods, literal labels and clearing stale results for a reversed range.

## EAF-22 heat summary — 2026-12-08

- On December 9, Edge reproduced an ambiguous Heat summary recording label after a second generated recording with the same filename and UTC start was loaded. The corrected summary refreshed the label, showed both copies in the picker, and printed the selected copy's label and statistics to PDF.

- Forty-six Python tests and the Node cursor suite passed. Two optional private-recording tests skipped. Generated inputs verified original UTC bounds, duration and gap counts, active filtering, X–Y eligibility, exact agreement with the chart's recorded and calculated statistics, missing filter inputs, and invalid recording selections.
- Edge against a fresh Windows extraction confirmed the one-file report switches correctly in overlay and individual modes, renders literal display text, shows per-signal statistics and filter counts, and retains original recording metadata when no samples match. Switching the report recording left the main chart traces unchanged.

## EAF-17 histograms — 2026-12-08

- On December 9, Edge reproduced five identical axis labels for a calculated signal with a large baseline and five distinct values. The corrected histogram showed distinct labels for all five displayed boundaries and still counted all five samples.

- Thirty-nine Python tests and the Node cursor suite passed. Two private-recording tests skipped. Generated recordings confirmed shared bin boundaries, inclusion of the upper edge of the final bin, agreement with eligible sample counts from the chart, and handling of constant, empty and very large calculated signals.
- Edge against a fresh Windows extraction verified grouped counts and exact hover ranges on two generated recordings. Checks covered changing signal and bin choices, filtering, X–Y and UTC eligibility, individual mode, a constant signal, clearing the selection, and preservation of the primary chart traces.

## EAF-18 three-signal scatter — 2026-12-08

- Forty-three Python tests and the Node cursor suite passed. Two private-recording tests skipped. Source checks verified same-sample finite triplets, repeated X values, filtering, recording attribution, original sample numbers and timestamps, missing tags, and the 25,000-point limit.
- Edge against a fresh Windows extraction verified color-coded X–Y with a shared color scale, 3D scatter with the third signal on Z, filtered and individual-recording results, missing-tag notices, and preservation of primary chart traces and a pin.

## EAF-19 correlation matrix — 2026-12-08

- Forty-two Python tests and the Node cursor suite passed. Two private-recording tests skipped. Generated recordings covered positive and negative correlation, calculated values, pairwise nonfinite exclusions, the active filter, recording isolation, constants, missing signals, insufficient pairs and selection limits.
- Edge against a fresh Windows extraction verified the sample counts, X–Y eligibility, filter changes, the recording selector in overlay and individual modes, missing and constant signals, an empty selection, and preservation of the main chart traces.

## v1.6 Correlation recording picker — 2026-12-09

- In Edge against the previous source, two generated recordings with the same filename and start timestamp had identical labels in the Correlation picker. The main picker already distinguished the pair.
- Edge against source and the freshly extracted Windows engine verified distinct labels that match the main picker and selected each recording by its own ID. The correlation coefficient changed from +1 to −1 with the selection.
- The Windows build passed the Node cursor and archive/engine checks. Of 73 Python tests, 71 passed and the two optional private-recording tests skipped.

## EAF-16 X–Y curve fitting — 2026-12-08

- Thirty-seven Python tests and the Node cursor suite passed. Two private-recording tests skipped. Source checks covered fit accuracy, per-recording isolation, filtering, unsupported settings, saved views, and unchanged sample traces and CSV output.
- Edge against the freshly extracted Windows package verified linear, quadratic, and cubic overlays on generated recordings, including the fit range, sample count and R², repeated-X handling, saved view restoration, turning the fit off, and returning to UTC.

## EAF-14 chart styling and image export — 2026-12-08

- Thirty-five Python tests and the Node cursor suite passed. Two private-recording tests skipped. The source test covered legacy style defaults, validation, save/reopen, and unchanged plot data.
- Edge against the freshly extracted Windows package verified grid and legend preferences on four stacked WebGL panels, preserved samples and zoom/pins, and style persistence in saved views and JSON. Downloaded 2× PNG and 1× JPEG files had the expected signatures and pixel dimensions. The existing 2× PNG toolbar shortcut and chart scrolling in a 1280 × 600 viewport also passed.

## v1.6 chart grid lines — 2026-12-09

- With **Grid lines** enabled in Edge, moving the only signal from Y left to Y right or either outer axis removed every horizontal grid line. The vertical X grid lines still appeared.
- With generated recordings, Edge verified the fix against source and the freshly extracted Windows package. The check covered all four Y axes individually, one horizontal grid in shared charts with and without a Y-left signal, one grid per stacked panel, and turning the grid off and back on.
- The Node cursor and Windows archive and engine checks passed. Of 58 Python tests, 56 passed and the two optional private-recording tests skipped.

## EAF-15 overlay performance — 2026-12-08

- Compared the build from before EAF-15 with a fresh EAF-15 Windows extraction on the same host. The test overlaid four generated recordings with 45,000 samples and four selected signals each, for 720,016 trace slots including gaps. Statistics were enabled. The generated data included nonfinite samples and a recording gap. The filter case kept samples with the first signal at or above 40.
- Across four requests per case, median loopback plot responses went from 0.670 to 0.277 seconds for elapsed time, 1.232 to 0.807 seconds for X–Y, and 0.470 to 0.094 seconds for filtered elapsed time. The response SHA-256 matched before and after for every case. These timings cover the local HTTP response through the complete body. Browser rendering time was not measured.
- Thirty-five Python tests and the Node cursor suite passed. Two private-recording tests skipped. Packaged Edge checks covered event alignment, original sample values, timestamps, preview and saved views.

## EAF-13 saved-view organization — 2026-12-08

- Thirty-four Python tests and the Node cursor suite passed. Two private-recording tests skipped. Source checks covered legacy defaults, group validation, saving and reopening a group, and moving an existing view by name.
- Edge against the extracted Windows package verified case-insensitive search, alphabetical choices, no matching views, export/import, moving a view between groups and reopening it. The existing one-chart smoke checks also passed.

## v1.6 saved-view replacement — 2026-12-09

- Edge against the previous source reproduced a silent overwrite by importing a generated view named ` Heat review ` over `Heat review`. The guarded HTTP regression checks a settings file updated by a separate session, the 409 response with the trimmed name, byte-for-byte preservation, creating a new name, and replacing an existing name explicitly.
- Edge against source and the freshly extracted Windows engine confirmed that import and a save from a page with an older view list both prompt before replacement. Declining preserved the existing settings, confirming saved the replacement, and saving a new name required no prompt.
- The Windows build passed the Node cursor and archive/engine checks. Of 56 Python tests, 54 passed and the two optional private-recording tests skipped. The packaged settings recovery check also passed.

## v1.6 saved-view picker identity — 2026-12-09

- Edge reproduced a selection mismatch by customizing the first standard view, saving it under its prefilled name, and reopening the page. The standard view’s signals were applied, yet the custom copy was selected and its Delete view button was enabled.
- Edge against source and the freshly extracted Windows engine checked reopening the page, selecting each same-name view, importing another custom copy, and clearing the saved selection by choosing a new X signal. A selected view with two spaces in its name stayed selected while it matched the search, and deleting it preserved the other views.
- The guarded-save browser regression and packaged settings recovery check also passed. The Windows build passed the Node cursor and archive/engine checks. Of 61 Python tests, 59 passed and the two optional private-recording tests skipped.

## v1.6 duplicate saved-view names — 2026-12-09

- Edge against the previous source saved a new view over a generated settings file containing two views with the same trimmed name. The resulting file had silently lost the earlier definition.
- The source regression verifies that Save and Delete preserve the file byte for byte, including from a session opened before the duplicate file appeared. Edge against source and the freshly extracted Windows engine verified the warning and successful saves after repairing the generated settings file with distinct names.
- The Windows build passed the Node cursor and archive/engine checks. Of 69 Python tests, 67 passed and the two optional private-recording tests skipped. The packaged settings recovery check passed.

## v1.6 stale saved-view deletion — 2026-12-09

- Edge against the previous source showed that an older tab could delete a view that another tab had removed and recreated under the same name with different signals. The HTTP regression verifies that an older revision now preserves the replacement byte for byte and the current revision permits deletion.
- Edge against source and the freshly extracted Windows engine checked the same two-tab workflow with and without uploading a generated recording in the older tab. The upload refreshed the list of saved views while the chart kept the previously applied settings. After reselecting the current view, saving an update and deleting it both succeeded.
- The guarded Save and saved-view picker regressions also passed in Edge against source. The Windows build passed the Node cursor and archive/engine checks. Of 72 Python tests, 70 passed and the two optional private-recording tests skipped. The packaged settings recovery check passed.

## v1.6 confirmed saved-view replacement — 2026-12-09

- Edge against the previous source reproduced a lost update by holding the first tab’s write after confirmation while a second tab saved its own settings. The earlier approval still overwrote the newer settings when released.
- The source HTTP regression checks byte-for-byte preservation after a separate session saves a newer definition. Edge against source and the freshly extracted Windows engine confirmed the same behavior through both Save and Import. A fresh confirmation permits the replacement.
- The packaged settings recovery, Node cursor, and archive/engine checks passed. Of 74 Python tests, 72 passed and the two optional private-recording tests skipped.

## EAF-09 event alignment — 2026-12-08

- Thirty-one Python tests and the Node cursor suite passed. Two private-recording tests skipped. Generated recordings covered first rising and falling crossings, missing tags, invalid crossings through gaps and nonfinite samples, filtering, exports and saved-rule reload.
- Edge against the extracted Windows package verified two aligned recordings with different event times, original UTC and sample values, aligned preview, saved-rule restoration, clearing the rule and switching to UTC.

## EAF-10 annotations and measurements — 2026-12-08

- Thirty-two Python tests passed and two private-recording tests skipped. The added source checks covered matching context after reopening recording contents in reverse order, distinct aligned context, two writer sessions, scoped removal, invalid inputs, and preserving damaged settings. The Node cursor suite covered signed UTC, elapsed and X–Y deltas including differing Y scales.
- A generated recording in the freshly packaged Windows build passed an Edge smoke check for saving a named point and a measurement, restoring exact pins, switching X mode and hiding the saved items, returning them in a new engine session, and removing a saved point.

## v1.6 annotation pin capacity — 2026-12-09

- Edge reproduced the problem with a generated recording and nine temporary pins. **Show** refused a saved measurement whose two endpoints were captured at the same coordinate.
- The Node regression and Edge against source and the freshly extracted Windows package verified that identical endpoints use the one open slot. A measurement that needs two slots leaves all nine pins intact, and showing the same item again reuses the restored pin.
- The Windows archive and engine checks passed. Of 61 Python tests, 59 passed and the two optional private-recording tests skipped.

## v1.6 cursor precision — 2026-12-09

- Edge reproduced the issue with a generated recording. The previous cursor and pin rows displayed two positive Y coordinates as zero and the saved measurement showed their negative difference as -0.
- The Node regression covers positive and negative small values, ordinary decimals, aligned time and X–Y measurement summaries. Edge against source and the freshly extracted Windows engine verified distinct live and pinned coordinates, a negative Y difference near -1.11e-10, and restoration of both pins from the saved measurement.
- The Windows build passed the archive and engine checks. A separate packaged Edge check exercised stacked-chart zoom and pin retention, saved style, and PNG and JPEG downloads. Of 55 Python tests, 53 passed and the two optional private-recording tests skipped.

## UTC cursor at sub-millisecond zoom — 2026-12-09

- In Edge with a generated recording, mouse-wheel zoom to a valid 0.8 ms UTC range hid the crosshair and showed **Outside current zoom** while the pointer was inside the chart.
- Edge against updated source and the freshly extracted Windows package kept the crosshair visible. Two pins aligned with the clicked pixels and their saved measurement included a positive difference of about 0.4 ms. This passed with generated timestamps near 1970 and in 2026.
- The Node regression covered fractional UTC range bounds, explicit offsets and a range crossing the Unix epoch. The Windows archive and engine checks passed. Of 71 Python tests, 69 passed and the two optional private-recording tests skipped.

## Quick pin placement — 2026-12-09

- In Edge with a generated recording, two clicks half a chart width apart and roughly 180 ms apart added both pins but reset the zoom to the full range.
- Edge against updated source and the freshly extracted Windows package kept the chosen range while placing both pins. A same-location double-click still reset zoom and preserved the existing pins.
- The Node cursor suite and Windows archive and engine checks passed. Of 73 Python tests, 71 passed and the two optional private-recording tests skipped.

## Chart toolbar pin handling — 2026-12-09

- Edge reproduced the bug with a generated recording. Pressing the lower part of the **Pan** button switched modes and incorrectly added a temporary pin.
- Edge against source and the freshly extracted Windows package verified that **Pan**, **Zoom**, and the toolbar PNG shortcut keep the pin list intact. A click in the plotting area still adds a pin, the PNG downloaded successfully, and **Pan** stayed separate from pin clicks on the WebGL scatter chart.
- The Node cursor suite and Windows archive and engine checks passed. Of 66 Python tests, 64 passed and the two optional private-recording tests skipped.

## Chart double-click pin handling — 2026-12-09

- With a generated recording open in Edge, two clicks at the same location about 410 ms apart reset the chart and also left one unwanted pin.
- Edge against updated source and the freshly extracted Windows package verified that the same gesture returns to the full range with zero pins and that a subsequent single click adds one pin. Separate packaged checks passed for stacked-chart pin retention and PNG and JPEG downloads.
- The Node cursor suite and Windows archive and engine checks passed. Of 73 Python tests, 71 passed and the two optional private-recording tests skipped.

## EAF-08 synchronized charts — 2026-12-08

- Thirty Python tests and the Node cursor suite passed. Two private-recording tests skipped. The new source check covers the default for older views, save/reload, invalid options and unchanged plot data.
- Edge testing against the extracted Windows package used a generated recording. It verified four separate Y panels, shared X zoom from a lower panel, panel-local pins including after scrolling, and saved layout restoration. The browser also checked UTC and X–Y modes and ran the existing one-chart label, hover and import/export smoke checks.

## EAF-11 recording management — 2026-12-08

- On December 9, Edge reproduced identical picker, include, and remove labels for three generated files with the same filename. The corrected package gave each file a distinct label, used the same labels in chart hover details, and removed only the selected copy. Two files in the test had the same UTC start.

- Thirty Python tests and the Node cursor suite passed. Two private-recording tests skipped.
- Edge checks against the source viewer and extracted Windows package used three generated recordings. Filename search left the current chart and individual cycling intact. In overlay mode the browser verified case-insensitive matching, empty results, bulk inclusion and exclusion scoped to the matches, cleared searches, and restoration of an overlay after excluding every recording.

## v1.6 recording refresh order — 2026-12-09

- Edge against the previous source reproduced a stale file list after two removals. The browser held the first state response until after the second was applied. The engine retained one generated recording, but the picker showed two after the earlier action finished.
- Edge against source and the freshly extracted Windows engine verified that the picker, file list, and overlay retain only the recording still in the engine after the delayed refresh completes or fails. The test also released the earlier response first while the newer response was pending and verified that controls waited for the newer state.
- The Windows build passed the Node cursor and archive/engine checks. Of 63 Python tests, 61 passed and the two optional private-recording tests skipped. The packaged settings recovery check passed.

## EAF-12 folder date selection — 2026-12-08

- Thirty Python tests and the Node cursor suite passed. Two private-recording tests skipped.
- Edge testing against source and the extracted Windows package used generated recordings. It exercised the browser folder input, inclusive local-day boundaries over the Central daylight-saving transition, invalid and empty ranges, nested and non-RPH exclusion, and changing folders. A corrupt RPH was reported while the valid match loaded. The existing direct file picker also loaded a recording.
- For the saved-folder follow-up, thirty-nine Python tests and the Node cursor suite passed. Two private-recording tests skipped. Tests covered per-user persistence, preserved damaged settings, stale paths across windows, and same-origin JSON requests. The UNC syntax check saved a placeholder path without contacting a share.
- Edge against source and the freshly extracted Windows package verified that saving and restarting leave recordings unloaded until requested. The checks used generated local files and covered inclusive dates, detecting new files, deduplication, partial results, an unavailable folder, forgetting the path, and the one-time folder picker. Access to the site's network share and date parity with AMI Reporter remain unverified.

## v1.6 saved-folder changes across windows — 2026-12-09

- Edge against the previous source reproduced the problem with two tabs and temporary local folders. After the second tab saved a different folder, **Forget folder** in the first tab erased it.
- The source HTTP regression verifies that stale Save and Forget requests preserve the settings file byte for byte after a change from a separate session. A save or forget using the current path succeeds.
- Edge against source and the freshly extracted Windows engine checked the conflict message by the folder controls, retention of an unsaved path, and successful Save and Forget after refreshing the page. The packaged settings recovery, Node cursor, and archive/engine checks passed. Of 67 Python tests, 65 passed and the two optional private-recording tests skipped.

## GalEngTools release candidate — 2026-12-08

- On Windows, 29 Python tests and the Node cursor suite passed. Two private-recording checks skipped because the fixtures were unavailable.
- The extracted v1.3.0 candidate passed an Edge smoke test with a generated VisualKB recording. Packaged engine checks covered solid overlays, inclusive AND filtering, statistics, sample preview and CSV. The launcher passed a six-file automated drop with generated legacy and VisualKB recordings.
- The private release endpoint returned HTTP 404 to an anonymous client. The updater uses that response to open the organization’s Releases page in the user's browser. Updater syntax and the anonymous response were checked separately.

## EAF-05 four Y axes — 2026-12-08

- Twenty-one Python tests passed. Two private-recording tests skipped. The source regression covered four trace assignments, generated values, older defaults and saved outer bounds. The JavaScript cursor suite included outer-only pin capture.
- In the freshly extracted Windows package, the browser displayed four separated scales, applied exact outer bounds and tick spacing, restored all four assignments from a saved view, and preserved applied bounds when an unfinished outer-axis edit was hidden. Cursor pins retained the outer values through zoom and worked with only the outer right scale populated.
- The package and browser checks used generated recordings. The published Windows release remains v1.1.0.

## EAF-04 manual axis configuration — 2026-12-08

- Twenty Python tests passed. Two private-recording tests skipped. New tests cover validation, legacy defaults, saved-view round trips, UTC units and unchanged plot data and statistics. The JavaScript cursor suite and inline syntax passed.
- The fresh Windows extraction passed axis validation and UTC saved-view persistence over HTTP. Its frontend bytes matched the source.
- Browser checks on the packaged build covered exact numeric bounds and ticks on all three axes, invalid bounds, zoom and Reset axes, automatic ranges, and saved-view restore. UTC values displayed the recorded clock on a Central-time machine, with numeric tick intervals converted from seconds. Both X mode and X tag changes cleared the old X formatting and kept applied Y settings.
- These checks used generated recordings and a local build. The published Windows release remains v1.1.0.

## EAF-06 sample preview and CSV — 2026-12-08

- Twenty-four Python tests passed and two private-recording checks skipped. Generated fixtures covered a 100-row preview and 206-row CSV, time and X–Y modes, filter and nonfinite exclusions, calculated values, original sample order, gaps, millisecond UTC, spreadsheet text escaping and local origin enforcement. The JavaScript cursor suite and inline syntax check passed.
- The fresh Windows ZIP extraction served frontend bytes matching source. Its HTTP routes returned a 100-row preview and 206-row time CSV, and a six-row filtered X–Y CSV with calculated values and decreasing X in recorded order.
- The browser preview revealed the table when opened. A native download returned 206 rows in time mode and six filtered X–Y rows with recorded and calculated signals. File content was checked after each download.
- The published Windows release remains v1.1.0.

## EAF-03 signal statistics — 2026-12-08

- Seventeen Python tests passed. Two private-recording tests skipped. New checks cover filtered recorded and calculated signals, missing X/Y, the last valid value in recording order, and stable arithmetic for large and mixed-magnitude samples. The JavaScript cursor tests and inline syntax passed.
- The fresh Windows ZIP extraction served frontend bytes matching source. Its engine passed HTTP checks for optional statistics, filtered X–Y overlays, calculated signals and a mixed-magnitude mean.
- Browser checks on the extracted package covered opening and collapsing the table, filter refresh, calculated rows, X–Y, stable results through zoom, and a no-match filter. At 1280 × 720 the main pane scrolls with the statistics open and the chart retains plotting space.
- These checks used generated recordings and a local build. The published Windows release remains v1.1.0.

## EAF-02 calculated variables — 2026-12-08

- Fourteen Python tests passed. Two private-recording tests skipped. New coverage includes same-sample formula alignment, filter exclusions, nonfinite operands and intermediate results, missing inputs, invalid formulas and saved-view reload. The JavaScript cursor suite and inline script syntax passed.
- The fresh Windows ZIP extraction served frontend bytes matching source. Synthetic HTTP checks covered overlays, missing formula inputs, X–Y timestamps, sample filtering and formula persistence. The source ZIP included the formula module.
- Browser checks against the extracted package covered adding, editing, rejecting an invalid expression, saving, clearing and restoring a calculation. X–Y mode prompted for a recorded X when only a calculation was selected on Y.
- These checks used generated recordings and a local build. The published Windows release remains v1.1.0.

## EAF-07 signal labels and units — 2026-12-08

- Twenty-three Python tests passed. Two private-recording tests skipped. Generated tests cover optional fields, Unicode unit text, saved-view reload, legacy defaults, and unchanged trace IDs, sample pairs, filter counts and statistics. The JavaScript cursor suite passed.
- A fresh Windows ZIP extraction served the same viewer HTML as the source. An isolated Edge browser check used a generated RPH and covered literal chart and hover text with punctuation, statistics, named-view save and restore, JSON export and import, and clearing each field. The recorded tag remained selectable for filters and values retained their original scale.
- These checks used a local build. The published Windows release remains v1.1.0.

## v1.0.0 release evidence

The Windows runtime was tested as built, then zipped, freshly extracted and tested again. The shipped `viewer.html` and `cursor_tools.js` were byte-compared with the browser-tested sources. Runtime ZIP: approximately 51.1 MiB.

SHA-256 for `Dauch_EAF_Graph_Viewer_Windows.zip`:

```text
C2F74BBA88AADBA540181F0D439E042A26E2FABAD64EF43657E1A196692FC112
```

| Check | Result and scope |
| --- | --- |
| Full original workspace regression | 19 Python test methods passed: six analysis, five report and eight graph tests. CSV predecessor code is not part of this graph repository. |
| Graph source tests | All eight passed with local RPH recordings. Repeated after portable fixture discovery was added. |
| Pin JavaScript tests | Passed: dual-axis/UTC/reversed-axis math, ten-point cap, immutable values, remove/reuse, context changes, single clicks, rapid separate clicks, drag, double-click, cancel and right-click handling. |
| Fresh extracted packaged engine | Passed: one private RPH plus five derived comparison variants, individual preset plots, overlays, all signals individually, all available line widths and plot modes, saved-view restart, malformed-file rejection and offline asset loading. |
| Packaged Windows launcher | Passed: starts its engine, accepts an automated multi-file drop event and loads the expected recordings, re-enables selection and closes its owned engine. Inputs included a derived variant. This was event injection, not a physical mouse drag. |
| Browser, actual packaged engine | Passed: ten pins, rejection of an eleventh, remove/select/clear, Live cursor, persistence after pointer leaves, wheel/drag zoom, double-click reset, scatter and both modes, right-only axis, UTC timestamps, context clearing and file cycling/filtering. |
| Stale/error rendering | Plot-limit error hid the old chart and cleared pins; rapid style changes completed without final-run browser errors. Corrected trace IDs survived file filtering. |
| Layout | Final 1912 × 948 viewport had equal document/viewport dimensions, without page overflow. Sidebar remained independently scrollable. |

## Bugs found and fixed

1. **Rapid plot/resize races:** overlapping renderer mutations could raise internal Plotly errors. Rendering and resize now share an ordered queue; stale responses are discarded.
2. **Wrong chart under new controls:** failed or pending updates could leave an older graph visible beneath a new heading. The chart is now hidden until the requested render succeeds.
3. **Filtering crash from trace IDs:** punctuation in a trace identifier was interpreted as a CSS selector. Stable trace IDs now use a letter-prefixed hexadecimal hash, with a regression check.
4. **Native timer binding:** the pin timer initially inherited an invalid browser invocation context. Timer calls now use explicit wrapper functions.
5. **Right-only coordinate capture:** crosshair geometry could depend on a missing left-axis layout. It now uses the populated axis geometry.
6. **Accidental or lost pins:** drag release may occur over Plotly's temporary cover, and rapid clicks can be confused with double-click reset. Window capture, movement thresholds and delayed click handling separate these cases.
7. **Pin drift after zoom:** original coordinates are immutable; each axis is projected independently, and off-screen points retain their table readings.
8. **Overlay count/style inconsistency:** file filtering now updates the counter, and remaining files retain their assigned line/marker styles.
9. **Zoom lost on cosmetic changes:** the persistence key now reflects semantic chart context, excluding color/width/style.
10. **Damaged view overwrite risk:** non-list JSON roots and invalid settings are rejected before use. Original settings are retained; saved views are reloaded safely across sessions.
11. **Misleading saved-view selection:** applying a preset clears an unrelated saved-view dropdown selection.
12. **Launcher startup cleanup:** failed startup clears the unusable URL, disables opening and terminates the owned failed engine. Local uploads explicitly bypass proxies and use bounded network timeouts.

## Limits of the evidence

This is a tested local Windows build, not a guarantee of zero defects. No clean-machine installer qualification, code-signing setup, long-duration endurance test or complete browser/Windows matrix was performed. Files with other RPH layouts are unverified. Rendering millions of points can be slow before the guard is reached.

Pins are cursor coordinates, not per-signal sampled values. They are temporary, are cleared on chart-context changes, and are absent from PNG export. Saved views do not persist recordings or zoom. The five preset groupings are project choices, not vendor-certified diagnostics. Units/scaling and alarm thresholds remain site-documentation questions.

## v1.0.1 local program guides — 2026-11-13

This is a documentation/package update. Every original v1.0.0 ZIP entry, including the engine, launcher, frontend and dependency files, was compared byte-for-byte with the new ZIP and matched. The additions are local `README.md`, `PROGRAM-GUIDE.md` and `Open Guides in VS Code.cmd`. The v1.0.0 release assets remain unchanged.

The guides cover the program itself: startup, features, standard views, axes, controls, pins, saved views, file comparisons, a complete Sergio walkthrough, troubleshooting and recovery. All relative guide links and heading anchors were checked in the fresh extraction. The opener ran successfully with installed VS Code; an isolated environment without VS Code displayed the documented fallback instructions and made no installation/settings changes. VS Code preview formatting is standard Markdown; this package check did not include a new visual preview acceptance test.

The freshly extracted engine started successfully and served the viewer page, cursor script and session state. This was a startup/asset smoke check, not a repeat of the full v1.0.0 browser or recording test matrix. No new clean-machine, restore, signing or broad compatibility acceptance is claimed.

Windows ZIP SHA-256:

```text
60f7b8f70076b6659a9bad0fb360ff0d4773d2153772ad5063f8e583a8162945
```

The release checksum manifest covers both Windows and source archives. The source package includes the complete documentation and packaging changes. Neither archive includes private recordings.


## v1.1.0 X–Y plots — 2026-11-13

This runtime release adds true signal-versus-signal plotting. It was rebuilt in a clean virtual environment using the pinned dependencies. The smaller archive reflects the clean build environment; it is not a reuse of the previous runtime ZIP.

| Check | Result and scope |
| --- | --- |
| Source regression | All 11 Python methods passed, including both private-real-recording checks (no skips). Node coordinate/pin regressions and inline JavaScript syntax passed. |
| Pairing correctness | Generated-from-scratch recordings verified same-row X/Y pairs, repeated/decreasing X, gap insertion, timestamps, left/right Y, identity X=Y, missing X, NaN/infinity handling and isolation across recordings. Old time views and invalid X settings were checked. |
| Fresh extracted engine | Passed against one real RPH plus five derived variants: all 644 columns individually on Y and as X; 30 individual preset plots; five preset overlays; six-file X–Y in Lines, Scatter and Both; line widths; saved time/X–Y views after restart; malformed-file rejection; offline assets. |
| Actual Windows launcher | Automated WinForms drop harness loaded multiple recordings including a derived variant and re-enabled file selection. This is event injection, not physical mouse dragging. |
| Browser with packaged engine | Local recording checks covered X/Y selection, right-only Y, overlays and filtering, individual cycling, UTC/time switching, same-sample tooltip timestamps, ten-pin cap, wheel zoom and double-click reset, unchanged pinned values after zoom, context clearing, saved-view restore/reload and exported X/Y JSON. |
| Error recovery | Missing X remained selected and was reported per file. Five-million-point rejection hid the old graph and cleared pins. Selecting a valid saved view recovered. No JavaScript warnings/errors were observed during the final valid-view checks. |
| Layout/races | Rapid Lines/Scatter/Both changes and a 1366 × 768 viewport check passed. Long Y descriptions are capped; Plotly's redundant responsive handler is disabled in favor of the existing serialized resize queue. The 1912 × 948 view had no document overflow. |
| Archive/guides | Shipped frontend bytes matched the browser-tested source. Local Markdown links/anchors passed. No RPH/CSV recordings or drop harness are included. The local README, walkthrough and START HERE explain X/Y selection and rollback limitations. |
| Notices | Project MIT notice, matching Python notice and available distribution notices were included. The collector reported no distributions with zero notice files in the clean environment; this is not a complete legal or vendored-component audit. |

Browser testing was against the newly built packaged engine; the fresh extracted ZIP engine was separately exercised by the automated suite. The exported configuration JSON was inspected after the browser download completed. A new native Import file-picker round trip was not performed; X–Y save/validation/restart is covered by source and packaged tests. Historical v1.0.0 interaction evidence above remains dated evidence, not a claim every earlier browser action was repeated.

The original RPH files remained local and unchanged. No clean-machine or broader browser/Windows qualification, physical drag acceptance, signing or Sergio end-user acceptance is claimed. Pins remain temporary cursor coordinates, not sampled readings. v1.0.x cannot read new X–Y views; preserve pre-upgrade settings for rollback.

Windows v1.1.0 ZIP SHA-256:

```text
aa813c5466a54981945a6b5d312567dad0294b990f0fefebeec8833f3b97da6f
```

The source archive and release manifest bind this dated source/documentation snapshot. The final packaging pass refreshed only local documentation/notices; runtime entries were byte-compared with the tested extraction.

## Release and compatibility review — 2026-12-08

- GitHub's latest release is [v1.1.0](https://github.com/TheIlluminate92/dauch-eaf-graph-viewer/releases/tag/v1.1.0). Its tag resolves to source commit **1ba2b564b71e16055eb52ab0b4ec16cd0f07fc46**, which was also the head of main at review time.
- Downloaded the Windows ZIP and its checksum manifest from the release. The ZIP's SHA-256 matched the manifest and the dated v1.1.0 digest above.
- The audited source includes local build and packaging scripts. The source tree had no GitHub Actions workflows and GitHub listed no Actions runs. The published release is the verified download. An automated Windows build could not be verified.
- A newer RPH failed to open according to a project discussion. The exact error, producer build and file bytes were unavailable for this review. The producer change is a possible explanation. The source still validates the single observed layout in the [format notes](ARCHITECTURE.md#observed-rph-layout).
- This review verified the release download and inspected source and repository history. The packaged and browser tests recorded above are historical. The newer recording and clean-machine acceptance remain unverified.

## EAF-01 sample filtering — 2026-12-08

- Source tests passed with generated recordings. They cover filtering with a tag outside the plotted Y selection, time and X–Y alignment, nonfinite filter values, skipped files, zero matches, clearing the rule, validation and saved-state reload. Eleven Python tests passed and the two private-recording checks skipped. The JavaScript cursor tests and inline script syntax check passed.
- Browser checks with generated recordings covered applying, clearing and restoring a saved filter, separate overlay counts, a missing filter signal, switching to X–Y and zero matches.
- The fresh Windows ZIP extraction served byte-identical frontend files. Its engine passed HTTP checks for all four comparisons, overlay counts, X–Y pairing and saved-rule persistence.
- This is validation of a local development package. The newer RPH report, private-recording browser checks and clean-machine acceptance are still open.

## v1.6 elapsed-time precision — 2026-12-09

- Against the previous source, an Edge check with a generated recording showed zero filter matches for an inclusive range of exactly 1.001 minutes. The expected sample occurred at 60.060 seconds from the start. Another generated recording exposed fractional milliseconds on the UTC plot even though every recorded timestamp used whole milliseconds.
- Source tests cover all four elapsed comparisons and the inclusive range, exact elapsed and UTC plot coordinates, event-aligned coordinates, hover metadata, preview, CSV and heat summary duration.
- Edge against source and the freshly extracted Windows engine verified that the elapsed filter, chart, heat summary and X–Y hover refer to the same sample. The UTC chart displayed each of three consecutive recorded milliseconds. The package verifier passed for both generated recordings.
- The Windows build passed the Node cursor and archive/engine checks. Of 60 Python tests, 58 passed and the two optional private-recording tests skipped.

## EAF-20 recording comparison heatmaps — 2026-12-08

- On December 9, the previous Windows engine returned zero for a bin containing `1e16`, `1` and `-1e16`. The corrected engine returned one third, kept the blank bin empty, and preserved all counts. The source regression and extracted Windows engine API check both passed.

The source suite passed 42 tests, with two private-fixture skips. The Node cursor suite passed. Source checks verified shared bin edges, exact boundary assignment, alignment, active filters, missing signals, empty cells and finite means for large calculated values. Edge against the freshly extracted Windows package verified both comparison modes, bin changes, eligible sample counts and unchanged main traces using generated recordings.

## VisualKB header compatibility (2026-12-08)

The original reader reproduced the reported signal-count failure. The updated source accepted the private recording and generated a chart trace. The synthetic regression compares names, samples, timestamps and gaps across both header layouts and checks truncated input. Ten Python tests and the Node cursor suite passed. Two older private-fixture tests were skipped. Windows package and browser verification remain open.

## Solid recording lines (2026-12-08)

The overlay regression verifies that two recordings both use solid lines while preserving samples and gaps. The Python suite passed 28 tests with two private-fixture skips, and the Node cursor suite passed. Windows package and browser checks were not run.

## Windows updater (2026-12-08)

Windows launch, install, restart, and rollback acceptance require two versioned Windows packages. These checks remain open.

Packaging smoke test passed with placeholder executables. Both archives contain the updater script, and the Windows archive contains the specified version. The Python suite passed 28 tests with two private-fixture skips, and the Node cursor suite passed.

## Combined sample filters (2026-12-08)

The regression verifies inclusive bounds, elapsed minutes, AND conditions, per-file matches, chart gaps, statistics, CSV, and saved-view round trips. The Python suite passed 29 tests with two private-fixture skips. Node cursor and inline JavaScript syntax checks passed.

## EAF-27 packaged settings recovery — 2026-12-08

The recovery check passed with a freshly built and extracted Windows ZIP. It used generated RPH files, a temporary engine session and an isolated settings directory. The engine kept a valid recording and its plot after rejecting a truncated upload, accepted a later valid upload, preserved unreadable view, annotation and folder settings byte for byte, and reopened those settings after restoration from a copied backup. Forty-seven Python tests and the Node cursor suite passed. Two optional private-recording tests skipped.

This run exercised the packaged engine on the development host. The [acceptance plan](OPERATIONS.md#eaf-27-acceptance-checks) tracks native mixed-file batches, clean Windows and browser coverage, installer rollback and operator sign-off.

## EAF-27 Windows launcher mixed-file loading — 2026-12-09

- Published v1.4.9 Windows ZIP, freshly extracted: a single WinForms drop of a generated legacy RPH, a truncated RPH, and a generated VisualKB RPH showed a warning naming the truncated file. Only the first good file loaded.
- Fresh local Windows package: both good recordings loaded, the Windows warning named the failed file, the picker re-enabled, and a valid follow-up drop loaded. A separate six-valid-file drop passed. The harness dispatched WinForms drag events and read the actual warning dialog. Physical drag and picker-dialog operation remain for operator acceptance.
- Fresh packaged engine passed generated legacy and VisualKB parsing and plot checks and the settings recovery check. Microsoft Edge rendered both layouts in one overlay and retained both after rejecting an unrecognized recording. The Python suite had 48 passes and two optional private-recording skips. The Node cursor suite passed.

- PR review added a packaged startup-path regression. A malformed filename between two valid RPH arguments was named in the warning. Both valid recordings loaded, including a file with a non-ASCII filename, and a later drop succeeded.

## Windows updater checksum compatibility — 2026-12-09

- The unmodified v1.5.0 launcher found public v1.5.1 and downloaded the Windows ZIP and checksum. It reported that Get-FileHash was unavailable and left VERSION.txt at 1.5.0.
- In Windows PowerShell 5.1, the replacement helper matched a known SHA-256 vector and produced a different result after a one-byte change with Get-FileHash disabled in the test.
- Invoked the apply worker directly on an isolated v1.5.0 copy staged with the official v1.5.1 ZIP. It installed v1.5.1, opened the replacement launcher and its engine, kept the original version in a backup folder, and preserved the generated saved view byte for byte.

## EAF-26 and EAF-27 Windows rollback — 2026-12-09

- On Windows, the v1.5.0 launcher with the corrected updater installed the official v1.5.1 release after confirmation and started its replacement launcher and engine automatically. All 185 installed files matched the Windows release ZIP. The prior v1.5.0 launcher and generated saved-view file matched their original hashes.
- Verified the published v1.5.0 and v1.5.1 ZIP checksums, then ran them from separate disposable folders. The v1.5.0 launcher started its matching engine after rollback. Views saved in both versions reopened in both packages, the generated recording traces matched, and the settings file stayed byte for byte unchanged during rollback.
- The merged apply worker restored a disposable v1.5.0 folder after the staged replacement was made unavailable. The failure test redirected its error dialog to the console. The restored folder matched the original application files byte for byte, and its engine reopened both saved views.

## Windows engine rebuild staging — 2026-12-09

- The previous build left a generated text marker from an earlier engine in its staging directory and put it in the rebuilt Windows ZIP. The updated build replaced the staging directory and excluded the marker from the archive.
- The fresh extraction kept the existing engine executable path and passed generated legacy and VisualKB plotting. The native drop harness exercised a mixed batch and an engine exit. Edge plotted a generated recording and restored a saved view after an engine restart.

## Windows launcher version file — 2026-12-09

- An exclusive lock on `VERSION.txt` caused the previous packaged launcher to fail during startup. With the lock in place at startup, the rebuilt launcher opened without the update control, became ready, and accepted a generated RPH drop.
- A fresh extraction also passed the mixed startup batch and engine-exit checks. Edge plotted a generated recording and reopened a saved view after restarting the packaged engine.

## Windows manual test extraction — 2026-12-09

- The previous packager left a generated stale file in its manual test folder even though that file was absent from the current Windows ZIP. Repackaging replaced the folder and produced the same file paths and bytes as the archive.
- The generated engine smoke test passed against both the new ZIP and the refreshed manual extraction.

## Recorded X-axis label rendering — 2026-12-10

- Windows Edge reproduced formatting of angle-bracket text in a generated X signal label. The source and freshly extracted Windows package displayed those characters literally, kept ordinary ampersands, and preserved a literal entity spelling.
- The Windows release build passed 73 Python tests, the Node cursor suite, and archive and engine checks. Two optional private-recording tests skipped.

## Hosted recording count and formula work — 2026-12-10

IIS adapter tests used two-row generated recordings and reduced thresholds. They checked count rejection before reading an upload, capacity recovery after removal, and formula-budget rejection before evaluation. A constant history calculation within budget returned the correct mean without summing uniform samples.

A fresh IIS ZIP installed from its offline wheelhouse. Headless Edge on loopback checked a constant history calculation, the recording-limit message, reload, and replacement after removal. The Windows build passed its source, archive, and extracted engine checks. Two optional private-recording tests skipped.

## Independent IIS upload staging — 2026-12-10

Adapter tests use generated recordings to check that a second workspace can upload a small file and finish its own staged transfer while the first workspace has a transfer open. They also check transfer ownership, part size and order, abandoned transfer cleanup, and retry after the decoder is freed.

Edge tested a freshly extracted IIS package installed from its offline wheelhouse. Two browser profiles verified upload isolation while one transfer was open, and a recording larger than 2 MiB completed in two parts. HTTPS behind IIS/ARR remains a separate test-server check.

## Desktop resource limits — 2026-12-10

- Generated recordings verify inclusive date filters, deduplication, per-folder limits, bounded error details, and retention of valid files alongside file errors. Socket tests verify the inactivity timeout and handler limit with stand-ins for accepted connections, then check that a finished handler frees its slot.
- The normal loopback HTTP tests cover upload and saved-folder origin requirements.
- The Windows build ran 78 Python tests with two optional private-recording tests skipped, passed the Node cursor and archive checks, and plotted generated recordings in the extracted engine. The extracted engine also recovered a saved folder, views, and annotations after a corrupt recording was rejected.

## Desktop HTTP header deadline — 2026-12-10

- In-memory handler checks used a simulated clock and socket. Before the change, the handler accepted a request even when reading its request line or headers took more than 20 seconds. With the deadline in place, both requests closed before dispatch. A generated RPH upload with timely headers and a body read over more than 20 seconds was accepted because each body read kept the existing inactivity timeout.
- The Windows build ran 80 Python tests with two optional private-recording skips, passed the Node cursor suite and archive checks, and plotted generated legacy and VisualKB recordings through the freshly extracted engine. Edge uploaded a generated recording through the file input and displayed the expected Current1 trace.

## Hosted recording metadata and chart diagnostics — 2026-12-10

- Adapter tests used two-row generated recordings and reduced limits. They checked the exact JSON byte boundary with quotes, backslashes, and a non-ASCII filename. They also verified the staged VisualKB path, deduplication, capacity recovery on removal, and cached state. Plot tests verified that both missing-input and curve-fit details are bounded, with available traces and an omitted-detail count.
- A fresh IIS ZIP installed from its bundled offline wheelhouse. Edge on loopback checked literal signal names, chart values, the metadata limit message, replacement after removal, and the chart's omitted-detail message. Edge against the freshly extracted Windows engine verified the same labels and values and displayed the complete diagnostic list.
- The source suite passed 99 tests with two optional private-recording skips. The Node cursor suite and Windows archive and extracted-engine checks passed. The browser check exercised the loopback adapter on the development host. IIS reverse proxy and clean-machine acceptance remain open.

## EAF-30 Dauch theme — 2026-12-11

- The Windows source suite, JavaScript tests, archive validation, and extracted-engine smoke checks passed. Two optional private-recording tests skipped.
- Edge loaded a generated recording through the extracted engine, checked the chart palette and sample count, moved keyboard focus with Tab, and generated a PNG using the chart renderer.

## EAF-32 Workspace tabs — 2026-12-11

- Edge against the freshly extracted Windows engine used a generated recording to verify keyboard tab navigation, heat aggregation, signal statistics, and heat summary. Returning to Graph preserved the recording, selected signal, and zoom. At 640 pixels, the graph resized to the available width without horizontal scrolling in the workspace.
- The Windows package checks, JavaScript suite, and IIS adapter source checks passed. Two optional private-recording tests skipped.
