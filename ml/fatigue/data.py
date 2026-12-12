"""Loading the dataset, scaling with the train split only, and splits grouped by person.

Rows are visits; one person can have several. Every split here is by PERSON, otherwise the
same person ends up in train and test and the metrics look much better than they are.
"""
import numpy as np
import pandas as pd

from ml.fatigue import config as C

TARGET_COLS = [*C.SUBSCALES.values(), C.TOTAL[1]]


def load(path=C.DATA_FILE):
    df = pd.read_csv(path, parse_dates=[C.DATE_COL])
    missing = [c for cols in C.FEATURE_SETS.values() for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f'Columns in config.py but not in {path}: {sorted(set(missing))}')
    return df.sort_values([C.ID_COL, C.DATE_COL]).reset_index(drop=True)


def targets(df):
    """(n, 2) array: cognitive, motor. The total is their sum."""
    return df[list(C.SUBSCALES.values())].to_numpy(dtype=np.float32)


class Scaler:
    """z-score for the continuous columns, fitted on the train rows only. Binary columns are left as they are.
    Stored in the exported model, so the app scales new data exactly like the training data."""

    def __init__(self, features):
        self.features = list(features)
        self.mean = np.zeros(len(self.features), dtype=np.float32)
        self.std = np.ones(len(self.features), dtype=np.float32)

    def fit(self, df):
        for i, f in enumerate(self.features):
            if f in C.CONTINUOUS:
                self.mean[i] = df[f].mean()
                self.std[i] = df[f].std(ddof=0) or 1.0
        return self

    def transform(self, df):
        return ((df[self.features].to_numpy(dtype=np.float32) - self.mean) / self.std).astype(np.float32)

    def to_dict(self):
        return {'features': self.features, 'mean': self.mean.tolist(), 'std': self.std.tolist()}


def group_folds(ids, folds, seed):
    """K folds over the unique people. Returns a list of (train_idx, test_idx) over the rows."""
    ids = np.asarray(ids)
    people = np.unique(ids)
    rng = np.random.default_rng(seed)
    rng.shuffle(people)
    out = []
    for chunk in np.array_split(people, folds):
        test = np.isin(ids, chunk)
        out.append((np.where(~test)[0], np.where(test)[0]))
    return out


def group_holdout(ids, fraction, seed):
    """(train_idx, val_idx) with `fraction` of the people in val. Used for early stopping."""
    ids = np.asarray(ids)
    people = np.unique(ids)
    rng = np.random.default_rng(seed)
    val_people = rng.choice(people, size=max(1, round(len(people) * fraction)), replace=False)
    val = np.isin(ids, val_people)
    return np.where(~val)[0], np.where(val)[0]
