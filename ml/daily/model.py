"""Population network for tomorrow's fatigue (PyTorch, training only; the app runs runtime.py with numpy).

Same building blocks as ml/fatigue/model.py (Linear + activation layers grown from data/sinlearn.py,
dropout, AdamW, early stopping on held-out PEOPLE, ensemble of seeds), adapted to daily data:

  expected = 1 + 9 * sigmoid( logit(personal base) + correction(x) )
  spread   = exp( log_spread(x) )

- The personal base (Bayesian running mean of the person's own reports) is the starting point: it is
  by far the strongest predictor (see ml/reports/daily_analysis.md). The network only learns how far
  tomorrow moves away from it, so with no signal it falls back to the person's usual level, not to the
  population mean. The sigmoid keeps every prediction inside the scale.
- The second output is the spread of the logistic distribution of tomorrow's value (per row: people with
  irregular fatigue get wider distributions). P(event) = sigmoid((expected - cut) / spread).
- Loss: logistic negative log-likelihood (fits the expected value and the spread together).
- After training, the spread is recalibrated on the early-stopping people (one factor per member,
  folded into the exported bias), because on the training rows it is always too optimistic.
"""
import copy

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ml.daily import config as C
from ml.daily.data import group_holdout

ACTIVATIONS = {'relu': nn.ReLU, 'tanh': nn.Tanh, 'gelu': nn.GELU}
CLIP = 5.0                 # scaled inputs are clipped to +-5 sd (heavy tails: EDA, steps...)
LO, HI = C.SCALE


class Preprocessor:
    """Missing values -> reference value; z-score with the train rows; clip to +-CLIP.
    `reference` is a 'normal day': 0 for deviations and changes, weekday, train mean for the rest."""

    ZERO_REFERENCE = {'today_dev', 'prev_dev', 'sleep_hours_dev', 'steps_k_dev', 't_max_change',
                      'pressure_change', 'weekend_tomorrow', 'bedtime_shift_hours'}

    def __init__(self, features):
        self.features = list(features)

    def fit(self, rows):
        X = rows[self.features].to_numpy(dtype=float)
        self.reference = np.array([0.0 if f in self.ZERO_REFERENCE else np.nanmean(X[:, j])
                                   for j, f in enumerate(self.features)])
        X = np.where(np.isnan(X), self.reference, X)
        self.mean = X.mean(axis=0)
        self.std = X.std(axis=0)
        self.std[self.std < 1e-9] = 1.0
        return self

    def raw(self, rows):
        X = rows[self.features].to_numpy(dtype=float)
        return np.where(np.isnan(X), self.reference, X)

    def transform(self, rows):
        return np.clip((self.raw(rows) - self.mean) / self.std, -CLIP, CLIP).astype(np.float32)

    def to_dict(self):
        return {'features': self.features, 'mean': self.mean.tolist(), 'std': self.std.tolist(),
                'reference': dict(zip(self.features, self.reference.tolist())), 'clip': CLIP}


class DailyNet(nn.Module):

    def __init__(self, n_inputs, hidden=(16,), activation='tanh', dropout=0.1, input_dropout=0.0):
        super().__init__()
        layers = [nn.Dropout(input_dropout)] if input_dropout else []
        size = n_inputs
        for h in hidden:
            layers += [nn.Linear(size, h), ACTIVATIONS[activation](), nn.Dropout(dropout)]
            size = h
        self.body = nn.Sequential(*layers)
        self.out = nn.Linear(size, 2)            # [correction in logit space, log spread]
        nn.init.zeros_(self.out.weight)          # start = personal base, constant spread
        nn.init.zeros_(self.out.bias)

    def init_spread(self, s):
        with torch.no_grad():
            self.out.bias[1] = float(np.log(s))

    def forward(self, x, base):
        o = self.out(self.body(x))
        p0 = ((base - LO) / (HI - LO)).clamp(0.01, 0.99)
        mu = LO + (HI - LO) * torch.sigmoid(torch.logit(p0) + o[:, 0])
        return mu, o[:, 1].exp()


def logistic_nll(y, mu, s):
    z = (y - mu) / s
    return (z + 2 * F.softplus(-z) + torch.log(s)).mean()


def _tensors(X, base, y=None):
    out = [torch.as_tensor(X), torch.as_tensor(base, dtype=torch.float32)]
    if y is not None:
        out.append(torch.as_tensor(y, dtype=torch.float32))
    return out


def train_net(X_tr, b_tr, y_tr, X_val, b_val, y_val, seed, model_cfg=None, train_cfg=None):
    m, t = {**C.MODEL, **(model_cfg or {})}, {**C.TRAIN, **(train_cfg or {})}
    torch.manual_seed(seed)
    net = DailyNet(X_tr.shape[1], m['hidden'], m['activation'], m['dropout'], m['input_dropout'])
    net.init_spread(np.std(y_tr - b_tr) * np.sqrt(3) / np.pi)
    opt = torch.optim.AdamW(net.parameters(), lr=t['lr'], weight_decay=t['weight_decay'])
    X_tr, b_tr, y_tr = _tensors(X_tr, b_tr, y_tr)
    X_val, b_val, y_val = _tensors(X_val, b_val, y_val)
    history = {'train': [], 'val': []}
    best, best_state, best_epoch = float('inf'), None, 0
    for epoch in range(t['max_epochs']):
        net.train()
        loss = logistic_nll(y_tr, *net(X_tr, b_tr))
        opt.zero_grad()
        loss.backward()
        opt.step()
        net.eval()
        with torch.no_grad():
            val_loss = logistic_nll(y_val, *net(X_val, b_val)).item()
        history['train'].append(loss.item())
        history['val'].append(val_loss)
        if val_loss < best - 1e-5:
            best, best_state, best_epoch = val_loss, copy.deepcopy(net.state_dict()), epoch
        elif epoch - best_epoch > t['patience']:
            break
    net.load_state_dict(best_state)
    net.eval()
    # recalibrate the spread on the held-out people: s -> c * s, c by maximum likelihood (grid)
    with torch.no_grad():
        mu, s = net(X_val, b_val)
        grid = np.exp(np.linspace(-0.7, 0.7, 141))
        nll = [logistic_nll(y_val, mu, s * c).item() for c in grid]
        c = grid[int(np.argmin(nll))]
        net.out.bias[1] += float(np.log(c))
    history['best_epoch'] = best_epoch
    history['spread_factor'] = float(c)
    return net, history


class Ensemble:
    """Several DailyNets (different seeds and early-stopping people); averages expected value and spread."""

    def __init__(self, nets, prep, histories=None):
        self.nets, self.prep, self.histories = nets, prep, histories or []

    @classmethod
    def fit(cls, rows, features, seed=0, model_cfg=None, train_cfg=None):
        t = {**C.TRAIN, **(train_cfg or {})}
        if not t['train_on_controls']:
            rows = rows[rows['patient'] == 1]
        rows = rows.reset_index(drop=True)
        prep = Preprocessor(features).fit(rows)
        X = prep.transform(rows)
        b = rows['base'].to_numpy(np.float32)
        y = rows['target'].to_numpy(np.float32)
        nets, histories = [], []
        for k in range(t['ensemble']):
            s = seed * 1000 + k
            tr, val = group_holdout(rows[C.ID_COL].to_numpy(), t['val_fraction'], seed=s)
            net, hist = train_net(X[tr], b[tr], y[tr], X[val], b[val], y[val], seed=s,
                                  model_cfg=model_cfg, train_cfg=train_cfg)
            nets.append(net)
            histories.append(hist)
        return cls(nets, prep, histories)

    def predict(self, rows):
        """(expected, logistic spread), arrays (n,)."""
        X, b = _tensors(self.prep.transform(rows), rows['base'].to_numpy(np.float32))
        with torch.no_grad():
            outs = [net(X, b) for net in self.nets]
        mu = torch.stack([o[0] for o in outs]).mean(0).numpy()
        s = torch.stack([o[1] for o in outs]).mean(0).numpy()
        return mu, s

    def to_dict(self, model_cfg=None):
        m = {**C.MODEL, **(model_cfg or {})}
        members = []
        for net in self.nets:
            linears = [l for l in net.body if isinstance(l, nn.Linear)] + [net.out]
            members.append({'layers': [{'W': l.weight.detach().numpy().T.tolist(), 'b': l.bias.detach().numpy().tolist()}
                                       for l in linears]})
        p = self.prep.to_dict()
        return {'activation': m['activation'], 'features': p['features'],
                'scaler': {'mean': p['mean'], 'std': p['std'], 'clip': p['clip']},
                'reference': p['reference'], 'members': members}
