# Fatigue risk model

Standalone for now: nothing in `app/` imports it yet. It will be integrated once we are sure it works.

## Run

```bash
python3 -m venv ml/.venv
ml/.venv/bin/pip install -r ml/requirements.txt --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple

ml/.venv/bin/python -m ml.compare    # network vs simpler models -> ml/reports/comparison.md   (~40 s)
ml/.venv/bin/python -m ml.train      # final model -> ml/artifacts/fatigue_model.json + ml/reports/training.png
ml/.venv/bin/python -m ml.tests      # checks of the runtime the app will use
ml/.venv/bin/python -m ml.demo       # what the app will do: predict, explain, personalise, alerts
```

Input: `data/dades_nn_sense_escalar.csv` (not in git; how it was built: `data/preparacio_dades_nn.md`).

## Inputs and outputs

| | What | Where |
|---|---|---|
| **In** | Profile a patient can enter: age, sex, MS type, years since onset and diagnosis, EDSS, MS treatment, other medication, season | `FEATURE_SETS['app']` in `config.py` |
| In (optional) | Clinic measurements: functional systems, MSSS/ARMSS, hand grip, 9-hole peg test | `FEATURE_SETS['clinic']` |
| In (later) | Daily factors: sleep, stress, activity, weather. **Not in this table yet** | `DYNAMIC_FEATURES` |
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

1. **The target is FSMC, a questionnaire about the last weeks, not tomorrow's fatigue.** The app's daily log asks fatigue 0–10. The daily model needs a daily target from the rest of the dataset, or a mapping between the two.
2. **Season (`mes_sin`, `mes_cos`)** is learned from about 128 visits in 2020–2021 (COVID). It is probably not reliable; remove it once real weather data arrives.
3. **Explanations are associations, not causes.** For example, "other medication" goes with higher fatigue probably because of what is being treated. The app must word them that way.
4. **FSMC cut-offs** (Penner 2009) and the **alert thresholds** need confirming by the clinical team.
5. **Dates.** If this dataset is BarKA-MS (it looks like it: FSMC, EDSS, hand grip, German column names), its dates are shifted for privacy, so weather cannot be joined by date. This needs checking before relying on it.
6. Imputation in the data prep used statistics of the whole dataset (`preparacio_dades_nn.md`, section 5). The effect is small.

## When the rest of the data is ready

- **New per-visit columns:** add them to `FEATURE_SETS` (and `FEATURE_GROUPS` for explanations), then rerun `ml.compare` and `ml.train`.
- **Daily factors** (sleep, steps, heart rate, weather): put them in the feature set and in `DYNAMIC_FEATURES`, so each patient gets personal sensitivities.
- **Integration in the app:**
  - copy `fatigue/runtime.py` and `fatigue_model.json`;
  - store each patient's `PersonalAdapter.to_dict()` in the DB;
  - add translations for the group keys and alert codes.
