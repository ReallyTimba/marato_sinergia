# Demà, millor — hackathon base

Base app for **bitsxLaMarató — "Demà, millor"**, built from [UVify](https://github.com/ReallyTimba/uvify)
(same Flet stack, same look, same code structure). Tabs: **Home** (how the patient will probably feel
tomorrow, with its reasons), **Log** (daily log, under 30 s), **Progress** (fatigue history next to what the
home screen predicted, sleep) and **Settings**. The weather of the patient's
city is downloaded in the background as an input of the model; it is never shown as such (CLAUDE.md:
internal mechanic, no screen of its own).

## Run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py                     # desktop window
flet run --android                 # on your phone (Flet app, same Wi-Fi)
```

Everyone should use the same Flet version (`flet==1.1.4`, pinned) — Flet's API changes a lot between versions.

## Structure

```
main.py                 App class: screens flow, navigation, background weather, prediction refresh
app/
  config.py             app name, version, colours, DB path, consent purposes
  db_manager.py         Database (SQLite): settings row + data tables (log, weather, expenses, aids, consents)
  weather.py            Open-Meteo, no API key: search_city() and the daily weather for the model (get_daily_weather(), get_daily_history())
  translations.py       t('key', lang) — en / es / ca
  evolution.py          data of the Progress tab: history, forecasts shown (predictions table), summary
  demo/demo_patient.json  fictitious patient shown on Progress until the user has logged a fatigue value
  charts/               reusable Flet charts (line, bar, area, pie, scatter, calendar, timeline)
  data_input/           reusable input components (sliders, choices, toggles, forms)
  prediction/
    runtime.py          next-day fatigue model, pure Python (trained in ml/daily/)
    service.py          refresh(): local DB -> prediction for the home card; stores it in `predictions`
    daily_model.json    the trained model (exported by ml.daily.train)
  ui/
    ui_builder.py       UIBuilder: all widgets and pages + navigation bar
    prediction_card.py  PredictionCard: fatigue prediction, reasons and alerts (top of the home tab)
    ui_dailylogger.py   DailyLogger: daily log tab (every answer saved at once)
    ui_evolution.py     EvolutionPage: Progress tab (charts and summary tiles)
    city_search.py      search field + list of results
    ui_dropdowns.py     LanguageSelector
    ui_screens.py       ConsentScreen, LanguageScreen (first launch)
    ui_banners.py       ErrorBanner (banner.show('text'))
assets/                 icon, wallpaper
ml/                     training of the fatigue models (see ml/README.md); not needed to run the app
```

## How to…

**Add a tab.** Build the page in `UIBuilder._build_pages()` (e.g. `self.diary_page = ft.Container(...)`),
then add one line to `self.nav_pages` in `UIBuilder._setup_navigation()`:
```python
('diary_nav', ft.Icons.EDIT_NOTE_OUTLINED, ft.Icons.EDIT_NOTE, self.diary_page),
```
and the `diary_nav` text in `translations.py`. `App.navigate()` picks it up by itself.

**Make a widget in the same style.** `self.widget(content, height=...)` gives the gradient card;
`self.small_widget(icon, title, value)` gives a tile with icon, title and value centred under each other
(like Humidity) — `value` can be a `ft.Text` or any control. Put two tiles in
`ft.Row([...], spacing=GAP)`. Sizes shared by all screens are at the top of `ui_builder.py`:
`TILE_HEIGHT`, `CONTROL_WIDTH` (inputs in Settings), `GAP` (space between tiles) — change them there,
not in each widget, so everything stays aligned.

**Save a new setting.** Add a column to `Database.COLUMNS` (e.g. `'notifications': 'INTEGER DEFAULT 1'`),
then `Database.set(notifications=0)` / `Database.get('notifications')`.
Existing databases get the new column automatically on start — no need to delete `data.db1`.
For data with many rows use the data tables below.

**Store patient data.** The tables are described in `Database.TABLES` (`db_manager.py`). To add a field,
add it there — existing databases get it on the next start, as with settings. A typo in a table or
column name raises a clear `KeyError`.
```python
Database.save_day('daily_log', '2026-12-12', fatigue=6, sleep_hours=5.5)   # one row per day (create or update)
Database.save_days('daily_weather', rows, lat=41.4, lon=2.2)                 # many days in ONE transaction (much faster on phones)
Database.get_day('daily_log', '2026-12-12')                                # dict or None
Database.add('expenses', date='2026-12-12', category='therapy', amount=45)  # returns the new id
Database.add('aids', type='dependency', applied_on='2026-03-25')
Database.update('aids', aid_id, resolved_on='2026-12-11', status='granted')
Database.get_rows('daily_log', start='2026-11-01')                         # list of dicts, oldest first
Database.get_rows('aids', date_column='applied_on')
```
Dates are `'YYYY-MM-DD'` strings. `daily_weather` is always metric (°C, hPa), whatever units the UI shows.

**Update the fatigue prediction.** `self.app.refresh_prediction()` recomputes the home card from the local
data in a few milliseconds, off the UI thread. It runs on start, after the weather download, when coming
back to the home tab and, debounced (`delay=1.0`), after every answer of the daily log screen. The card
shows tomorrow's prediction, or today's (made yesterday evening) with a "Log today" button while today has
no fatigue value yet. A `symptoms_over_24h=1` in today's log shows the "contact your clinical team" alert
at once. The patient's day starts at `DAY_START_HOUR` (4 a.m., `config.py`) for both the log and the
prediction. The model reads `date`, `fatigue` (1-10), `sleep_hours` and, if added, `steps` from `daily_log`.
For a demo: `ml/.venv/bin/python -m ml.daily.seed_app` writes 14 real days of a study patient into the
local database.

**Consents.** Purposes are in `CONSENT_PURPOSES` (`config.py`): `health_data` is required; `weather_location`,
`share_professional` and `research` are optional. Every answer is stored as a new row (history).
```python
Database.consent_needed()                 # True -> show the consent screen
Database.set_consent('research', False)   # from the consent screen or Settings
Database.get_consent('weather_location')  # True/False
Database.get_consents()                   # {purpose: True/False}
Database.delete_personal_data()           # right to erasure (keeps settings and consent history)
```
Bump `CONSENT_VERSION` when the consent texts change: `consent_needed()` becomes True again for everybody.
Daily weather is saved only with the `weather_location` consent (`App._save_daily_weather()` in `main.py`).
**Not done yet:** the data is not encrypted (SQLite is plain text) — see CLAUDE.md, section 8.7.

**Use more weather data.** The app only stores daily weather for the model (nothing is displayed).
Use `get_daily_weather(lat, lon)` (last days + tomorrow's forecast) and
`get_daily_history(lat, lon, start, end)` (archive since 1940): both return rows ready for
`Database.save_day('daily_weather', **row)`. New daily variables go in `weather.DAILY_VARS` and `Database.TABLES`.
Open-Meteo is CC BY 4.0: keep the source text in Settings.

**Add a text.** Add the key to `en`, `es` and `ca` in `translations.py`. A missing key falls back to English,
so the app never crashes because of a missing translation. Language change needs an app restart (as in UVify).

## Network calls and the UI (important)

In Flet 1.x **don't call `page.update()` from a `threading.Thread`**: on desktop the update
is not sent until some other event happens (the screen looks frozen, then suddenly updates
when you type or click). Do slow work like this instead:

```python
def on_click(self, e):
    self.page.run_task(self.load)              # schedule a coroutine in Flet's event loop

async def load(self):
    self.status.value = 'Loading...'; self.page.update()
    data = await asyncio.to_thread(slow_function, arg1, arg2)   # runs in a thread
    self.status.value = data; self.page.update()                # back in the event loop
```
See `CitySearch.search()` and `App._update_weather()`.

## What changed from UVify

- **Removed:** UV index, skin colour, vitamin D, time till burn, SPF, advices, air quality,
  Torredembarra, googletrans, weatherapi.com and its API key, unused caching/calc files.
- **Weather:** weatherapi → Open-Meteo (free, no key, has historical data). It is only an input of the prediction model now: the weather page, its widgets and the loading / no-connection screens are gone.
- **City search:** finds cities typed in any language and shows a list with region and country.
- **Files:** code moved into `app/` and `app/ui/`; colours and paths in `config.py`.
- **Navigation:** tabs come from one list; no more hidden "Track" tab.
- **Database:** stored in `data/` (or the phone's app folder), new columns are added automatically.
- Catalan added; `ElevatedButton` → `Button` (removed in Flet 1.x); versions pinned.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
