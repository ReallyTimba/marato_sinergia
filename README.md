# Demà, millor

**A mobile app that helps people with multiple sclerosis know how they will probably feel tomorrow, and why.**

Built by the team **SinerGIA** for **bitsxLaMarató 2026**, challenge *"Demà, millor"*
proposed by the Hospital del Mar.

![Home, daily log and progress screens](.github/screens.png)

*Screens with the fictitious example patient. Top: tomorrow's expected fatigue with its reasons and the
logging badges, the daily log, the progress. Bottom: the professional view (day by day, seasons) and the
hidden cost of the aids.*

## What it does

People with MS do not know how they will feel tomorrow. The app:

1. **Collects** the patient's day in under 30 seconds: fatigue (1–10), symptoms, sleep, activity, stress.
2. **Adds the weather** of the patient's city on its own (temperature, humidity, pressure, daylight), only
   with their consent. Weather is an input of the model and is never shown as a weather screen.
3. **Predicts and explains** tomorrow's fatigue: one word and a face ("Moderate: a normal day for you"), at
   most two reasons ("today was more tiring than usual", "heat tends to tire you"), one piece of advice, and
   a heat warning. It learns each patient's own pattern.
4. **Shows the progress**: fatigue over time next to what the app predicted for each day, sleep, and what
   goes with the patient's harder days (sleep, stress, activity). A **professional view** of the same data
   (no hidden numbers, same words) covers the time between visits: day by day with the detail of each day,
   symptoms, habits, the long-term trend, seasons and heat.
5. **Counts the hidden cost**: expenses (therapies, transport, adaptations, informal care hours) and aids
   (disability, dependency, others) with their application and resolution dates. The app shows the waiting
   days and what the family paid while waiting, guides on which aid to ask for or review (e.g. when an
   EQ-5D-5L check-in or the fatigue log shows a worsening), and covers MS and ALS.
6. **Keeps the patient logging**: a ring of cumulative days with data (it never resets when a day is
   skipped), collectible badges and a logging calendar. It can be turned off.

What it does **not** do: diagnose, or predict a real relapse. A new or worse symptom that lasts more than
24 hours always shows "contact your clinical team", at once.

### Status

| Part | State |
|---|---|
| First launch: language, granular consent (optional uses off until the patient turns them on), city | done |
| Daily log: every answer saved at once, past 2 days editable, symptoms, notes | done |
| Home: next-day prediction with reasons, advice, heat warning, relapse referral | done |
| Progress: fatigue and forecast, sleep, summary tiles, what goes with the harder days | done |
| Professional view (Progress tab): 30 / 90 / 180 days, day by day, symptoms, habits, months, seasons, heat | done |
| Hidden cost (Support tab): expenses and care hours, aids with waiting days, EQ-5D-5L, aid guidance, MS / ALS | done |
| Gamification: cumulative days ring, badges, logging calendar (can be turned off) | done |
| Settings: consents, delete my data, city, gamification, colour-blind colours, example patient, window size | done |
| Encryption of the health data on the device (AES-256-GCM, key in the secure storage) | done |
| Presentation mode: a fictitious example patient on every screen, real data untouched | done |

## Why it is designed this way

- **Fatigue is the most common symptom.** Up to 95% of people with MS have it, according to the unified
  neurorehabilitation protocol of Esclerosis Múltiple España
  ([NeuroEM, 2025](https://esclerosismultiple.com/publicacion/protocolo-unificado-de-neurorrehabilitacion-proyecto-neuroem/)).
- **The daily question is the kind of scale clinicians already use.** The same protocol lists the visual
  analogue scale of fatigue to measure it, and diaries and apps among the tools for periodic assessment.
  The app asks for fatigue on a 1–10 scale, like the study the model was trained on.
- **People stop using health apps quickly, and long questionnaires are skipped.** In Floodlight Open, a
  smartphone study with 1350 people who declared MS
  ([Oh et al., Scientific Reports 2024](https://doi.org/10.1038/s41598-023-49299-4)), they did the active tests
  for 5.6 weeks on average (10.3 weeks among those who stayed past the first week). Of the 284 who never
  finished a whole test session, 99% still answered its short mood question: the longer tests were the ones
  dropped. Older people and those also followed in a clinical study kept using the app longer. Hence a log of
  under 30 seconds, weather added on its own, badges that never punish a missed day, and a view to share with
  the clinician.
- **Those who stay give enough data to personalise.** A few days are enough to learn the patient's usual
  level; the personal reactions (heat, sleep, stress) need weeks to months, which is how long the persistent
  users of Floodlight Open stayed.

## How the prediction works

The model was trained on a real study of daily fatigue reports and wristband data (54 MS patients and 25
healthy controls, about two weeks each). Full analysis and results: [`ml/README.md`](ml/README.md).

- **Fatigue is mostly "who you are".** The strongest predictor is the person's own usual level, learned from
  their reports; a small neural network corrects it with how today went. Error of tomorrow's fatigue:
  **0.85 points** on the 1–10 scale (1.52 for the population average). "High fatigue tomorrow" is predicted
  with AUC 0.91 and calibrated probabilities.
- **Everyone reacts differently.** On top of that, each patient gets their own sensitivity to heat, sleep,
  activity, stress and weekends, learned from their own daily log (Bayesian, so it changes nothing until
  there is evidence). Two weeks per person in the study were too short to see these reactions; months of
  app data will be.
- **Honest about what is not predictable.** Sleep, steps, weather, wristband signals, the clinical profile
  and self-reported stress were all tested and did not improve the population model, so they are not used
  there. Day-to-day ups and downs are mostly unpredictable: when there is nothing to say, the app says
  "a normal day for you" instead of inventing reasons.
- **Light.** The model runs in pure Python on the phone (no numpy, no server): a prediction takes well under
  a millisecond, and it works offline.

## Privacy

- All the patient's data stays **on the device** (local SQLite). Nothing is sent anywhere, except to
  Open-Meteo: the name typed in the city search and, only with the `weather_location` consent, the city's
  coordinates to get the weather. The professional view and the hidden-cost summary are shown on the patient's
  own screen: nothing is uploaded.
- **Health data is encrypted at rest** (`app/encryption.py`): every value of the daily log, predictions,
  weather, expenses, aids and EQ-5D is stored with AES-256-GCM (a modified value is detected, never read).
  The key is created on the first launch and kept in the phone's secure storage (Android Keystore, iOS
  Keychain), never in the database: a copied database file shows on which days there is a record, not what
  it says. Settings (language, city) and the consent history stay readable: they are not health data and
  are needed before the key is read.
- If the key is lost (e.g. a phone restored from a backup that brings the file back but not the key), the
  unreadable records are kept aside in a copy and the app starts fresh, with a message; it never guesses.
- Consent is explicit and granular: the first screen asks the required one (keeping the data on the device)
  and offers each optional use (weather of the city, summaries for the clinical team, research) with its own
  switch, off until the patient turns it on. Every answer is kept with its date.
- "Delete my data" in Settings erases the daily log, the predictions, the weather, the expenses, the aids and
  the EQ-5D answers.

## Run

```bash
python -m venv venv
source venv/bin/activate           # Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py                     # desktop window
```

Everyone should use the same Flet version (`flet==1.1.4`, pinned): Flet's API changes a lot between versions.
On Linux the encryption key goes to the desktop keyring (libsecret + gnome-keyring or KWallet); without one,
the app keeps it in `data/.db_key` for development and logs a warning.

### Ways to start the app

| Command | What for |
|---|---|
| `python main.py` | Desktop window |
| `flet run -d main.py` | Hot reload: the app restarts when a file of its folder is saved (`-r`: subfolders too) |
| `flet run --web main.py` | In the browser |
| `flet run --android` / `flet run --ios` | On your phone, in the Flet app (phone and computer on the same Wi-Fi) |
| `FLET_APP_STORAGE_DATA=/tmp/try python main.py` | Another database folder: a first launch from scratch, the real data untouched (PowerShell: `$env:FLET_APP_STORAGE_DATA="C:\tmp\try"; python main.py`) |

### Presentations

**Show it as on a phone** (on a computer): open the window with a phone's screen size.
```bash
python main.py --device pixel-7          # iphone-se, iphone-15, galaxy-s23, android-small, ipad-mini...
python main.py --size 400x850 --fixed    # any size; --fixed: the window cannot be resized by mistake
python main.py --list-devices
flet run -d main.py -- --device pixel-7  # with flet run, the app's own options go after --
DEMA_DEVICE=pixel-7 python main.py       # the same through an environment variable
```
Settings → *Window size* changes it live (only on a computer).

**The example patient.** A new install has no history, so the prediction appears after the
first daily log. To show the whole app at once, turn on **Settings → Example patient (presentation)**: every
screen fills with a fictitious patient (two years of daily log with symptoms and notes, a past relapse,
stored predictions, weather around the usual temperatures of the month, expenses, aids, an EQ-5D check-in
every three months, the progress ring), so the long-term cards of the professional view (months, 3-month
trend, seasons, heat) are filled too. Its season follows the real calendar (summer is harder, as with heat in
MS), so the pattern is right whatever the day of the presentation. A yellow "Example patient · fictitious
data" bar stays on top. It runs on a separate, temporary database: the real data is never touched, and
switching it off (or restarting the app) goes back to it. The example patient
is `app/demo/demo_patient.json`, generated by `ml/daily/make_demo_patient.py`; not a real person.

### Data for development

To write the example patient into the local database itself instead (e.g. for screenshots), or a real
study patient:

```bash
python -m ml.daily.seed_app --fictitious              # add --replace if the database already has a log
python -m ml.daily.seed_app --fictitious --until yesterday   # the card then shows today's prediction
ml/.venv/bin/python -m ml.daily.seed_app --user <id>  # a real study patient (needs data/, not in git)
```

### Component galleries

The reusable charts and input components, each in a window of its own (add `--web` for the browser):

```bash
python -m app.charts.demo          # every chart (line, bar, area, pie, scatter, calendar, timeline), with styles
python -m app.data_input.demo      # sliders, choices, steps and forms in every theme, and a sample daily log
```

### Tests

App (the app's `venv`):

```bash
python -m app.prediction.tests     # prediction, home card, log screen, consent screen, progress tab, badges,
                                   # calendar, window sizes
python -m app.encryption_tests     # encryption of the health data, lost key
python -m app.demo_tests           # example patient (presentation mode)
```

Models, in a separate environment with PyTorch (not needed to run the app):

```bash
python3 -m venv ml/.venv
ml/.venv/bin/pip install -r ml/requirements.txt --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple
ml/.venv/bin/python -m ml.daily.tests     # next-day model: the runtime the app uses
ml/.venv/bin/python -m ml.tests           # fatigue profile model (FSMC)
```

Training, evaluation and the data analysis (`ml.daily.analysis`, `compare`, `train`, `demo`) need the study
data in `data/`, which is not in git: see [`ml/README.md`](ml/README.md).

## Structure

```
main.py                 App class: screens flow, navigation, background weather, prediction refresh
app/
  config.py             app name, version, colours, DB path, consent purposes, patient day start
  db_manager.py         Database (SQLite): settings row + data tables (log, weather, predictions, expenses, aids, EQ-5D, consents)
  encryption.py         AES-256-GCM for the health tables; key in the secure storage (load_key / use_key_file)
  demo_mode.py          example patient for presentations, on a separate temporary database (start / stop)
  window_presets.py     phone-sized windows on a computer (--device / --size, Settings → Window size)
  palette.py            colours that carry a meaning (fatigue, stress, sleep levels), default and colour-blind
  weather.py            Open-Meteo, no API key: search_city() and the daily weather for the model
  translations.py       t('key', lang): ca / es / en
  evolution.py          data of the Progress tab: history, forecasts shown, summary, professional view, seasons
  gamification.py       cumulative logged days, badges, logging calendar data
  demo/demo_patient.json  the example patient (presentation mode, and Progress until the user has logged a fatigue)
  costs/                hidden cost (Support tab)
    page.py             CostsPage: EQ-5D check-in, aid guidance, aid tracker, expenses, hidden-cost summary
    calculator.py       expense totals (care hours at the legal rate), cost assumed while waiting for an aid
    aids.py             waiting days against the 60-day Pla Cura target and the 180-day legal limit, guidance
    eq5d.py             EQ-5D-5L index (Spanish value set) and when to suggest a new check-in
    db_helper.py        reads and writes of expenses, aids and EQ-5D
    texts.py            ct('key', lang): texts of the Support tab, ca / es / en
  charts/               reusable Flet charts (line, bar, area, pie, scatter, calendar, timeline)
  data_input/           reusable input components (sliders, choices, toggles, forms)
  prediction/
    runtime.py          next-day fatigue model, pure Python (trained in ml/daily/)
    service.py          refresh(): local DB -> prediction for the home card; stores it in `predictions`
    daily_model.json    the trained model (exported by ml.daily.train)
  ui/
    ui_builder.py       UIBuilder: pages and navigation bar
    prediction_card.py  PredictionCard: the home screen
    ui_dailylogger.py   DailyLogger: daily log tab
    ui_evolution.py     EvolutionPage: progress tab, patient and professional views
    evolution_visuals.py  meters, range bar and day strip of the Progress tab
    ui_gamification.py  progress ring, badges and logging calendar of the home screen
    ui_theme.py         card gradient and shadows shared by the screens
    ui_screens.py       ConsentScreen, LanguageScreen (first launch)
    city_search.py      search field + list of results
    ui_dropdowns.py     LanguageSelector
    ui_banners.py       ErrorBanner (banner.show('text'))
assets/                 badge images and icons (packaged with the app)
ml/                     training and evaluation of the fatigue models (see ml/README.md)
```

## For developers

**Add a tab.** Build the page in `UIBuilder._build_pages()` (e.g. `self.notes_page = ft.Container(...)`),
then add one line to `self.nav_pages` in `UIBuilder._setup_navigation()`:
```python
('notes_nav', ft.Icons.STICKY_NOTE_2_OUTLINED, ft.Icons.STICKY_NOTE_2, self.notes_page),
```
and the `notes_nav` text in `translations.py`. `App.navigate()` picks it up by itself. Home must stay
first: `App.show_home()` selects tab 0.

**Make a widget in the same style.** `self.widget(content, height=...)` gives the gradient card;
`self.small_widget(icon, title, value)` gives a tile with icon, title and value centred under each other
(like the tiles of the Progress tab). Sizes shared by all screens are at the top of `ui_builder.py`:
`TILE_HEIGHT`, `CONTROL_WIDTH`, `GAP`. Change them there, not in each widget, so everything stays aligned.

**Colours that mean something** (a level of fatigue, stress or sleep, a warning): use
`palette.color('low' | 'mid' | 'high' | 'good' | 'fair' | 'warn' | 'bad')` from `app/palette.py`, never a hex,
so Settings → *Colour-blind friendly colours* (blue / yellow / orange, and a dot on high-fatigue days) also
changes them. Read the colour when the screen is built; always keep a word or a number next to it.

**Save a new setting.** Add a column to `Database.COLUMNS` (e.g. `'notifications': 'INTEGER DEFAULT 1'`),
then `Database.set(notifications=0)` / `Database.get('notifications')`.
Existing databases get the new column automatically on start: no need to delete `data.db1`.
For data with many rows use the data tables below.

**Store patient data.** The tables are described in `Database.TABLES` (`db_manager.py`). To add a field,
add it there: existing databases get it on the next start, as with settings. A typo in a table or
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
Dates are `'YYYY-MM-DD'` strings. `daily_weather` is metric (°C, hPa), as the app shows it.
A skipped answer is stored as `NULL`, never `0`.

**Encryption.** The tables in `Database.PERSONAL_TABLES` are health data: the helpers above encrypt every value
on write and decrypt on read, except `Database.PLAIN_COLUMNS` (keys and dates, which SQL sorts and filters by).
So: always use the helpers for those tables (never raw SQL), and add any new table with patient data to
`PERSONAL_TABLES` (it is then encrypted and erased by "delete my data"). Values come back with their type
(int, float, text). Without the key the helpers raise instead of writing plain text: the app loads it in
`main()` (`encryption.load_key()`), scripts and tests call `encryption.use_key_file()`. Checks:
`python -m app.encryption_tests`.

**Tests.** All the commands are in [Run → Tests](#tests). Each module prints one line per check and ends
with "all checks passed"; a failed check stops it with its name.

**Update the fatigue prediction.** `self.app.refresh_prediction()` recomputes the home card from the local
data in a few milliseconds, off the UI thread. It runs on start, after the weather download, when coming
back to the home tab and, debounced (`delay=1.0`), after every answer of the daily log screen. The card
shows tomorrow's prediction, or today's (made yesterday evening) with a "Log today" button while today has
no fatigue value yet. A `symptoms_over_24h=1` in today's log shows the "contact your clinical team" alert
at once. The patient's day starts at `DAY_START_HOUR` (4 a.m., `config.py`) for the log, the prediction and
the progress. The model reads `date`, `fatigue` (1–10), `sleep_hours`, `activity` (0–3), `stress` (0–10)
and, if added, `steps` from `daily_log`.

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

**Use more weather data.** There is no weather screen: the daily weather feeds the model, the heat warning
of the home card and the heat card of the professional view.
`get_daily_weather(lat, lon)` (last days + tomorrow's forecast) and `get_daily_history(lat, lon, start, end)`
(archive since 1940) return rows ready for `Database.save_days('daily_weather', rows)`. New daily variables
go in `weather.DAILY_VARS` and `Database.TABLES`. Open-Meteo is CC BY 4.0: keep the source text in Settings.

**Add a text.** Add the key to `ca`, `es` and `en` in `translations.py`. A missing key falls back to English,
so the app never crashes because of a missing translation. Changing the language needs an app restart.

**Network calls and the UI (important).** In Flet 1.x **don't call `page.update()` from a
`threading.Thread`**: on desktop the update is not sent until some other event happens (the screen looks
frozen, then suddenly updates). Do slow work like this instead:
```python
def on_click(self, e):
    self.page.run_task(self.load)              # schedule a coroutine in Flet's event loop

async def load(self):
    self.status.value = 'Loading...'; self.page.update()
    data = await asyncio.to_thread(slow_function, arg1, arg2)   # runs in a thread
    self.status.value = data; self.page.update()                # back in the event loop
```
See `CitySearch.search()` and `App._update_weather()`.

## Data and credits

- **Weather:** [Open-Meteo](https://open-meteo.com/) (forecast and historical archive), CC BY 4.0. The app
  cites the source in Settings.
- **Training data:** a research study of daily fatigue reports and wristband data, cleaned by the team. It is
  not included in this repository; the trained models in `app/prediction/` and `ml/artifacts/` contain only
  network weights and aggregate statistics, no patient rows.
- **Demo patient:** fictitious, generated by `ml/daily/make_demo_patient.py`; not a real person.
- **Built with** [Flet](https://flet.dev/) (Python + Flutter). The project started from
  [UVify](https://github.com/ReallyTimba/uvify), a weather app with the same stack and code structure.

## Team

**SinerGIA**: [ReallyTimba](https://github.com/ReallyTimba), [nilhima](https://github.com/nilhima),
[rogerbofill](https://github.com/rogerbofill), [Deepwoods00](https://github.com/Deepwoods00).

## License

[MIT](LICENSE) © 2026 SinerGIA.
