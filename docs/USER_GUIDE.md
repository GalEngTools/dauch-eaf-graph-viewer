# Operator guide

## Open and compare recordings

Extract the Windows ZIP completely. Open the launcher and add one or several `.rph` files. The browser address begins with `127.0.0.1`, which is this computer. Keep the launcher open; closing it stops its viewer service.

If the Windows launcher cannot open a file, it names that file in a warning and continues through the batch. Close the warning to continue. Successful recordings are available in the viewer and **Add RPH files** becomes available again.

Choose **One file at a time** to use Previous/Next or the recording dropdown. **Next** moves toward higher heat numbers for files with the same prefix, and **Previous** moves toward lower ones. The dropdown uses numeric filename order. Choose **Overlay files** to draw included recordings together. The file checkboxes control inclusion in overlays; the X removes a recording from the session. Duplicate contents load only once, even under another filename.

Expand **Loaded recordings** in the sidebar to see the file list and its controls. The header shows the total loaded count, and the list scrolls inside the expanded section. Use **Find loaded recordings** to narrow the list by filename. In **Overlay files** mode, **Include shown** and **Exclude shown** change overlay inclusion for the matching recordings. Clear the search to see the full list. Searching leaves the chart and Previous/Next order intact.

When multiple loaded recordings share a filename, the recording picker, loaded list, and main overlay hover details identify each one by its UTC start and a number.

**Minutes from file start** aligns each file's first sample at zero. This is not automatic alignment to power-on, a process event, or an equivalent heat stage. **Recorded time (UTC)** compares absolute timestamps. Gaps longer than five seconds remain blank rather than being connected.

Hover over a loaded recording's filename to see whether the viewer recognized a legacy or VisualKB RPH header. If a recording opens in the original software but the viewer rejects it, keep the original file for compatibility investigation.

## Add recordings by modification date

In **Recordings**, open **Add files by date** and select a **Folder source**.

- **Choose once** opens the browser's folder picker. Set the dates, check the match count, then select **Load matching files**. Choose the folder again to pick up changes.
- **Saved folder** remembers a local, mapped drive, or UNC path in your Windows profile. Enter a full path such as `C:\Recordings` or `\\server\share\recordings` and select **Save folder**. Set the dates, then select **Load matching files**. Each load checks the current folder contents and reports matches, newly added recordings, and file errors. **Forget folder** clears the remembered path.

Both dates are inclusive and use your computer's local calendar. Leave either date blank for an open-ended range. The filter uses each file's modification date, which can differ from the heat timestamp inside the recording. It includes RPH files directly in the folder. The saved-folder scan skips linked files and subfolders and uses your existing Windows access. Saving a path or starting the viewer leaves the share untouched until you select **Load matching files**.

If another viewer window changes the saved folder, refresh the page to see the new path before saving or forgetting it.

Use a folder with at most 10,000 top-level entries. Each load handles up to 256 matching recordings and reads up to 512 MB. If the load reaches a limit, narrow the date range or use a smaller folder. The viewer counts all errors it encounters and lists the first 25.

## Five standard views

| View | Left axis | Right axis | Purpose |
| --- | --- | --- | --- |
| Power & heat progress | MWTot | MWH_PX3 | Review power and accumulated energy through the heat. |
| Phase current balance | Current1, Current2, Current3, CurrentRef | None | Compare phases, divergence, and dropouts. |
| Arc stability factors | SF1, SF2, SF3 | VoltSF1, VoltSF2, VoltSF3 | Compare changes and phase differences. |
| Impedance response | ZFeedback1, ZFeedback2, ZFeedback3 | Sp1Imped, Sp2Imped, Sp3Imped | Compare response timing and oscillation on separate scales. |
| Electrode response | EPos1_PX3, EPos2_PX3, EPos3_PX3 | RegOut1, RegOut2, RegOut3 | Inspect electrode motion and regulator-output changes. |

These groupings use the actual recorded tags. Factor meanings, engineering units, scaling, and good/bad limits require site/vendor documentation. In particular, impedance feedback and setpoints have different recorded scales: do not subtract the displayed numbers as if they were confirmed matching units.

## Customize and save a view

Search **All signals**, check the desired tags, and set each selected Y signal to Y-L or Y-R. Use the color picker to distinguish signals. A view remembers signals, axis assignments, colors, comparison mode, X axis (time or a recorded signal), line shape, thickness, and plot style.

Give the view a name and click **Save**. Choose it under **My saved views** next time. To delete a saved view, select it in the dropdown, click **Delete view**, and confirm its name. Choosing a new X signal clears the dropdown selection while leaving the saved view available. Export/Import view shares a JSON configuration with another PC. Saved views do not bind to particular recording files, zoom ranges, or pinned points.

A saved copy can use the same name as a standard view. Click the standard view button to apply the original settings, or choose the copy under **My saved views** to apply your settings.

If a selected view changes in another window, refresh the page and choose its current version before deleting it.

Saved settings live in `%LOCALAPPDATA%\Dauch\EAF Graph Viewer\views.json`. Recordings must be reopened in each new launcher session.

**Save** and **Import view** ask before replacing an existing name, including a view saved in another window. Leading and trailing spaces in a view name are ignored. Cancel to keep the existing view.

If another window changes the view before the replacement finishes, review the current view before trying again.

Use the optional **Group** field to organize views. Enter the same group name for views you want together, or leave the field empty to list the view under **Ungrouped**. Search by view or group name under **My saved views**. To move a view, select it, change or clear its group, and save under the same name. Export and import carry the group to the other PC.

## Plot one variable against another (X–Y)

1. Search **All signals** for the horizontal variable, such as `MWTot`, and click its **X** button. The viewer switches to **Recorded signal (X–Y)** and initially selects **Scatter**.
2. Check the variables you want on Y, such as `Current1`. Use **Clear Y selection** first if you want a clean comparison. Choosing a new X removes that variable from Y; you may explicitly check it again to plot a variable against itself.
3. Under **Selected Y signals**, use **Y-L** or **Y-R** for the inner scales and **Y-L2** or **Y-R2** for the optional outer scales. The **X signal** dropdown above the graph chooses the single horizontal variable.
4. Choose **Overlay files** to compare all checked heats, or **One file at a time** and Previous/Next to cycle through them.
5. Name and **Save** the view. It remembers the X variable, all Y variables, axes, colors and display settings. Export/Import includes the X selection too.

For example, X = `MWTot` and Y = `Current1` shows how phase current varies with total power. Each dot pairs X and Y from the **same sample in the same recording**. Files are never joined to one another. Hover over a dot for its X/Y values, original UTC timestamp and elapsed minutes.

Scatter is usually easiest to read for this comparison. If you choose Lines or Lines + points, samples connect in recording order: X is **not sorted**, so lines can double back. Recording gaps and missing values remain broken. A file without the chosen X signal is skipped with a visible message; it is never assigned a substitute variable.

Crosshairs and pins show the chosen X variable's value, plus the visible Y coordinates. These cursor coordinates can fall between actual samples. Changing X clears old pins and zoom. To return to a time plot, choose **Minutes from file start** or **Recorded time (UTC)** under **X axis**, or select a standard view.

## Fit a curve to X–Y samples

In **Recorded signal (X–Y)** mode, choose a recorded X signal and at least one Y signal. Choose **Linear**, **Quadratic**, or **Cubic** under **Curve fit**. A dashed curve shows each successful fit over that recording and Y signal’s observed X range. Hover over it for the fitted Y value, R², and the number of pairs used.

The fit uses only finite X–Y pairs that pass the active sample filter. Repeated X values count as separate recorded samples. If there are too few distinct X values, the chart lists the skipped fit. R² is undefined when Y is constant. Signal statistics still use the recorded or calculated samples. Save the view to retain the fit setting, or choose **Off** to show the data alone.

## Customize a Y signal's label and unit

1. Select a recorded Y signal or add a calculated signal.
2. In the sidebar, open **Signal labels and units** and choose the signal by its original name.
3. Enter a **Display label**, a **Unit**, or both. Click **Apply label and unit**. To restore the original name or remove a unit, clear its field and apply again.
4. Name and **Save** the view to reuse the settings, or use **Export view** to transfer them.

The chart legend, hover details, and **Signal statistics** use the display label and unit. Y-axis titles list their assigned variables. The main legend shows variable names and overlay tooltips identify the recording. Use the recorded tag when choosing X, building formulas, or setting a sample filter. Enter a unit that matches the scale of the plotted values. The viewer uses that unit as display text and keeps the values on their original scale.

## Plot a calculated signal

Open **Calculated signals** below the Y selection. Enter a name, then enter a formula such as `Current1 - Current2` and click **Add calculation**. Use recorded tags, numbers, parentheses and the operators `+`, `-`, `*` and `/`. For a tag with spaces or punctuation, use `signal("tag name")`. Match the recorded tag's spelling and case.

The calculation appears under **Selected Y signals**, where you can set its axis and color, edit it or remove it. Formulas apply separately within each recording and use values from the same sample. The existing sample filter applies to calculated and recorded traces. Missing source tags skip the calculation for that recording. Nonfinite inputs, division by zero and overflow leave gaps in the trace.

Save or export the view to keep its formulas. Formula inputs, X and the filter signal use recorded tags.

## Filter recorded samples

Expand **Sample filters** in the left sidebar. Choose a recorded signal, a comparison and a threshold, then click **Add condition**. For example, select **Current1**, **>**, and **5** to show only samples above 5 in the signal’s recorded units. The filter signal can differ from the plotted variables. **Between** includes both bounds, and **Minutes from file start** can be used as the filter signal.

Elapsed filters use the recording’s millisecond timestamps. For example, **Between** 1.001 and 1.001 minutes matches a sample taken exactly 60.060 seconds after the first sample.

Add up to 32 conditions. A sample must satisfy every checked condition. Uncheck a condition to pause it or use its × button to remove it. With every box unchecked, the graph shows the unfiltered samples. The collapsed header shows the active count. Saving or exporting the view keeps each condition and its checkbox state.

The chart caption shows matching sample counts. Missing filter values are excluded, and a recording without a signal used by an active condition is identified and skipped. The graph keeps original sample positions and breaks lines across excluded rows and recording gaps. Changing the active filters resets zoom and pins.

## Align recordings to an event

Choose the elapsed-time X axis, then open **Heat alignment**. Select a recorded signal, choose a rising or falling crossing, and enter the event threshold. Click **Align to event**. For each recording, zero marks the first sample at or beyond the threshold after a valid sample on the other side. Missing values and gaps over five seconds don't count as crossings.

Recordings without the event are listed in the graph message. Hover over a trace to see its original UTC timestamp and aligned time. Elapsed-time sample filters still use minutes from file start.

Click **Use file start** to clear the rule. Save the view to reuse the event rule. UTC and X–Y plots use their original X coordinates.

## Set manual axis bounds and tick spacing

Open **Set Y and X scale ranges** above the chart. Enter a **Minimum** and **Maximum** on the **Y left** or **Y right** row to set that scale independently. The X and any active outer Y scales can also have their own bounds. Leave both fields blank for automatic bounds. Enter a positive tick spacing for any axis, or leave it blank for automatic spacing. Click **Apply scale ranges** to update the chart.

Elapsed X uses minutes. A recorded X signal and either Y scale use the values plotted on that axis. In UTC mode, enter UTC dates and times for the X bounds and seconds for tick spacing.

You can still zoom and pan after applying bounds. **Reset axes** returns to the configured ranges. **Use automatic axes** clears the settings. Saved and exported views keep the applied settings. Changing the X mode or X signal clears its settings, and the Y settings stay applied.

## Stack synchronized charts

The main chart keeps its plotting space as you open reports. Scroll the main column to reach the analysis panels below it.

Assign the signals you want to compare to different Y axes, then choose **Chart layout → Stack by Y axis**. Each occupied Y axis gets its own panel, up to four. Recordings selected for overlay appear together in each panel.

Zoom or pan in any panel to move the shared horizontal range. Each panel keeps its own Y scale and manual settings. The vertical cursor follows the same X coordinate across the panels, and a pin records the Y coordinate of the panel you clicked. Switching the layout clears existing pins. Save the view to reuse the layout and signal assignments.

## Move between workspaces

Use **Graph** for chart controls and exports, **Heat aggregates** for heat-level trends, **Analysis** for statistics and other analysis tools, and **Reports** for summary and historical PDFs. Your loaded recordings, signal choices and saved views stay available when you switch tabs.

With focus on the tab strip, use Left and Right to switch workspaces, and Home or End to move to the first or last. Press Tab to move into the active workspace. On narrow windows the recording and signal controls scroll above the workspace.

## Plot heat aggregates

Choose the **Heat aggregates** tab, then pick a recorded variable and select **Add variable**. Each variable starts with **Average**. Use its dropdown to choose **Min**, **Max**, or **Final**. The X axis shows heat numbers in order. Hover over a point to see its value and the number of finite samples for that variable and heat.

The tab uses all finite samples from checked recordings. It groups rows by `HeatNo` and uses a valid `HeatNumber0LSW` when a row lacks a valid primary value. For files without either tag, it uses trailing filename digits. Repeated heat numbers form one group. Average weights each finite sample equally. Final uses the latest finite sample by recorded time. If checked recordings disagree at that exact time, the chart leaves that value blank and names the conflict. If a tag or valid heat number is missing, the chart reports which recording or rows were affected.

Choose **Graph** to switch back to sample-level plotting. The aggregate variable choices and methods stay available during the current session. Resizing the window fits the aggregate chart to the available space and keeps its current zoom. Selecting the tab that is already active also keeps the current chart and zoom.

## Compare daily or monthly history

Load the recordings you want to compare, check their inclusion boxes, and add a Y signal. In **Reports**, open **Historical trend report**. Choose a recorded or calculated Y signal and group the report by **Day** or **Month**. The report uses the checked recordings even while the main chart is set to **One file at a time**.

Optional **From UTC** and **Through UTC** dates include both boundary days. Each whole recording belongs to the day or month of its first UTC sample, including when the recording ends on a later day. The report shows how many recordings started in each period, how many contributed eligible samples, and the total number of those samples. The minimum, mean and maximum use finite values after the active sample filter and chart X eligibility, before zoom. The mean weights each eligible sample equally. A period with included recordings and no eligible samples shows zero samples and a dash for each statistic. Dates without included recordings have no row.

## Review a heat summary

When filenames repeat, the heat summary uses the same recording labels as the main picker. The PDF includes the selected label.

In **Reports**, open **Heat summary**. In **Overlay files** mode, select the recording you want to report on. Changing this selector leaves the main comparison as it was. In **One file at a time** mode, the summary follows the active recording.

The first and last UTC sample times, duration, original sample count and recording gaps describe the whole file. The scope underneath shows the current sample filter and the number of eligible rows before checking each Y signal. Each selected recorded or calculated Y signal has a count, minimum, maximum, mean, population standard deviation and final valid value. The statistics follow the chart's filter, X eligibility and event alignment before zoom. The file overview stays visible when no samples match or no Y signals are selected.

## Save a report as PDF

In **Reports**, open **Heat summary** or **Historical trend report** and wait for the report to finish updating. Click **Save as PDF**, then choose **Save as PDF** as the browser's print destination and save the file. If the browser blocks the report tab, allow pop-ups for the local viewer and try again.

The heat summary PDF includes the recording's original metadata, the sample selection, and the available signal statistics. The historical PDF includes the selected signal, UTC date bounds, report scope, and the period table. Both include any report warnings. Use the chart's image export controls when you need an image of the main plot.

## View signal statistics

In **Analysis**, open **Signal statistics**. The table shows one row per plotted signal and recording, including calculated signals. **Samples** counts finite plotted X/Y pairs after the sample filter. **Std dev** is population standard deviation. **Final valid** is the last included value in recording order, including for X–Y charts.

The table summarizes the current chart selection before zoom. Change the selected files, signals or sample filter to update the summary. A trace with no valid sample shows a count of zero and dashes for the other statistics.

## Review heat recording checks

In **Analysis**, expand **Heat recording checks** to see the current recording’s first-charge MWh, PX3 kWh/ton, and single-phase intervals. The checks use the original recording samples. First-charge MWh is the maximum finite `ChrgMWH` recorded in charge 1, and PX3 kWh/ton is the maximum finite `OperKwhPerTon`. Missing source tags are reported as unavailable.

An interval begins where at least one phase is below the low threshold and at least one phase reaches the high threshold. The defaults are 3 and 20 in recorded current units. Adjacent matches are grouped across gaps of up to five seconds. Select an interval to zoom the current recording’s chart to that UTC window. The viewer pauses any active sample filters so the event samples can appear. Recheck the conditions in **Sample filters** to resume filtering. If no Y signals are selected, the chart plots `Current1`, `Current2`, and `Current3`.

## Compare three recorded signals

In **Analysis**, open **Three-signal scatter** and choose a different recorded signal for each of **X signal**, **Y signal**, and **Third signal**. **Color-coded X–Y** uses a shared color scale for the third signal across all included recordings. **3D scatter** uses it on Z. Drag to rotate the 3D chart. The legend identifies the recording, and hovering over a dot shows its values, original sample number, and UTC timestamp.

Each dot uses three finite readings from the same sample. The panel follows the current recording selection and sample filter. If more than 25,000 points qualify, refine the filter or select fewer recordings to plot the complete result. The choices last for the session. The main graph keeps its own axes, pins, saved views, and exports.

## View a signal histogram

In **Analysis**, open **Histogram**. Choose one of the selected Y signals and a number of **Bins**. The viewer groups eligible samples into value ranges and draws a bar for each recording in the current comparison. All recordings use the same bin boundaries. The legend shows the total eligible count for each recording, and hovering over a bar shows its exact range and count.

The histogram follows the sample filter and uses finite X/Y pairs in X–Y mode, calculated signals included. It covers the complete selection before chart zoom. Each bin includes its lower boundary and excludes its upper boundary, except the last bin, which includes both. A signal with only one value uses a single bin. The histogram controls are session-only.

## Compare signals in the correlation matrix

Select 2 to 12 Y signals and open **Correlation matrix** in **Analysis**. In overlay mode, use **Recording** in the matrix panel to compare eligible recordings one at a time. The selector uses the main picker’s labels for recordings with matching filenames. Changing that selector leaves the main chart as it was.

Each cell shows Pearson's linear correlation from −1 to +1 and the number of sample pairs (**n**). The viewer uses finite values from the same sample and recording. The current sample filter and X eligibility apply, including finite X in X–Y mode. Different signal pairs can have different counts. A dash indicates a constant signal, a missing signal, or fewer than three pairs. Zoom and manual axis bounds leave the population unchanged.

## Read and pin coordinates

Move the mouse inside the plotting area for a vertical X line and a horizontal coordinate line. Labels show time or the chosen X signal value along the bottom and the inner axis coordinates. The readout and pin list include coordinates for any visible outer scales. Signal tooltips separately show actual recorded samples.

Click once to keep that crosshair in place. Each click adds a numbered pin, up to ten. The sidebar lists its original X value and Y coordinates, so the readings remain available even if zoom moves the point off-screen.

- Click a pin's row to select its crosshair.
- Click its X to remove that point and free a slot.
- **Live cursor** resumes mouse tracking while retaining the pin list.
- **Clear pins** removes all points.

Pins keep their numeric coordinates while zooming or changing line thickness, color, or plot style. Changing recordings, selected signals, Y-axis assignments, or the X axis clears the pins to avoid applying old coordinates to a different chart. Each pin is temporary unless you save it as an annotation.

The cursor, pins and saved measurements use scientific notation for very small nonzero values. On UTC charts, pin positions and measurement differences also work when you zoom in to less than one millisecond.

After a single click, the pin appears when the half-second double-click window closes. A drag selects a zoom region rather than adding a pin.

## Save annotations and measurements

Pin a chart coordinate and open **Annotations and measurements** in the sidebar. Enter a name and select a **Start pin**. Leave **End pin** blank to save a single point, or select another pin to measure the difference from start to end. Choose **Save item**.

The measurement shows elapsed or aligned time in minutes, UTC differences in seconds, or the selected X signal difference. Y differences are shown for scales present on both pins. These are differences between cursor coordinates. Hover over the plotted trace when you need actual recorded samples.

To find the item again, reopen the same recordings and return to the same signal selections, axes, X mode, layout and filter. Use **Show** to restore its coordinates as temporary pins or **Remove** to delete the saved item. The app stores these items on this computer separately from named views. **Show** reuses matching pins. An item with two identical coordinates needs only one free slot unless that point is already pinned.

## Chart controls

Use the mouse wheel over the chart to zoom, drag a region to zoom into it, and double-click to reset. Two quick clicks at separate plot locations add separate pins and keep the current zoom. The toolbar also offers pan, zoom, reset, and PNG export. These controls leave the pin list as it was. Click variable names in the legend to hide or show individual traces. The legend sits to the right when there is room and moves below the chart in narrower layouts or when labels need more width.

**Scatter** shows sample points. **Lines + points** shows both. Thickness and line-shape controls are inactive for scatter-only plots. All recording lines are solid. Marker shapes distinguish files when points are shown and repeat after six files.

Open **Style and image export** to toggle grid lines and set the legend to **Automatic**, **Show** or **Hide**. Save the view to keep both preferences. Changing these settings keeps the current zoom and pins. A single chart draws horizontal grid lines on its first plotted Y scale. In a stacked chart, each panel has its own Y grid.

Choose **PNG** or **JPEG**, set the resolution multiplier, and choose **Download chart**. The image uses the current chart viewport and includes all stacked panels, with pixel dimensions scaled by the selected multiplier. The toolbar PNG shortcut still downloads at 2×. Both image downloads contain the chart without pins, the live crosshair or saved annotations.

The main page fits the browser window. Scroll inside the sidebar or pin list to reach longer content. Very small windows can reduce chart space; maximize the browser for detailed comparisons.

## Walkthrough: Sergio's first comparison

### 1. Get a single heat on screen

Open the extracted Windows launcher. Click **Add RPH files**, select a supported recording and wait for it to finish loading. In the browser choose **One file at a time** and **1 · Power & heat progress**. Confirm the filename and sample/duration caption above the chart match the recording you intended to open.

The left axis is MWTot; the right is MWH_PX3. Move the pointer over a plotted trace to see a recorded sample tooltip. Move elsewhere inside the chart to read the crosshair coordinates. These are different readings: the crosshair can sit between samples or above/below a trace.

### 2. Examine a smaller interval

Place the pointer over the time interval of interest and turn the mouse wheel to zoom. For a specific rectangle, press and drag across that region. Double-click the plot to reset if you lose your place. The toolbar's pan option lets you move a zoomed view without creating another zoom rectangle.

### 3. Keep readings visible

Click at one position of interest. After the short click delay, P1 appears and its row shows time, left and right coordinates. Move the pointer into the sidebar: the selected crosshair and values stay visible.

Click a second position for P2. Select the P1 row to inspect it again. Add more points as needed, up to ten; remove one with its X before adding an eleventh. Use **Live cursor** to track the mouse while retaining existing pins. Use **Clear pins** when finished with those points.

If zoom hides a pinned point, its table readings remain unchanged and the readout identifies it as outside the current zoom. Reset zoom to see it again. Write down or screenshot important pin readings before changing the recording or signal axes.

### 4. Compare another heat

Add a second recording, then choose **Overlay files**. Both checked files share the plot. With **Minutes from file start**, zero means each file's first recorded sample; it does not guarantee that process stages line up. Hover over a trace to identify its recording. Uncheck a file to temporarily exclude it from the overlay.

Switch back to **One file at a time** and use **Next**/**Previous** to inspect the same selected signals on each heat. Pins clear when the plotted recording set changes. If actual clock timing matters, choose **Recorded time (UTC)** instead of elapsed minutes.

### 5. Make a view he can reuse

Start from **2 · Phase current balance**. Search for a tag using the signal search field and check it to add it. Under **Selected Y signals**, choose a Y scale and a color for each tag. Remove unwanted tags with their X. Choose the desired plot style and thickness.

Enter a descriptive name such as `Sergio - phase current review` and click **Save**. Select another standard view, then choose the saved name under **My saved views** to restore that setup. If you reuse an existing name, confirm replacement only when you mean to update that view.

Use **Export view** to save the configuration JSON. On another PC, open the viewer, load appropriate recordings, click **Import view**, and select that JSON. The imported view is saved locally. Missing tags are reported rather than substituted.

### 6. Finish and reopen later

Use the chart camera button for a PNG of the plotted data. It does not include the pin overlay or pin table. Keep a screenshot separately if the temporary readings must be retained.

Close the launcher when finished. Next time, reopen the app, add the recordings, and select the saved view. Signal/display settings return; the previous recordings, zoom range and pins do not.

## Update the Windows app

In a versioned Windows release, click **Check for updates** in the launcher. Choose **OK** to install a newer compatible GitHub release and restart. Reopen your RPH files after restarting. Saved views remain in your Windows profile. The updater retains the previous app folder next to the installation, including any files you kept there. The installation folder and its parent must be writable.

For a private release, **Check for updates** opens GitHub Releases in your browser. Sign in with an account that has repository access, then download and extract the Windows ZIP to a new folder. Open the new launcher and reopen your recordings. Saved views remain in your Windows profile.

## Dauch theme and chart readability

The Windows launcher and viewer use red for primary actions and charcoal for the header. The charts keep a light plotting surface and preserve your saved trace colors. Downloaded chart images use the same palette. Use Tab to move between controls. The active control has a visible keyboard focus outline.
