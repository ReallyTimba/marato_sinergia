# `app.charts` · Reusable charts for Flet

A generic library: it knows nothing about patients, weather or costs. Each function takes **data + options** and returns a Flet control that can be added to any page.

```
pip install flet==1.1.4 flet-charts==1.1.4
python -m app.charts.demo            # all the charts, with a style selector (add --web for the browser)
```

## Quick start

```python
from app.charts import bar_chart, Series, formatters as fmt

page.add(bar_chart(["Jan", "Feb", "Mar"], [Series("Cost", [120, 80, 150])],
                   title="Monthly cost", value_format=fmt.currency("€"), card=True))
```

## Available charts

| Function | What it's for | Main input |
|---|---|---|
| `bar_chart(categories, series)` | Comparing values; `stacked=True` to stack | categories + series |
| `line_chart(series)` | Change over time; X axis of dates, text or numbers | `Series` (with optional `x`) |
| `area_chart(series)` | Like the line chart, filling the area | same as `line_chart` |
| `pie_chart(data)` | Proportions; `donut=True` + `center="text"` | `{"label": value}` |
| `scatter_chart(series)` | Relationship between two variables | `Series(name, values=y, x=x)` |
| `calendar_heatmap(data)` | One color per day, by weeks | `{date: value}` |
| `event_timeline(events)` | One-off events or events with a duration | list of `Event` |

## How data goes in

| Type | Example |
|---|---|
| `Series(name, values, x=None, color=None)` | `Series("Temp", [20, 22, None, 25], x=[d1, d2, d3, d4])` |
| Dictionary (one series per key) | `{"2025": [3, 5, 4], "2026": [4, 6, 7]}` |
| List of numbers | `[3, 5, 4]` |
| `Slice(label, value, color)` or tuples | `[("Done", 18), ("Pending", 12)]` |
| `Threshold(value, label, color)` | reference line: `thresholds=[Threshold(28, "Hot")]` |
| `Event(label, start, end=None, color=None)` | without `end` = one-off |
| pandas DataFrame (optional) | `series_from_dataframe(df, x="date", columns=["a", "b"])` |

A `None` value leaves a gap in the line or an empty bar. `x` can be numbers, `date`/`datetime` or text.

## Common options

All functions accept (where it makes sense): `title`, `subtitle`, `card`, `height`, `width` (fills the full width by default), `value_format`, `theme`, `style`, `customize`, `empty_text`, `show_legend`, `toggle_legend`. Bar and line charts also accept: `x_title`, `y_title`, `y_min`, `y_max`.

- **Interactive legend:** tapping an item hides/shows that series (one always stays visible).
- **Interaction:** `on_select` on bar, pie, calendar and timeline charts (`on_select(...)` receives the tapped element).
- **No data:** if there is no data, a text is shown instead of the chart.

## Formats

```python
from app.charts import formatters as fmt
fmt.set_locale("en")     # global language ('ca', 'es', 'en')
fmt.number(1, " °C")     # 21.5 °C          fmt.currency("€")   # €1,250
fmt.percent()            # 45%              fmt.date_label("%m/%d")   # for date axes
```
Any `value -> text` function also works as a `value_format`.

## Customization in 3 layers

Each layer overrides the previous one. By default, charts are **transparent** and use Flet's semantic colors, so they inherit the app's background and work in light and dark mode.

```python
from app.charts import ChartTheme, Style, set_default_theme

# 1. Global: all charts (done only once, e.g. in main.py)
set_default_theme(ChartTheme.soft())

# 2. Per chart: a whole theme or just a few changes
bar_chart(..., theme=ChartTheme.glass())
line_chart(..., style=Style(line_width=5, legend_position="top", show_grid=False))

# 3. Direct access to the Flet control (for anything not exposed)
bar_chart(..., customize=lambda chart: setattr(chart, "opacity", 0.9))
```

`Style(...)` warns you if you get a name wrong. `theme.copy(height=300)` makes a modified copy. Line series also have their own options: `Series(..., line_width=5, dash=True, curved=True, fill=True, show_points=False)`.

### Presets (`ChartTheme.xxx(**changes)`)

| Preset | What it's for |
|---|---|
| `default()` | transparent, inherits the Flet theme |
| `minimal()` | no axis lines, soft dashed gridlines |
| `compact()` | small spaces: reduced typography and heights |
| `high_contrast()` | large text, thick lines, strong gridlines |
| `soft()` | very rounded card with shadow, pill-shaped bars with a "track" |
| `glass()` | translucent card with blur, to sit on top of gradients or images |
| `on_dark()` / `on_light()` | fixed light/dark text for custom backgrounds that don't follow the Flet theme |
| `from_color("#6C4AB6")` | monochrome palette derived from the brand color |

They can be combined: `ChartTheme.on_dark(card=True, card_bgcolor="#1E1E2E", card_radius=20)`.

### What can be changed (`ChartTheme` / `Style` fields)

| Area | Fields |
|---|---|
| Colors | `palette`, `text_color`, `muted_color`, `grid_color`, `axis_color`, `plot_bgcolor` |
| Typography | `font_family`, `title_size`, `title_weight`, `title_align`, `subtitle_size`, `label_size`, `legend_size` |
| Card | `card`, `card_bgcolor`, `card_gradient`, `card_border_color`, `card_border_width`, `card_radius`, `card_padding`, `card_shadow`, `card_blur` |
| Legend | `legend_position` (bottom/top/left/right/none), `legend_align`, `legend_marker` (circle/square/line), `legend_marker_size` |
| Gridlines and axes | `show_grid`, `grid_dash`, `grid_width`, `show_axis_line`, `show_x_labels`, `show_y_labels` |
| Tooltips | `tooltip_bgcolor`, `tooltip_text_color`, `tooltip_radius`, `tooltip_padding` |
| General sizes | `height`, `plot_padding`, `animation` |
| Bars | `bar_radius`, `bar_round_bottom`, `bar_width`, `bar_track_color` |
| Lines and points | `line_width`, `point_radius`, `area_opacity`, `scatter_radius` |
| Pie | `pie_size`, `donut_ratio`, `pie_gap`, `pie_start_angle`, `pie_label_size`, `pie_center_size`, `pie_border_width`, `pie_border_color` |
| Calendar | `cell_size`, `cell_radius`, `cell_gap`, `empty_cell_color`, `heat_min_opacity` |
| Timeline | `row_height`, `show_row_dividers` |
| Texts | `empty_text` |

`card=True/False` on a chart takes priority over `theme.card`.

### Tips for "difficult" backgrounds

- **Gradients or images:** `ChartTheme.glass()` (or `on_dark()` + `card=True`) keeps the text readable and separates the chart from the background.
- **Rounded corners:** `card_radius` applies to the card; `bar_radius`, `cell_radius` and `legend_marker` adjust the rest so that it all matches.
- **App with brand colors:** `ChartTheme.from_color(...)` or your own `palette`.

## Adding a new chart

1. Create `app/charts/name.py` with a function `name_chart(data, *, title=None, ..., theme=None)`.
2. Inside it, define `render(hidden)`, which returns the Flet control, and return `framed(render, items=..., has_data=..., theme=theme, ...)` (in `_common.py`): it already adds the title, legend, empty state and `card`.
3. Export it in `__init__.py` and add an example to `demo.py`.

## Known limitations

Vertical bars only · dates by day (not by hour) · area charts don't support stacking · scatter charts don't draw a trend line · `on_select` isn't available yet on line or scatter charts.
