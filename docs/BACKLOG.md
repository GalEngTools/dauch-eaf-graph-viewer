# Feature backlog

The AMI Reporter comparison and follow-up discussion proposed EAF-01 through EAF-27. Their IDs, priorities and feature names follow that discussion. EAF-28 through EAF-32 track finalization. **Open** means the proposed capability has no verified implementation. **Partial** means part of the capability is available and the listed follow-up remains open. **Engine only** means the processing code is available on main while the viewer has no controls for it. **Implemented in source** identifies user-facing capabilities on the main branch. See the [changelog](../CHANGELOG.md) for shipped versions.

The discussion reported saving a backlog to GitHub with acceptance criteria and effort estimates. No backlog file or matching GitHub issues were present in the audited repository. The shared discussion lists the items, but omits the original criteria and estimates. The remaining work below is based on the observed gaps.

## What shipped

The viewer opens supported binary RPH recordings, plots elapsed or UTC time trends and same-sample X–Y pairs, and compares recordings by overlay or individual cycling. Five standard views and named user views are available. The left and right Y scales, signal colors, line styling, session pins and PNG export are implemented. Saved configurations can be imported and exported as JSON. See the [operator guide](USER_GUIDE.md) and [release validation](VALIDATION.md).

## AMI Reporter comparison coverage

The [shared comparison discussion](https://chatgpt.com/share/6b1819d0-bdb0-83ea-849b-36f8cc51351d) names the following workflows. This mapping covers the discussion. The original archive and manual are needed for a screen-by-screen inventory.

| Workflow in the comparison | EAF coverage |
| --- | --- |
| RPH recordings, time trends, X–Y scatter and reusable views | Present in the viewer. EAF-21 and EAF-25 track file-format follow-up. |
| Filtering, formulas, summary statistics, manual scales, four Y axes, and sample tables with CSV export | EAF-01 through EAF-05 are available in the viewer. EAF-06 is engine only. |
| Select recordings by date from a configured network folder | EAF-12. The viewer remembers a configured folder and checks it on request using inclusive local modification dates. The original AMI Reporter date basis is unverified. |
| Polynomial curves, histograms, and 3D or color-coded plots | EAF-16 through EAF-18. |
| Daily and monthly reports | EAF-23, within the reporting work tracked by EAF-22 through EAF-24. |

## P1 Core analysis

| ID | Feature | Status | Current behavior and remaining work |
| --- | --- | --- | --- |
| EAF-01 | Sample filtering | Implemented in source | Apply a threshold or inclusive range to a recorded signal or elapsed time, optionally with a second AND condition. Counts are shown per file, and saved views and JSON exports carry the filter. |
| EAF-02 | Calculated variables | Implemented in source | Define, plot and save named arithmetic formulas as Y signals. Source inputs, X and sample filter selections use recorded tags. |
| EAF-03 | Signal statistics | Implemented in source | Compare sample count, minimum, maximum, mean, population standard deviation and final valid value per recording and plotted signal. |
| EAF-04 | Manual axis configuration | Implemented in source | Set exact bounds and tick spacing for X, Y left and Y right. Saved views retain the settings. |
| EAF-05 | Up to four Y axes | Implemented in source | Assign recorded or calculated signals to two inner and two outer scales, with saved bounds and cursor coordinates. |
| EAF-06 | Data tables and CSV export | Engine only | PR #48 removed the Sample data panel and its CSV download control. The engine still provides the sample preview and CSV output. |
| EAF-07 | Custom signal labels and units | Implemented in source | Edit a display label and unit for a recorded or calculated Y signal. Views retain the text and graph values stay on their original scale. |

## P2 Heat comparison and usability

| ID | Feature | Status | Current behavior and remaining work |
| --- | --- | --- | --- |
| EAF-08 | Multiple synchronized charts | Implemented in source | Stack up to four panels by occupied Y axis. Panels share the X range, keep independent Y bounds and retain the layout in saved views. |
| EAF-09 | Heat alignment | Implemented in source | Align elapsed-time plots to the first rising or falling threshold crossing on a recorded signal in each heat. Starting at the first sample remains the default. |
| EAF-10 | Persistent annotations and measurements | Implemented in source | Save a named cursor point or the signed differences between two pins. Reopen the matching recordings and chart selection to recover them. |
| EAF-11 | Improved file management | Implemented in source | Search loaded recordings by filename and include or exclude matching recordings from the overlay together. Individual cycling and session removal remain available. |
| EAF-12 | Date-based file selection | Implemented in source | Load top-level RPH files by an inclusive range of local modification dates from a remembered local or network folder, or choose a folder once. Confirm the original AMI Reporter date basis and validate site-share access with an operator. |
| EAF-13 | Saved-view organization | Implemented in source | Optionally group named views and search by view or group name. Existing views stay available under Ungrouped. JSON export and import retain the group. |
| EAF-14 | Chart styling and image exports | Implemented in source | Saved views can store grid and legend preferences. Export the current chart as PNG or JPEG at 1×, 2× or 3× resolution. Images contain the chart without cursor or annotation overlays. |
| EAF-15 | Performance improvements | Implemented in source | Large-overlay trace conversion uses array masks and reuses the X mask across traces. The measured local plot response is faster, with identical samples, gaps and JSON output. Existing limits remain in place. |

## P3 Advanced visualization

| ID | Feature | Status | Current behavior and remaining work |
| --- | --- | --- | --- |
| EAF-16 | Curve fitting and regression | Implemented in source | Add per-trace linear, quadratic, and cubic fits to X–Y views, with an eligible pair count and R² on each fitted curve. |
| EAF-17 | Histograms | Implemented in source | Compare one Y signal's eligible sample counts across recordings with shared bins. |
| EAF-18 | 3D and color-coded scatter plots | Implemented in source | Plot three recorded signals as color-coded X–Y or rotating 3D scatter. The panel uses finite, filtered same-sample triplets per recording. |
| EAF-19 | Correlation matrix | Implemented in source | Compare up to 12 recorded or calculated Y signals within one recording. Cells show Pearson r and the number of finite pairs after the active sample filter. |
| EAF-20 | Heatmap comparisons | Engine only | PR #48 removed the Heatmap comparison panel. The engine still computes eligible means and sample counts in shared elapsed-time bins. |

## P4 Reporting and maintenance

| ID | Feature | Status | Current behavior and remaining work |
| --- | --- | --- | --- |
| EAF-21 | RDP and RPM file support | Open | Obtain format evidence and implement readers. The shipped reader handles one observed RPH layout. |
| EAF-22 | Individual heat summary reports | Implemented in source | Review one recording's original UTC range, duration, sample count and gaps alongside selected-signal statistics and the active selection scope. |
| EAF-23 | Historical trend reports | Implemented in source | Compare daily or monthly counts and selected-signal statistics across loaded recordings grouped by first-sample UTC date. |
| EAF-24 | PDF report exports | Implemented in source | Save heat summaries and historical trend tables through the browser's PDF destination. Exports include recording or date scope, active sample filters, and warnings. |
| EAF-25 | Additional RPH format compatibility | Partial | The viewer identifies legacy and VisualKB headers, and the Windows package verifier accepts local examples of either. VisualKB shipped in v1.3.0. A representative file is needed for each additional header or sample layout. |
| EAF-26 | Application versioning and update notifications | Partial | The launcher displays its version and can install updates from public GitHub releases. The corrected helper passed the v1.5.0 to v1.5.1 install and automatic restart on the Windows development PC. Rollback and recovery from a failed replacement also passed in disposable installs. |
| EAF-27 | Reliability and compatibility improvements | Partial | The packaged engine check covers corrupt uploads, preservation of damaged settings and restoration from backup. The Windows launcher mixed-file check found a batch failure and verified its fix in a local package. Installer rollback passed in a disposable install on the Windows development PC. A clean Windows desktop run and operator acceptance remain open. See the [acceptance plan](OPERATIONS.md#eaf-27-acceptance-checks). |

## Finalization

| ID | Feature | Status | Current behavior and remaining work |
| --- | --- | --- | --- |
| EAF-28 | IIS intranet hosting | Deferred to finalization | Prototype the viewer on the existing closed IIS site after the desktop backlog and Windows acceptance checks are complete. Use existing site access restrictions without an app login. Verify that simultaneous browser sessions keep uploads and saved views separate. Check representative RPH uploads, cleanup, and rollback before deployment. |
| EAF-29 | Final bug hunt | In progress | The Windows package passed heat interval navigation, saved-view JSON transfer, report PDF render and recording recovery checks. See [dated validation](VALIDATION.md#v16-exports-and-recovery--2026-12-09). |
| EAF-30 | Full Dauch theming | Planned | Carry the Dauch visual identity through the Windows launcher, browser viewer, and image exports. Check chart readability and keyboard focus after applying the theme. |
| EAF-31 | Daybreak security scan | Optional | Decide whether to run a Daybreak scan on the release candidate. If selected, review the findings and track confirmed fixes. |
| EAF-32 | App tabbing and organization | Planned | Group recording, chart, analysis, and reporting workflows into clearly named tabs or sections. Keep recording and signal selections when switching views. Verify keyboard tab order, visible focus, and navigation on a small window. |

The discussion proposed **EAF-01**, **EAF-02** and **EAF-03** as the initial feature sequence. EAF-25 is a separate compatibility investigation tied to the reported RPH open failure.
