# Demà, millor — hackathon base

Base app for **bitsxLaMarató — "Demà, millor"**, built from [UVify](https://github.com/ReallyTimba/uvify)
(same Flet stack, same look, same code structure). Right now it's just a weather app:
pick a city → current weather, humidity, pressure, wind, sun times and a 3-day hourly forecast.
Everything for the challenge is still to be built by the team.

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
main.py                 App class: loading weather, filling widgets, navigation
app/
  config.py             app name, version, colours, DB path
  db_manager.py         Database (SQLite, one row of settings, as in UVify)
  weather.py            Open-Meteo: search_city(), get_weather()  — no API key
  translations.py       t('key', lang) — en / es / ca
  ui/
    ui_builder.py       UIBuilder: all widgets and pages + navigation bar
    city_search.py      search field + list of results
    ui_dropdowns.py     LanguageSelector
    ui_screens.py       LoadingScreen, NoConnectionScreen
    ui_banners.py       ErrorBanner (banner.show('text'))
assets/                 icon, wallpaper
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
For data with many rows (one per day, etc.) create a new table in `Database.initialize()`.

**Use more weather data.** `weather.get_weather()` returns a plain dict. Add the variable to the
request (`current` / `hourly` / `daily` params, names in the [Open-Meteo docs](https://open-meteo.com/en/docs))
and to the returned dict. Past data: `ARCHIVE_URL` takes the same params plus `start_date` / `end_date`.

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
See `CitySearch.search()` and `App.get_weather()`.

## What changed from UVify

- **Removed:** UV index, skin colour, vitamin D, time till burn, SPF, advices, air quality,
  Torredembarra, googletrans, weatherapi.com and its API key, unused caching/calc files.
- **Weather:** weatherapi → Open-Meteo (free, no key, has historical data); the UI gets a simple dict.
- **City search:** finds cities typed in any language and shows a list with region and country.
- **Files:** code moved into `app/` and `app/ui/`; colours and paths in `config.py`.
- **Navigation:** tabs come from one list; no more hidden "Track" tab.
- **Database:** stored in `data/` (or the phone's app folder), new columns are added automatically.
- Catalan added; `ElevatedButton` → `Button` (removed in Flet 1.x); versions pinned.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
