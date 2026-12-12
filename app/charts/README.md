# `app.charts` · Gràfics reutilitzables per a Flet

Llibreria genèrica: no coneix pacients, meteo ni costos. Cada funció rep **dades + opcions** i retorna un control de Flet que es pot afegir a qualsevol pàgina.

```
pip install flet==1.1.4 flet-charts==1.1.4
python -m app.charts.demo            # tots els gràfics, amb un selector d'estils (afegeix --web per al navegador)
```

## Ús ràpid

```python
from app.charts import bar_chart, Series, formatters as fmt

page.add(bar_chart(["Gen", "Feb", "Mar"], [Series("Cost", [120, 80, 150])],
                   title="Cost mensual", value_format=fmt.currency("€"), card=True))
```

## Gràfics disponibles

| Funció | Per a què | Entrada principal |
|---|---|---|
| `bar_chart(categories, series)` | Comparar valors; `stacked=True` per apilar | categories + sèries |
| `line_chart(series)` | Evolució; eix X de dates, text o números | `Series` (amb `x` opcional) |
| `area_chart(series)` | Com la línia, omplint l'àrea | igual que `line_chart` |
| `pie_chart(data)` | Proporcions; `donut=True` + `center="text"` | `{"etiqueta": valor}` |
| `scatter_chart(series)` | Relació entre dues variables | `Series(nom, values=y, x=x)` |
| `calendar_heatmap(data)` | Un color per dia, per setmanes | `{date: valor}` |
| `event_timeline(events)` | Esdeveniments puntuals o amb durada | llista d'`Event` |

## Com entren les dades

| Tipus | Exemple |
|---|---|
| `Series(nom, values, x=None, color=None)` | `Series("Temp", [20, 22, None, 25], x=[d1, d2, d3, d4])` |
| Diccionari (una sèrie per clau) | `{"2025": [3, 5, 4], "2026": [4, 6, 7]}` |
| Llista de números | `[3, 5, 4]` |
| `Slice(label, value, color)` o tuples | `[("Fet", 18), ("Pendent", 12)]` |
| `Threshold(value, label, color)` | línia de referència: `thresholds=[Threshold(28, "Calor")]` |
| `Event(label, start, end=None, color=None)` | sense `end` = puntual |
| DataFrame de pandas (opcional) | `series_from_dataframe(df, x="data", columns=["a", "b"])` |

Un valor `None` deixa un forat a la línia o una barra buida. `x` pot ser números, `date`/`datetime` o text.

## Opcions comunes

Totes les funcions accepten (quan té sentit): `title`, `subtitle`, `card`, `height`, `width` (per defecte ocupa tot l'ample), `value_format`, `theme`, `style`, `customize`, `empty_text`, `show_legend`, `toggle_legend`. A barres i línies també: `x_title`, `y_title`, `y_min`, `y_max`.

- **Llegenda interactiva:** tocar un element amaga/mostra aquella sèrie (sempre en queda una de visible).
- **Interacció:** `on_select` a barres, circular, calendari i línia de temps (`on_select(...)` rep l'element tocat).
- **Sense dades:** si no hi ha dades es mostra un text en lloc del gràfic.

## Formats

```python
from app.charts import formatters as fmt
fmt.number(1, " °C")     # 21,5 °C          fmt.currency("€")   # 1.250 €
fmt.percent()            # 45 %             fmt.date_label("%d/%m")   # per a eixos de dates
fmt.set_locale("es")     # idioma global ('ca', 'es', 'en')
```
Qualsevol funció `valor -> text` també serveix com a `value_format`.

## Personalització en 3 capes

Cada capa sobreescriu l'anterior. Per defecte els gràfics són **transparents** i usen colors semàntics de Flet, així que hereten el fons de l'app i funcionen en mode clar i fosc.

```python
from app.charts import ChartTheme, Style, set_default_theme

# 1. Global: tots els gràfics (es fa una sola vegada, p. ex. a main.py)
set_default_theme(ChartTheme.soft())

# 2. Per gràfic: un tema sencer o només uns quants canvis
bar_chart(..., theme=ChartTheme.glass())
line_chart(..., style=Style(line_width=5, legend_position="top", show_grid=False))

# 3. Accés directe al control de Flet (per a qualsevol cosa no exposada)
bar_chart(..., customize=lambda chart: setattr(chart, "opacity", 0.9))
```

`Style(...)` avisa si t'equivoques en un nom. `theme.copy(height=300)` fa una còpia modificada. Les sèries de línies també tenen opcions pròpies: `Series(..., line_width=5, dash=True, curved=True, fill=True, show_points=False)`.

### Presets (`ChartTheme.xxx(**canvis)`)

| Preset | Per a què |
|---|---|
| `default()` | transparent, hereta el tema de Flet |
| `minimal()` | sense línia d'eixos, graelles suaus discontínues |
| `compact()` | espais petits: tipografia i alçades reduïdes |
| `high_contrast()` | text gran, línies gruixudes, graelles marcades |
| `soft()` | targeta molt rodona amb ombra, barres en pastilla amb "carril" |
| `glass()` | targeta translúcida amb desenfocament, per sobre de degradats o imatges |
| `on_dark()` / `on_light()` | text fix clar/fosc per a fons propis que no segueixen el tema de Flet |
| `from_color("#6C4AB6")` | paleta monocroma derivada del color de marca |

Combinables: `ChartTheme.on_dark(card=True, card_bgcolor="#1E1E2E", card_radius=20)`.

### Què es pot canviar (camps de `ChartTheme` / `Style`)

| Àrea | Camps |
|---|---|
| Colors | `palette`, `text_color`, `muted_color`, `grid_color`, `axis_color`, `plot_bgcolor` |
| Tipografia | `font_family`, `title_size`, `title_weight`, `title_align`, `subtitle_size`, `label_size`, `legend_size` |
| Targeta | `card`, `card_bgcolor`, `card_gradient`, `card_border_color`, `card_border_width`, `card_radius`, `card_padding`, `card_shadow`, `card_blur` |
| Llegenda | `legend_position` (bottom/top/left/right/none), `legend_align`, `legend_marker` (circle/square/line), `legend_marker_size` |
| Graelles i eixos | `show_grid`, `grid_dash`, `grid_width`, `show_axis_line`, `show_x_labels`, `show_y_labels` |
| Tooltips | `tooltip_bgcolor`, `tooltip_text_color`, `tooltip_radius`, `tooltip_padding` |
| Mides generals | `height`, `plot_padding`, `animation` |
| Barres | `bar_radius`, `bar_round_bottom`, `bar_width`, `bar_track_color` |
| Línies i punts | `line_width`, `point_radius`, `area_opacity`, `scatter_radius` |
| Circular | `pie_size`, `donut_ratio`, `pie_gap`, `pie_start_angle`, `pie_label_size`, `pie_center_size`, `pie_border_width`, `pie_border_color` |
| Calendari | `cell_size`, `cell_radius`, `cell_gap`, `empty_cell_color`, `heat_min_opacity` |
| Línia de temps | `row_height`, `show_row_dividers` |
| Textos | `empty_text` |

`card=True/False` en un gràfic té prioritat sobre `theme.card`.

### Consells per a fons "difícils"

- **Degradats o imatges:** `ChartTheme.glass()` (o `on_dark()` + `card=True`) manté el text llegible i separa el gràfic del fons.
- **Vores rodones:** `card_radius` s'aplica a la targeta; `bar_radius`, `cell_radius` i `legend_marker` ajusten la resta perquè quadri.
- **App amb colors de marca:** `ChartTheme.from_color(...)` o la teva `palette`.

## Afegir un gràfic nou

1. Crea `app/charts/nom.py` amb una funció `nom_chart(dades, *, title=None, ..., theme=None)`.
2. Dins, defineix `render(hidden)` que retorna el control de Flet, i retorna `framed(render, items=..., has_data=..., theme=theme, ...)` (a `_common.py`): ja posa títol, llegenda, estat buit i `card`.
3. Exporta-la a `__init__.py` i afegeix un exemple a `demo.py`.

## Limitacions conegudes

Barres només verticals · dates per dia (no per hora) · l'àrea no admet apilat · la dispersió no dibuixa línia de tendència · `on_select` encara no hi és a línies ni dispersió.
