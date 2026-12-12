# Fatigue model: comparison

Data: 128 visits of 83 people (107 visits of 69 patients). Grouped CV by person: 5 folds x 3 repeats, metrics on patients only.
Event for AUC/Brier: total fatigue >= moderate (FSMC >= 53). Lower MAE/Brier is better, higher AUC is better.

**Population** = profile only (a new user). **Personal** = patients with 2 visits; the 2nd visit is predicted after the PersonalAdapter has seen the 1st (repeat 1 of the CV).

| model | features | MAE total (points) | AUC | Brier (base rate) | personal MAE: model / adapter / last value | personal Brier: model / adapter |
|---|---|---|---|---|---|---|
| mean (reference) | app | 19.9 ± 0.7 | 0.349 ± 0.121 | 0.268 ± 0.017 (0.250) | 21.1 / 5.4 / 5.4 | 0.298 / 0.061 |
| ridge | app | 15.2 ± 0.3 | 0.734 ± 0.020 | 0.225 ± 0.012 (0.250) | 15.3 / 5.7 / 5.4 | 0.225 / 0.065 |
| ridge | clinic | 15.9 ± 0.5 | 0.694 ± 0.024 | 0.251 ± 0.018 (0.250) | 14.8 / 5.8 / 5.4 | 0.219 / 0.079 |
| ridge | all | 15.0 ± 0.5 | 0.705 ± 0.020 | 0.250 ± 0.011 (0.250) | 14.3 / 5.8 / 5.4 | 0.234 / 0.078 |
| nn tanh 32-16 | app | 15.5 ± 0.5 | 0.722 ± 0.029 | 0.224 ± 0.013 (0.250) | 15.3 / 5.8 / 5.4 | 0.226 / 0.068 |
| nn tanh 32-16 | clinic | 15.0 ± 0.3 | 0.718 ± 0.009 | 0.235 ± 0.003 (0.250) | 14.5 / 5.8 / 5.4 | 0.208 / 0.086 |
| nn tanh 32-16 | all | 14.8 ± 0.3 | 0.720 ± 0.003 | 0.238 ± 0.006 (0.250) | 14.3 / 5.6 / 5.4 | 0.209 / 0.085 |
| nn relu 32-16 | app | 15.9 ± 0.4 | 0.701 ± 0.028 | 0.233 ± 0.012 (0.250) | 15.4 / 5.8 / 5.4 | 0.232 / 0.068 |
| nn relu 32-16 | clinic | 15.0 ± 0.4 | 0.727 ± 0.013 | 0.227 ± 0.006 (0.250) | 14.2 / 5.8 / 5.4 | 0.198 / 0.083 |
| nn gelu 32-16 | app | 16.0 ± 0.4 | 0.697 ± 0.023 | 0.237 ± 0.012 (0.250) | 15.7 / 5.8 / 5.4 | 0.240 / 0.068 |
| nn gelu 32-16 | clinic | 15.0 ± 0.4 | 0.729 ± 0.015 | 0.225 ± 0.006 (0.250) | 14.1 / 5.8 / 5.4 | 0.200 / 0.086 |
| nn tanh 16 | app | 15.7 ± 0.4 | 0.713 ± 0.026 | 0.224 ± 0.010 (0.250) | 15.9 / 5.7 / 5.4 | 0.231 / 0.068 |
| nn tanh 16 | clinic | 14.8 ± 0.4 | 0.727 ± 0.010 | 0.227 ± 0.001 (0.250) | 14.1 / 5.8 / 5.4 | 0.204 / 0.093 |
| nn tanh 64-32 wd1e-2 | app | 15.3 ± 0.4 | 0.718 ± 0.025 | 0.224 ± 0.011 (0.250) | 14.9 / 5.8 / 5.4 | 0.218 / 0.067 |
| nn tanh 64-32 wd1e-2 | clinic | 14.9 ± 0.2 | 0.724 ± 0.006 | 0.230 ± 0.001 (0.250) | 14.0 / 5.6 / 5.4 | 0.205 / 0.087 |
| nn tanh 32-16 lr1e-3 | app | 15.6 ± 0.5 | 0.713 ± 0.029 | 0.224 ± 0.013 (0.250) | 15.5 / 5.8 / 5.4 | 0.227 / 0.069 |
| nn tanh 32-16 lr1e-3 | clinic | 14.9 ± 0.4 | 0.721 ± 0.009 | 0.230 ± 0.003 (0.250) | 14.4 / 5.7 / 5.4 | 0.203 / 0.087 |

*mean (reference)* gives (almost) the same number to everybody: its AUC has no meaning.
Brier in parentheses: always answering the base rate. A useful probability must be below it.
