# Saved view reference

This describes the current source contract for `validate_view` in `graph_viewer.py`. Prefer Export/Import view for routine transfer. Before manual recovery, close viewer sessions and preserve the original file as described in [operations](OPERATIONS.md#back-up-and-recover-saved-views).

The on-disk `views.json` root is a JSON list of view objects. Each object has the following fields. This is the current accepted contract, not a promised future-version migration format.

| Field | Accepted value | Default if omitted |
|---|---|---|
| name | Nonblank string, at most 100 characters before trimming | Required |
| group | Optional single-line text up to 60 characters. Empty groups are shown under Ungrouped. | Empty string |
| signals | List of at most 4096 signal objects; names unique within the view | Required |
| width | Number: 0.5, 0.75, 1, 1.5, 2 or 3; booleans rejected | 1 |
| chart | lines, scatter or both | lines |
| chart_layout | single or stacked. Stacked shows one synchronized panel per occupied Y axis. | single |
| fit_degree | Integer 0 (off), 1 (linear), 2 (quadratic), or 3 (cubic). Applies to X–Y plots. | 0 |
| show_grid | Boolean for chart grid lines | true |
| legend | auto (Plotly default), show or hide | auto |
| mode | individual or overlay | individual |
| x | elapsed, clock or signal | elapsed |
| x_signal | Recorded tag string, 1–255 characters and not blank, required when x is signal | Empty string for time modes |
| lines | linear or hv (step) | linear |
| alignment | null or an object with a recorded `signal`, `direction` of rising or falling, and finite `threshold`. Applies to elapsed-time plots. | null |
| axes | Object keyed by x, left, right, left2 or right2 with optional bounds and tick spacing | Empty object |
| sample_filter | `null` or an object with a `conditions` array of up to 32 rules. Each rule has `enabled`, a recorded `signal` or `source: "elapsed"`, an `operator`, and a finite `threshold`. `between` adds inclusive `upper`. Legacy single rules and their optional `and` condition still load. | null |
| calculated_signals | Up to 32 objects with unique names, a formula, axis and color | Empty list |

An axis object accepts a `min` and `max` pair with a finite increasing span, and an optional positive `tick`. For UTC X, bounds are Unix milliseconds and spacing is in seconds. Older versions ignore the axis settings and may drop them when saving to the same settings file.

Calculated signal names are trimmed and can be up to 100 characters. Formulas can be up to 256 characters. The default axis and color match recorded signals. Older builds ignore this field and may strip formulas when saving to the shared settings file. Use a separate settings folder for rollback testing.

v1.1.0 ignores sample filters and plots all samples. Saving any view in v1.1.0 can remove filter rules from the shared settings file. Back up the settings first and use a separate settings folder when testing rollback.

The trimmed view name is unique across groups. The viewer asks before Save or Import replaces an existing name, including a view saved in another window. Confirming a save with the same name and a different group moves that view. Older builds may drop the group when saving.

If two entries in a restored or merged settings file have the same trimmed name, the viewer preserves the original file and blocks changes to saved views. Back up the file and give the entries distinct names in the repaired copy.

Standard views have their own buttons. A custom view can share a standard view’s name and remains selectable under **My saved views**.

Each signal object requires a string `name` of 1–255 characters. Optional `axis` is `left`, `right`, `left2` or `right2` (default left). Older builds reject views using an outer scale. Back up the settings before rolling back. Optional `color` is a seven-character hexadecimal color such as `#c8102e` (that value is the default). Unknown fields are not retained by validation.

The layout controls presentation. It uses the same recorded and calculated signal values, sample filter and axis settings as the one-chart view. Older builds can ignore and drop `chart_layout` when saving.

Recorded and calculated signal objects accept optional `label` and `unit` strings. Use single-line text up to 100 and 40 characters respectively, before trimming. Blank strings are omitted. Without a label the display uses the original name, and without a unit it leaves off the unit text. Both fields are presentation settings. The `name` remains the recorded tag or calculation name. Older builds may drop display fields when saving to the same settings file.

v1.1.0 reads older time-based views. v1.0.x rejects views with `x: "signal"`; preserve a pre-upgrade backup for rollback. Missing X tags remain selected and are reported per recording, never substituted.

A minimal on-disk example with no selected signals:

```json
[
  {
    "name": "Empty review view",
    "signals": [],
    "width": 1,
    "chart": "lines",
    "mode": "individual",
    "x": "elapsed",
    "lines": "linear"
  }
]
```

This intentionally empty view is a format example, not a useful plotted preset. Add actual available tags through the UI. A missing tag is not replaced with another signal. Settings contain neither recordings nor temporary pins or zoom ranges.

After restoring a known-good settings copy, reopen the viewer, confirm the saved name and settings, load a supported recording and verify the intended axes/signals. Stop if warnings persist; preserve the failing file for the implementation owner. A successful JSON parse alone does not prove a recovered workflow.
