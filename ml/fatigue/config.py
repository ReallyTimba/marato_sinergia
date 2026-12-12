"""Everything that defines the fatigue model: paths, targets, cut-offs, feature sets, hyperparameters.

Change things here, not in the code. Column names are the ones of data/dades_nn_sense_escalar.csv
(see data/preparacio_dades_nn.md for how each one was built).
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_FILE = os.path.join(ROOT, 'data', 'dades_nn_sense_escalar.csv')   # unscaled: we scale with the train split only
ARTIFACTS_DIR = os.path.join(ROOT, 'ml', 'artifacts')                  # exported models (tracked in git)
REPORTS_DIR = os.path.join(ROOT, 'ml', 'reports')                      # metrics and plots

ID_COL = 'ID'
DATE_COL = 'data_visita'

# ------------------------------------------------------------------ targets
# FSMC = Fatigue Scale for Motor and Cognitive functions. total = cognitive + motor.
# The network predicts the two subscales (10..50 each); the total is their sum (20..100).
SUBSCALES = {'cognitive': 'FSMC_cognitive', 'motor': 'FSMC_motoric'}
TOTAL = ('total', 'FSMC_gesamt')
SCALE_RANGE = {'cognitive': (10, 50), 'motor': (10, 50), 'total': (20, 100)}

# Severity cut-offs (Penner et al. 2009, the published FSMC thresholds): a score >= value means that level.
# Total uses the same cuts as FSMC_nivell in the dataset (<=42 none, 43-52 mild, 53-62 moderate, >=63 severe).
# To confirm with the clinical team.
CUTOFFS = {
    'total':     {'mild': 43, 'moderate': 53, 'severe': 63},
    'cognitive': {'mild': 22, 'moderate': 28, 'severe': 34},
    'motor':     {'mild': 22, 'moderate': 27, 'severe': 32},
}
LEVELS = ('mild', 'moderate', 'severe')
MAIN_EVENT = ('total', 'moderate')   # the event used for AUC / Brier in the reports

# ------------------------------------------------------------------ features
# 'app':    what a patient can give in the app (profile, diagnosis, EDSS from the last report, treatment, season).
# 'clinic': + what only the clinic measures (functional systems, MSSS, hand grip, 9-hole peg test...).
# 'all':    + fs_cerebral, which contains a fatigue item of the EDSS: partly the target itself (leakage).
#           Only to measure how much it inflates the results, never to export.
# Left out on purpose: study_visit / dies_des_primera_visita (study design, not the patient),
# querum (meaning unknown, may be a centre -> bias), constant columns.
APP_FEATURES = [
    'edat', 'dona', 'es_pacient',
    'anys_des_EM', 'anys_des_ED', 'retard_diagnostic', 'edss_visita',
    'ms_rrms', 'ms_spms', 'ms_ppms', 'ms_encephalitis', 'progressiva',
    'dmt_anticd20', 'dmt_natalizumab', 'dmt_s1p', 'dmt_fumarat', 'dmt_ahsct', 'dmt_altres', 'dmt_qualsevol',
    'med_antidepressiu', 'med_suplement', 'med_cardiovascular', 'med_altres', 'med_influeix_hrv',
    'n_medicaments_actius',
    'mes_sin', 'mes_cos',
    'dades_clinics_imputades', 'dates_imputades', 'edss_visita_imputat',
]
CLINIC_EXTRA = [
    'edss_demo', 'edss_examen', 'orig_MSSS', 'updated_MSSS', 'ARMSS',
    'fs_visual', 'fs_brainstem', 'fs_pyramidal', 'fs_cerebellar', 'fs_sensitivity', 'fs_bladder', 'fs_ambulation',
    'fs_disponible',
    'activa_clinica', 'activa_radiologica', 'inf_act_6m', 'inf_act_12m',
    'nhpt_dominant_log', 'nhpt_no_dominant_log',
    'hg_mitjana', 'hg_inici', 'hg_final', 'hg_decaiment', 'hg_pendent',
    'esquerra', 'te_dispositiu', 'tests_motors_imputats',
]
LEAKY_EXTRA = ['fs_cerebral']

FEATURE_SETS = {
    'app': APP_FEATURES,
    'clinic': APP_FEATURES + CLINIC_EXTRA,
    'all': APP_FEATURES + CLINIC_EXTRA + LEAKY_EXTRA,
}

# Values the app always knows, used when a field is not given (instead of the 'typical patient'):
# every app user is a patient, and the imputation flags only describe gaps in the study dataset.
APP_DEFAULTS = {
    'es_pacient': 1,
    'dades_clinics_imputades': 0, 'dates_imputades': 0, 'edss_visita_imputat': 0, 'tests_motors_imputats': 0,
}

# Columns that are standardised (z-score with the train split). The rest are 0/1 or already in [-1, 1].
CONTINUOUS = {
    'edat', 'anys_des_EM', 'anys_des_ED', 'retard_diagnostic', 'edss_demo', 'orig_MSSS', 'updated_MSSS',
    'ARMSS', 'edss_visita', 'fs_visual', 'fs_brainstem', 'fs_pyramidal', 'fs_cerebellar', 'fs_sensitivity',
    'fs_bladder', 'fs_cerebral', 'fs_ambulation', 'edss_examen', 'nhpt_dominant_log', 'nhpt_no_dominant_log',
    'hg_mitjana', 'hg_inici', 'hg_final', 'hg_decaiment', 'hg_pendent', 'n_medicaments_actius',
}

# Explanations are given per group of related columns, in words a patient understands.
# Columns not listed here are explained one by one with their own name.
FEATURE_GROUPS = {
    'age': ['edat'],
    'sex': ['dona'],
    'ms_course': ['ms_rrms', 'ms_spms', 'ms_ppms', 'ms_encephalitis', 'progressiva', 'es_pacient'],
    'disease_duration': ['anys_des_EM', 'anys_des_ED', 'retard_diagnostic'],
    'disability_edss': ['edss_visita', 'edss_demo', 'edss_examen'],
    'severity_scores': ['orig_MSSS', 'updated_MSSS', 'ARMSS'],
    'ms_treatment': ['dmt_anticd20', 'dmt_natalizumab', 'dmt_s1p', 'dmt_fumarat', 'dmt_ahsct', 'dmt_altres',
                     'dmt_qualsevol'],
    'other_medication': ['med_antidepressiu', 'med_suplement', 'med_cardiovascular', 'med_altres',
                         'med_influeix_hrv', 'n_medicaments_actius'],
    'season': ['mes_sin', 'mes_cos'],
    'vision_brainstem': ['fs_visual', 'fs_brainstem'],
    'strength_coordination': ['fs_pyramidal', 'fs_cerebellar', 'fs_ambulation'],
    'sensitivity': ['fs_sensitivity'],
    'bladder': ['fs_bladder'],
    'cerebral_fs': ['fs_cerebral'],
    'recent_activity': ['activa_clinica', 'activa_radiologica', 'inf_act_6m', 'inf_act_12m'],
    'hand_dexterity': ['nhpt_dominant_log', 'nhpt_no_dominant_log', 'esquerra'],
    'hand_grip': ['hg_mitjana', 'hg_inici', 'hg_final', 'hg_decaiment', 'hg_pendent'],
    'data_quality': ['dades_clinics_imputades', 'dates_imputades', 'edss_visita_imputat', 'fs_disponible',
                     'tests_motors_imputats', 'te_dispositiu'],
}

# ------------------------------------------------------------------ network and training
MODEL = {
    'hidden': [32, 16],        # sizes of the hidden layers
    'activation': 'tanh',      # 'relu' | 'tanh' | 'gelu' (chosen with ml/compare.py, see the report)
    'dropout': 0.2,
    'input_dropout': 0.1,      # hides random input values while training: the net can't rely on a single column
}
TRAIN = {
    'lr': 3e-3,
    'weight_decay': 1e-3,      # L2 on the weights (AdamW)
    'max_epochs': 1500,
    'patience': 150,           # early stopping on the validation loss
    'val_fraction': 0.2,       # share of PEOPLE (not rows) kept apart for early stopping
    'ensemble': 5,             # networks with different seeds, averaged: more stable with so little data
    'seed': 0,
    'train_on_controls': True, # controls (people without MS) teach the low end of the scale; metrics use patients only
}
CV = {'folds': 5, 'repeats': 3}   # cross-validation grouped by person

# ------------------------------------------------------------------ personal adaptation
# Each person gets a personal offset (and, once we have daily data, personal sensitivities to
# DYNAMIC_FEATURES such as heat or sleep). The prior keeps it at 0 (= population model) until the
# person's own data says otherwise. Prior widths are estimated by train.py from cross-validated
# residuals (between-person vs within-person variance) and stored in the exported model.
DYNAMIC_FEATURES = []          # e.g. ['t_max_change', 'sleep_hours', 'stress'] when we have daily data
DYNAMIC_PRIOR_SD = 2.0         # prior SD (points per standardised unit) of each personal sensitivity

# ------------------------------------------------------------------ alerts (rules, not learned)
# Thresholds are a first proposal: TO BE VALIDATED by the clinical team before showing them to patients.
ALERTS = {
    'severe_probability': 0.5,     # P(total fatigue >= severe) that triggers 'fatigue_severe_risk'
    'moderate_probability': 0.6,   # P(total fatigue >= moderate) that triggers 'fatigue_moderate_risk'
    'heat_rise_c': 6.0,            # rise of max temperature from today to tomorrow (°C) -> 'heat_warning'
    'heat_max_c': 30.0,            # max temperature tomorrow (°C) -> 'heat_warning'
    'max_missing': 10,             # more missing inputs than this -> 'prediction_generic'
}

# Readable names of FEATURE_GROUPS for the reports (the app will use translations.py with the same keys)
GROUP_LABELS = {
    'age': 'age', 'sex': 'sex', 'ms_course': 'type of MS', 'disease_duration': 'years with MS',
    'disability_edss': 'disability (EDSS)', 'severity_scores': 'severity scores (MSSS/ARMSS)',
    'ms_treatment': 'MS treatment', 'other_medication': 'other medication', 'season': 'season',
    'vision_brainstem': 'vision / brainstem', 'strength_coordination': 'strength, coordination, walking',
    'sensitivity': 'sensitivity', 'bladder': 'bladder', 'cerebral_fs': 'cerebral functions (EDSS)',
    'recent_activity': 'recent disease activity', 'hand_dexterity': 'hand dexterity',
    'hand_grip': 'hand grip strength', 'data_quality': 'missing clinical data',
}
