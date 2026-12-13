# Fatigue models

The next-day model is integrated in the app (`app/prediction/`, home-screen card). The profile model is still standalone.

There are two models, for the two time scales of the challenge:

| Model | Package | Data | Predicts | Use in the app |
|---|---|---|---|---|
| **Next-day fatigue** (main) | `ml/daily/` | `data/0x_*.csv`: daily fatigue reports + wristband, 79 people × ~14 days | Tomorrow's fatigue (1–10), P(high), P(worse than usual), with reasons | Home screen: risk for tomorrow |
| Fatigue profile (FSMC) | `ml/fatigue/` | `data/dades_nn_sense_escalar.csv`: clinical visits | Weeks-level fatigue level from the clinical profile | Long term: profile, professional summary |

## Run

```bash
python3 -m venv ml/.venv
ml/.venv/bin/pip install -r ml/requirements.txt --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple

# next-day model (downloads the Open-Meteo weather once into ml/cache/)
ml/.venv/bin/python -m ml.daily.analysis   # what the data says -> ml/reports/daily_analysis.md       (~6 s)
ml/.venv/bin/python -m ml.daily.compare    # models compared   -> ml/reports/daily_comparison.md     (~1 min)
ml/.venv/bin/python -m ml.daily.train      # final model -> app/prediction/daily_model.json + ml/reports/daily_training.png
ml/.venv/bin/python -m ml.daily.tests      # checks of the runtime the app uses
ml/.venv/bin/python -m ml.daily.demo       # one patient day by day, as the app would show it
ml/.venv/bin/python -m ml.daily.seed_app   # fill the app's local DB with 14 real days of a study patient (dev)
venv/bin/python -m ml.daily.seed_app --fictitious   # two years of the fictitious patient (public demos, no study data)

# profile model (FSMC)
ml/.venv/bin/python -m ml.compare    # -> ml/reports/comparison.md   (~40 s)
ml/.venv/bin/python -m ml.train      # -> ml/artifacts/fatigue_model.json + ml/reports/training.png
ml/.venv/bin/python -m ml.tests
ml/.venv/bin/python -m ml.demo
```

Everything runs on the CPU in about a minute. A GPU does not help with daily summaries of ~1000 rows.

The exported models are in git, so the app works without the data: the next-day model ships with the app (`app/prediction/daily_model.json`), the profile model is `ml/artifacts/fatigue_model.json`. After retraining, commit the new JSON: it records its training date and cross-validated metrics.

---

# Next-day fatigue model (`ml/daily/`)

## Data

`data/master_daily_dataset.csv`: the 4 cleaned daily tables of the Everion wristband + app study (fatigue, walks, wristband sensors, HRV and sleep), merged by the team and joined with the profile (age, sex, MS type, EDSS). Plus `data/05_calib_stress_daily.csv`: evening self-reported stress (0–10).
- 54 MS patients and 25 healthy controls, about 14 consecutive days each.
- 1066 person-days, of which 975 have tomorrow's fatigue: 678 of them for patients.
- Fatigue is a VAS from 1 (none) to 10 (extreme), reported about 4 times a day and averaged per day.
- Self-reported stress: only 12 people (8 patients), 151 days.
- The master table's values are the same as the 4 tables (checked). Its engineered columns (`walk_overload_ratio`, `*_dev`...) use the person's median over the **whole** period, future days included: a leak for prediction, so they are not used. `build_features()` recomputes the same ideas with past days only (`runtime.DEV_FEATURES`). Its spike label (tomorrow ≥ the person's median + 1.2) is used only as an extra evaluation target.

**The dates are real, so real weather can be joined.** The wristband barometer follows the day-to-day pressure of Zurich (Open-Meteo archive):
- the median per-person correlation is 0.93 at the same date;
- it drops to 0.55 at ±1 day and to 0 at ±1 year.

So `data.py` adds Zurich's daily weather (temperature, humidity, pressure, daylight), with the same column names as the app's `daily_weather` table. This is an approximation: participants live at different places.

## What the data says (`reports/daily_analysis.md`)

1. **Fatigue is mostly "who you are".**
   - Among patients, people differ with SD 1.48 points, but one person varies from day to day with SD 1.00.
   - A person's usual level is learned after very few reports: the population prior weighs only as much as half a day of the person's own reports (k = σ²/τ² = 0.46).
2. **No measured factor moves tomorrow's fatigue by much at the population level.** Within-person effects on tomorrow, per unit:
   - heat +5 °C: −0.04, CI [−0.16, +0.09];
   - +1 h of sleep: −0.03;
   - +3000 steps: −0.00;
   - pressure change, HRV, EDA, skin temperature: all within ±0.1 point.
   - The only clear effect: **the day before a weekend, fatigue is ~0.2 points lower**.
3. **The master table's new signals do not survive without the leak.**
   - "Walk overload" the day before a fatigue spike: 1.47× the usual steps vs 1.15× on other days with the table's column, but **1.25× vs 1.17× (medians both 1.00)** when the usual steps come from past days only, which is what the app can know. Within the person, +0.5 in the ratio moves tomorrow by +0.02 points, CI [−0.02, +0.06].
   - Self-reported stress correlates with tomorrow's fatigue (r = +0.39 in patients, as the data notes say), but that is mostly "who you are": **within the person, r = +0.06 [−0.08, +0.23]**.
   - EDSS goes with the person's usual fatigue (r = +0.46 [+0.17, +0.66] between patients), but after the first fatigue report the person's own data says more: using EDSS for the starting point of the usual level does not improve even the first day (MAE 0.994 vs 0.998).
4. **Do people react differently? Not detectable in 14 days.** Without detrending, heat and humidity look heterogeneous (p ≈ 0.04). After removing each person's linear trend over the 2 weeks, that disappears (p = 0.19). The apparent "heat reaction" was a drift: the season changes during the 2 weeks while fatigue drifts too. Two weeks per person is too short to tell heat-sensitive patients from the others. This needs the app's own long-term data.

These are associations, not causes.

## Inputs and outputs

| | What | Where |
|---|---|---|
| **In** | The patient's own fatigue reports (daily log), oldest first, today last | `days` in `DailyModel.predict()` |
| In (adapter) | What the daily log collects: sleep hours, activity 0–3, stress 0–10; weather today and tomorrow (`daily_weather` rows), weekday; steps if a pedometer is added | `PersonalAdapter` |
| In (tested, not used) | App factors (sleep, steps, weather), wristband values and their deviations from the person's baseline, profile (age, sex, MS type, EDSS), self-reported stress, as network inputs | `FEATURE_SETS` |
| **Out** | Tomorrow's expected fatigue (1–10) ± sd, and the person's usual level | `predict()` → `expected`, `sd`, `usual` |
| Out | P(high: tomorrow ≥ 6) and P(worse: tomorrow ≥ usual level + 1) | `predict()` → `p` |
| Out | Reasons: usual level vs. population, today's fatigue, and with the adapter "your sensitivity to heat / sleep / activity / steps / stress / weekend" | `explain()`, `adjust()['personal']` |
| Out | Alerts with their reason: possible relapse → refer to the clinical team, high risk, worse than usual, heat, still learning (< 3 days) | `alerts()` |

## Design

```
daily log ─► personal history (Bayesian running mean "usual level", personal sd, today's and yesterday's deviation)
                 │
                 ▼
     DailyNet ×5:  expected = 1 + 9·sigmoid( logit(usual level) + correction )      spread = exp(...)
                 │       P(event) = sigmoid((expected − cut) / spread)
                 ▼
     PersonalAdapter (one per patient): + personal sensitivities to heat, sleep, activity, steps, stress, weekend
                 ▼
     explain() / alerts()
```

- **Same features in training and in the app.** `app/prediction/runtime.py::build_features()` builds every training row day by day, using only the days up to that one, and the app calls the same function. Nothing from the future leaks in, and the app computes exactly what the network was trained on.
- **Long histories.** In the app only the last 28 days define the usual level (`HISTORY_WINDOW_DAYS`: it follows relapses and treatment changes), and more reported days than the training maximum (13) count as 13, so the network never extrapolates.
- **The network starts from the person's usual level** (in logit space, so the output stays within 1–10 through the sigmoid) and learns how far tomorrow moves from it. A second output gives a per-person spread: people with irregular fatigue get wider distributions. The loss is the logistic NLL. After training, the spread is recalibrated on the early-stopping people.
- **The personal adapter** is a Bayesian linear regression on top of the population prediction. Its prior is 0, so with no data it gives exactly the population prediction. The prior width (0.1 point per unit) was chosen day by day on the test patients: it is the largest value that does not hurt on the real data. It stores only sums in a small JSON, and `decay < 1` forgets old days.
- **App runtime in pure Python** (`app/prediction/runtime.py`, no numpy): the network is tiny, so a prediction takes well under a millisecond and the app needs no extra dependency (smaller package, faster start on low-end phones). `ml.daily.train` checks that it matches PyTorch: the gap is about 1e-6.

## Results (cross-validated by person, patients only)

Full table: [`reports/daily_comparison.md`](reports/daily_comparison.md). Exported model: network tanh 16, `history` features.

| Model | MAE tomorrow | NLL | AUC high | Brier high (base 0.145) | AUC worse | Brier worse (base 0.130) |
|---|---|---|---|---|---|---|
| Population mean | 1.52 | 2.06 | – | 0.151 | – | 0.210 |
| Tomorrow = today | 0.98 | 1.66 | 0.88 | 0.094 | 0.63 | 0.149 |
| Usual level only | 0.88 | 1.52 | 0.91 | 0.087 | 0.56 | 0.129 |
| Ridge, history | 0.851 | 1.486 | 0.91 | 0.086 | 0.60 | 0.128 |
| **Network, history (exported)** | **0.847** | **1.475** | **0.91** | **0.085** | **0.63** | **0.128** |
| Network, + weather / sleep / steps | 0.857–0.860 | 1.49–1.50 | 0.90 | 0.087 | 0.57–0.59 | 0.130 |
| Network, + wristband | 0.862 | 1.50 | 0.90 | 0.088 | 0.54 | 0.130 |
| Network, + profile (age, sex, MS type, EDSS) | 0.856 | 1.494 | 0.90 | 0.087 | 0.60 | 0.128 |
| Network, + self-reported stress (masked) | 0.847 | 1.479 | 0.91 | 0.086 | 0.63 | 0.127 |
| Network, + walk overload (causal) | 0.847 | 1.478 | 0.91 | 0.086 | 0.64 | 0.127 |
| Network, everything (inc. wristband deviations) | 0.861 | 1.506 | 0.90 | 0.088 | 0.55 | 0.130 |

The team's spike label is predicted with AUC 0.59 by the exported network (0.55 with the usual level alone). On the 8 patients with stress data, adding stress makes it worse (AUC "worse" 0.62 → 0.51).

What this means:
- **The usual level does most of the work.** The error drops from 1.52 to 0.88 points. It also improves as the person reports: 1.01 points with 1–3 days, 0.75 with 8–14 days.
- **"High fatigue tomorrow" is well predicted** (AUC 0.91, Brier 0.085 vs 0.145) and calibrated (`reports/daily_training.png`).
- **"Worse than your usual" is hard.** AUC is 0.63, and the probabilities barely beat the base rate. Day-to-day ups and downs are mostly unpredictable with these data. The app should say so ("usual day expected"), not invent reasons.
- **The network beats ridge** by a small, consistent margin in NLL (its per-person spread) and in the "worse" AUC. Activation and size do not matter (tanh, ReLU, 16 and 32-16 are all within noise).
- **Adding sleep, steps, weather or wristband values makes it slightly worse.** They are noise at the population level, so they go into the personal adapter instead. That matches the two-level weights proposed in the data notes: global weights (≈ 0 here) and personal ones.
- **The master table (profile, deviations, stress) does not improve it either.** Stress and walk overload are within noise; the profile and the full set make it worse (more inputs than signal for 79 people). The exported model stays the same. What changed is the adapter: its factors are now exactly what the app collects (activity 0–3 and stress 0–10 from the daily log, instead of wristband steps).
- **Personal adapter.** On the real 14 days it learns nothing and changes nothing (MAE 0.847 → 0.847). When each patient is given a made-up heat sensitivity (SD 0.5 point per 5 °C), it lowers the error from 1.13 to 1.03, and with a wider prior to 0.93. The mechanism works, and `ml.daily.tests` checks it. It needs longer real data to have something to learn.

## Limitations and open questions

1. **14 days per person.** That is enough for the usual level, too short for personal reactions to heat or sleep. Once the app has months of data, re-estimate the adapter prior (`DYNAMIC_PRIOR_SD`), probably upwards.
2. **Scale of the daily log.** The app stores `fatigue` 0–10, but the model uses the study's VAS 1–10, so the daily log should use 1–10. The study averages about 4 reports a day and the app takes one, which is noisier: either allow several quick reports or expect a slightly worse error.
3. **Weather for a single point (Zurich)**, an approximation for everybody. In the app it will be the patient's own city.
4. **Profile.** With the master table the profile is joined, and it does not help the next-day prediction (see above). It still matters for the professional summary and for the weeks-level profile model.
5. **Thresholds** (`high` ≥ 6, `worse` = +1, alert probabilities) are a first proposal to validate with the clinical team.
6. **Self-reported stress** exists for only 12 people, so the network does not use it; each patient's own sensitivity to stress is learned by the adapter from the app's daily log. `tiredness` was left out by the team: it correlates +0.88 with the fatigue VAS of the same minute, so it adds nothing (and supports a single fatigue question in the 30-second log).

---

# Fatigue profile model, FSMC (`ml/fatigue/`)

## Inputs and outputs

Input: `data/dades_nn_sense_escalar.csv` (not in git; how it was built: `data/preparacio_dades_nn.md`).


| | What | Where |
|---|---|---|
| **In** | Profile a patient can enter: age, sex, MS type, years since onset and diagnosis, EDSS, MS treatment, other medication, season | `FEATURE_SETS['app']` in `config.py` |
| In (optional) | Clinic measurements: functional systems, MSSS/ARMSS, hand grip, 9-hole peg test | `FEATURE_SETS['clinic']` |
| In (not used) | Daily factors: sleep, stress, activity, weather. Not in this table (one row per patient): the next-day model above uses them | `DYNAMIC_FEATURES` (empty) |
| **Out** | For total, cognitive and motor fatigue (FSMC): expected score ± uncertainty, and P(≥ mild), P(≥ moderate), P(≥ severe) | `FatigueModel.predict()` |
| Out | Factors associated with the prediction, in points and probability | `FatigueModel.explain()` |
| Out | Patient's own pattern: personal offset and, with daily data, personal sensitivity to each factor | `PersonalAdapter` |
| Out | Alerts with their reason: possible relapse → refer to the clinical team, high fatigue risk, heat | `alerts()` |

Some outputs are deliberately left out:
- **No diagnoses, contraindications or treatment advice.** That is a clinical decision, the challenge rules exclude it, and it would make the app a medical device (MDCG 2019-11).
- **No prediction of a real relapse.** Symptoms lasting more than 24 h only trigger "contact your clinical team".
- **The alerts are rules, not learned.** They follow the clinical context in `CLAUDE.md`. Their thresholds (`config.ALERTS`) are a first proposal **to validate with the clinical team**.

## Design

```
profile ─► scaler ─► FatigueNet ×5 (ensemble) ─► expected cognitive, motor (sigmoid → 10..50); total = sum
                                                   │
                     P(score ≥ cut) = sigmoid((expected − cut) / s)      s = uncertainty from cross-validation
                                                   │
                     PersonalAdapter (one per patient) ─► personal prediction ─► explain() / alerts()
```

- **Network** (`fatigue/model.py`): grown from `Net` in `data/sinlearn.py`. Hidden layers Linear → tanh → Dropout (32, 16), input dropout and weight decay. Early stopping uses people the network has not seen, and 5 seeds are averaged.
- **Why a score plus uncertainty, not one sigmoid per level.** The data has the exact FSMC score, not only the level, and learning the score uses all of that information, which matters with about 100 rows. The probability of each level follows from the score, so the output is still a sigmoid. P(mild) ≥ P(moderate) ≥ P(severe) always holds. The loss is the logistic negative log-likelihood, the same family as the sigmoid.
- **Activation.** ReLU, tanh and GELU give the same results within noise (see the table). tanh is slightly more stable on the `app` set.
- **App runtime** (`fatigue/runtime.py`): numpy only. PyTorch does not exist for Flet on Android/iOS; numpy does. `ml.train` checks that the numpy runtime gives the same numbers as PyTorch.

## Different people, different reactions

On the data:
- **Between people**, fatigue varies with SD 21.7 points.
- **Within one person**, across visits about 15 days apart, the SD is only 3.6 points.

What makes someone fatigued is mostly personal and stable, and the profile only explains part of it. So:

- **`PersonalAdapter`** gives each patient their own correction on top of the population model: `personal = population + offset + sensitivities · daily factors`.
  - It is Bayesian: with no data it equals the population model (same uncertainty), and each report from the patient moves it further.
  - Its prior widths are estimated from the data: τ is how much people differ from the model, σ is how much one person varies.
  - It stores only sums (about 700 bytes of JSON per patient), never the raw history. `decay < 1` lets old data fade as the disease changes.
- **Personal sensitivities** (heat, sleep, activity…) answer "people react differently to the same factor". The mechanism works, and `ml.tests` checks that it recovers sensitivities of +4, −2 and 0 for three simulated patients. It has nothing real to learn until we have daily data.

## Results (cross-validated by person, patients only)

Full table: [`reports/comparison.md`](reports/comparison.md). Exported model: network, `app` features.

| | Total FSMC error | P(≥ moderate) Brier |
|---|---|---|
| Always the average | 19.9 points | 0.268 (base rate 0.250) |
| Population model (ridge or network, new user) | 15.2–15.5 points, AUC 0.72–0.73 | 0.22 |
| **+ PersonalAdapter after 1 report** | **5.7–5.8 points** | **0.065–0.068** |

What this means:
- **The population model is weak but useful.** It ranks a fatigued patient above a non-fatigued one 72 % of the time, and it is only a starting point for a new user.
- **On this table the network is no better than ridge regression.** With 69 patients that is expected. The network's value should come with the daily data (non-linear effects such as "too much activity also worsens") and with the personal sensitivities. Keep ridge as the baseline every new model has to beat.
- **Clinic measurements (hand grip, peg test, functional systems) do not improve the profile model**, so the app does not need them.
- **`fs_cerebral` (the leak described in the data notes) barely changes the results.** It is excluded anyway.
- **Calibration:** see `reports/training.png`. The probabilities are slightly too confident at the extremes (predicted 0.86, observed 0.76).

## Limitations and open questions

1. **The target is FSMC, a questionnaire about the last weeks, not tomorrow's fatigue.** Tomorrow's fatigue is the job of the next-day model (`ml/daily/`).
2. **Season (`mes_sin`, `mes_cos`)** is learned from about 128 visits in 2020–2021 (COVID). It is probably not reliable; remove it once real weather data arrives.
3. **Explanations are associations, not causes.** For example, "other medication" goes with higher fatigue probably because of what is being treated. The app must word them that way.
4. **FSMC cut-offs** (Penner 2009) and the **alert thresholds** need confirming by the clinical team.
5. **Dates.** Most likely not BarKA-MS. For most people, the first visit date matches the start of their 14-day monitoring in the daily tables, so the visits come from the same study, and those dates are real (they match Zurich's weather).
6. Imputation in the data prep used statistics of the whole dataset (`preparacio_dades_nn.md`, section 5). The effect is small.

## When the rest of the data is ready

- **New per-visit columns:** add them to `FEATURE_SETS` (and `FEATURE_GROUPS` for explanations), then rerun `ml.compare` and `ml.train`.
- **Daily factors** (sleep, steps, heart rate, weather): put them in the feature set and in `DYNAMIC_FEATURES`, so each patient gets personal sensitivities.
- **Integration in the app:**
  - copy `fatigue/runtime.py` and `fatigue_model.json`;
  - store each patient's `PersonalAdapter.to_dict()` in the DB;
  - add translations for the group keys and alert codes.
