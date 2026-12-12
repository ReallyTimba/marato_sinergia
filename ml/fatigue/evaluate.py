"""Reference models and metrics.

The network must always be compared with something simpler: with ~80 people a regularised linear
model is often as good, and then it is the honest choice. Both references have the same
predict(df) -> (mu, s) interface as the network, so the same metrics are used for all.
"""
import numpy as np
from sklearn.linear_model import RidgeCV
from sklearn.metrics import brier_score_loss, roc_auc_score

from ml.fatigue import config as C
from ml.fatigue.data import Scaler

LOGISTIC_K = np.sqrt(3) / np.pi     # logistic spread s = standard deviation * sqrt(3) / pi


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def probabilities(mu, s):
    """P(score >= cut) for every scale and level. mu (n, 3), s (3,) or (n, 3).
    Scores are integers, so 'score >= cut' is taken as 'continuous score > cut - 0.5'."""
    s = np.broadcast_to(s, mu.shape)
    out = {}
    for j, scale in enumerate(['cognitive', 'motor', 'total']):
        out[scale] = {lvl: sigmoid((mu[:, j] - (C.CUTOFFS[scale][lvl] - 0.5)) / s[:, j]) for lvl in C.LEVELS}
    return out


def y_with_total(df):
    y = df[list(C.SUBSCALES.values())].to_numpy(dtype=np.float64)
    return np.column_stack([y, y.sum(axis=1)])


class MeanModel:
    """Predicts the mean of the train data for everybody. Anything useful must beat this."""

    @classmethod
    def fit(cls, df, features=None, **_):
        self = cls()
        y = y_with_total(df)
        self.mu, self.s = y.mean(axis=0), y.std(axis=0) * LOGISTIC_K
        return self

    def predict(self, df):
        return np.tile(self.mu, (len(df), 1)), self.s


class RidgeModel:
    """Linear regression with L2 penalty (strength chosen by internal CV) on the same scaled features."""

    @classmethod
    def fit(cls, df, features, train_on_controls=True, **_):
        self = cls()
        if not train_on_controls:
            df = df[df['es_pacient'] == 1]
        self.scaler = Scaler(features).fit(df)
        X, y = self.scaler.transform(df), y_with_total(df)[:, :2]
        self.ridge = RidgeCV(alphas=np.logspace(-2, 3, 30)).fit(X, y)
        mu, _ = self.predict(df)
        self.s = (y_with_total(df) - mu).std(axis=0) * LOGISTIC_K
        return self

    def predict(self, df):
        sub = self.ridge.predict(self.scaler.transform(df))
        sub = np.clip(sub, *C.SCALE_RANGE['cognitive'])
        return np.column_stack([sub, sub.sum(axis=1)]), getattr(self, 's', None)


def metrics(df, mu, s):
    """Metrics on the rows of df. MAE in score points; AUC and Brier for MAIN_EVENT (total >= moderate)."""
    y = y_with_total(df)
    scale, level = C.MAIN_EVENT
    j = ['cognitive', 'motor', 'total'].index(scale)
    event = (y[:, j] >= C.CUTOFFS[scale][level]).astype(int)
    p = probabilities(mu, s)[scale][level]
    out = {f'mae_{k}': float(np.abs(y[:, i] - mu[:, i]).mean()) for i, k in enumerate(['cognitive', 'motor', 'total'])}
    out['auc'] = float(roc_auc_score(event, p)) if 0 < event.sum() < len(event) else float('nan')
    out['brier'] = float(brier_score_loss(event, p))
    # Brier of always answering the base rate: the probability is only useful if it beats this
    out['brier_base'] = float(brier_score_loss(event, np.full(len(event), event.mean())))
    return out
