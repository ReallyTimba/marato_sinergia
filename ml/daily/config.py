"""Everything that defines the next-day fatigue model: data files, features, targets, hyperparameters.

Data: data/master_daily_dataset.csv (the 4 cleaned daily tables of the Everion wristband + app study merged,
plus age, sex, MS type and EDSS: 54 MS patients and 25 healthy controls, ~14 days each) and
data/05_calib_stress_daily.csv (evening self-reported stress 0-10, 12 of the people). One row = one person
x one day. See ml/README.md.
Change things here, not in the code.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(ROOT, 'data')
MASTER_FILE = 'master_daily_dataset.csv'
STRESS_FILE = '05_calib_stress_daily.csv'
# Engineered columns of the master table computed with the person's median over the WHOLE period (future
# days included): fine for describing the data, a leak for prediction. Never used; build_features()
# recomputes the same ideas with past days only.
LEAKY_COLUMNS = [
    'fatigue_dev', 'fatigue_tomorrow_dev', 'fatigue_jump_today', 'pressure_drop_1d', 'walk_overload_ratio',
    'cadence_drop_dev', 'sleep_rmssd_dev_pct', 'sleep_hr_dev', 'skin_temp_p95_dev', 'wake_stress_dev', 'eda_dev_pct',
]
# Kept only as an extra evaluation target (the team's "spike": tomorrow >= the person's median + 1.2)
SPIKE_LABEL = 'is_tomorrow_spike'
ARTIFACTS_DIR = os.path.join(ROOT, 'ml', 'artifacts')
REPORTS_DIR = os.path.join(ROOT, 'ml', 'reports')
CACHE_DIR = os.path.join(ROOT, 'ml', 'cache')                       # downloaded weather (git-ignored)
MODEL_FILE = os.path.join(ROOT, 'app', 'prediction', 'daily_model.json')   # shipped with the app (tracked)

ID_COL = 'user_id'
DATE_COL = 'date'
PATIENT_CATEGORY = 'MS_Patients'

# ------------------------------------------------------------------ weather
# The study does not give the place, but the wristband barometer follows the real pressure of
# northern Switzerland day by day (median per-person correlation 0.92 with Zurich, peak at lag 0, none
# at +-1 year), so the dates are real. We use Open-Meteo's archive for Zurich as the ambient weather:
# an approximation (people live at different places and travel), same names as the app's daily_weather.
WEATHER_POINT = {'name': 'zurich', 'lat': 47.37, 'lon': 8.54, 'timezone': 'Europe/Zurich'}

# ------------------------------------------------------------------ target and events
# fatigue VAS of the study: 1 (no fatigue) .. 10 (extreme), several reports a day -> daily mean.
SCALE = (1.0, 10.0)
TARGET = 'fatigue_tomorrow_mean'
TODAY = 'fatigue_mean'
# Events the app shows as probabilities. 'high' is absolute; 'worse' is relative to the person's own
# usual level (personal baseline known at prediction time). Thresholds to validate with the clinical team.
EVENTS = {
    'high': {'kind': 'absolute', 'cut': 6.0},        # tomorrow's mean fatigue >= 6 (~15 % of the days)
    'worse': {'kind': 'relative', 'cut': 1.0},       # >= 1 point above the usual level of that person
}

# ------------------------------------------------------------------ personal history (causal)
# Computed from the days up to and including today only, the same way in training and in the app
# (runtime.personal_history). The prior (population mean, between-person sd tau, within-person sd sigma)
# is estimated on the training people and stored in the model.
SD_PRIOR_DAYS = 5          # pseudo-days of the population within-person sd in the personal sd
# Only the last N days define the usual level (the disease changes; relapses, treatment...). The study has
# ~14 days per person, so this changes nothing in training; in the app it keeps the level current.
HISTORY_WINDOW_DAYS = 28

# ------------------------------------------------------------------ features
# History features are built by data.add_history / runtime.personal_history:
#   base        personal usual level (Bayesian running mean of the person's fatigue, shrunk to the population)
#   today_dev   today's fatigue - base             prev_dev  yesterday's fatigue - base (0 if not reported)
#   log_n       log(number of reported days)       sd        personal day-to-day sd (shrunk)
# *_dev of other factors = today's value - the person's running mean of that factor (own baseline).
HISTORY = ['base', 'today_dev', 'prev_dev', 'log_n', 'sd']
SELF_REPORT = ['sleep_hours', 'sleep_hours_dev', 'steps_k', 'steps_k_dev']     # app log / phone pedometer
CALENDAR = ['weekend_tomorrow']
WEATHER = ['tom_t_max', 't_max_change', 'tom_humidity', 'pressure_change', 'tom_daylight_hours']
WEARABLE = [
    'sleep_rmssd_mean', 'sleep_hr_dip_pct', 'sleep_midpoint_dev_hours', 'bedtime_shift_hours',
    'wake_hr_mean', 'wake_rmssd_mean', 'wake_stress_mean', 'wake_lf_hf_median',
    'eda_mean', 'skin_temp_p95', 'walk_cadence_mean', 'longest_walk_min', 'longest_walk_cadence_change',
]
# Profile (static): what the app's profile screen would ask (docs: age, sex, MS type, EDSS).
CLINICAL = ['age', 'female', 'patient', 'progressive', 'edss']
# Deviations from the person's own running baseline (past days only), the causal version of the master
# table's engineered columns (runtime.DEV_FEATURES).
WEARABLE_DEV = ['steps_ratio', 'cadence_dev', 'sleep_rmssd_dev_pct', 'sleep_hr_dev', 'skin_temp_p95_dev',
                'wake_stress_dev', 'eda_dev_pct']
# Evening self-reported stress 0-10 (the app's daily log asks it). Only 12 people have it: has_stress
# tells the network when it is missing (a missing value is NOT "no stress").
STRESS = ['stress', 'stress_dev', 'has_stress']
FEATURE_SETS = {
    'history': HISTORY,                                                # fatigue reports only
    'history+weekday': HISTORY + CALENDAR,
    'history+weather': HISTORY + CALENDAR + WEATHER,
    'history+self': HISTORY + CALENDAR + SELF_REPORT,
    'history+clinical': HISTORY + CLINICAL,
    'history+stress': HISTORY + STRESS,
    'history+clinical+stress': HISTORY + CLINICAL + STRESS,
    'history+steps_ratio': HISTORY + ['steps_ratio'],
    'app': HISTORY + SELF_REPORT + CALENDAR + WEATHER,                 # what the app can collect
    'app+clinical+stress': HISTORY + SELF_REPORT + CALENDAR + WEATHER + CLINICAL + STRESS,
    'wearable': HISTORY + SELF_REPORT + CALENDAR + WEATHER + WEARABLE,  # + an Everion-like wristband
    'wearable_dev': HISTORY + SELF_REPORT + CALENDAR + WEATHER + WEARABLE_DEV,
    'all': HISTORY + SELF_REPORT + CALENDAR + WEATHER + WEARABLE + WEARABLE_DEV + CLINICAL + STRESS,
}
# Groups for the explanations shown to the patient (keys for translations.py)
FEATURE_GROUPS = {
    'usual_level': ['base', 'log_n', 'sd'],
    'fatigue_today': ['today_dev', 'prev_dev'],
    'sleep': ['sleep_hours', 'sleep_hours_dev', 'sleep_rmssd_mean', 'sleep_hr_dip_pct',
              'sleep_midpoint_dev_hours', 'bedtime_shift_hours', 'sleep_rmssd_dev_pct', 'sleep_hr_dev'],
    'activity': ['steps_k', 'steps_k_dev', 'steps_ratio', 'walk_cadence_mean', 'cadence_dev', 'longest_walk_min',
                 'longest_walk_cadence_change'],
    'heat': ['tom_t_max', 't_max_change', 'tom_humidity', 'skin_temp_p95', 'skin_temp_p95_dev'],
    'pressure': ['pressure_change'],
    'daylight': ['tom_daylight_hours'],
    'weekday': ['weekend_tomorrow'],
    'stress': ['stress', 'stress_dev', 'has_stress'],
    'stress_body': ['wake_hr_mean', 'wake_rmssd_mean', 'wake_stress_mean', 'wake_lf_hf_median', 'eda_mean',
                    'wake_stress_dev', 'eda_dev_pct'],
    'profile': ['age', 'female', 'patient', 'progressive', 'edss'],
}

# Personal sensitivities learned by the PersonalAdapter (people react differently: see the analysis), on
# what the app actually collects. Values are centred on the person's own baseline or on a fixed reference,
# so 0 = 'a normal day'; a factor the app does not have (e.g. steps without a pedometer) stays 0 and
# changes nothing. The keys are also the reason keys of the home card (translations 'pred_reason_<key>_up').
DYNAMIC = {
    'heat': ('tom_t_max', 20.0, 5.0),            # (feature, centre, unit): +1 = 5 °C above 20 °C
    'sleep': ('sleep_hours_dev', 0.0, 1.0),      # +1 = one hour more than usual
    'activity': ('activity_dev', 0.0, 1.0),      # daily log 0..3: +1 = one level more than usual
    'steps': ('steps_k_dev', 0.0, 3.0),          # phone pedometer, if added: +1 = 3000 steps more than usual
    'stress': ('stress_dev', 0.0, 2.0),          # daily log 0..10: +1 = 2 points more stress than usual
    'weekend': ('weekend_tomorrow', 0.0, 1.0),
}
DYNAMIC_PRIOR_SD = 0.1       # prior sd of a personal sensitivity (points per unit): best on real data, see daily_comparison.md

# ------------------------------------------------------------------ model and training
MODEL = {'hidden': [16], 'activation': 'tanh', 'dropout': 0.1, 'input_dropout': 0.0}
TRAIN = {
    'lr': 3e-3, 'weight_decay': 1e-2, 'max_epochs': 2000, 'patience': 150,
    'val_fraction': 0.2,          # people held out for early stopping, in each ensemble member
    'ensemble': 5, 'seed': 0,
    'train_on_controls': True,    # controls teach the day-to-day dynamics too; metrics are on patients
}
CV = {'folds': 5, 'repeats': 3}
# The configuration exported for the app (chosen with ml/reports/daily_comparison.md)
FINAL = {'kind': 'nn', 'features': 'history'}

ALERTS = {
    'moderate_probability': 0.2,  # P(high fatigue) shown as 'moderate risk' from here (display level)
    'high_probability': 0.5,      # P(high fatigue tomorrow) -> 'fatigue_high_risk' (display: 'high risk')
    'worse_probability': 0.5,     # P(worse than usual)       -> 'fatigue_worse_than_usual'
    'heat_rise_c': 6.0, 'heat_max_c': 30.0,
    'min_days': 3,                # fewer reported days -> 'prediction_generic' (still learning the person)
}
