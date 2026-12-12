"""The population network (PyTorch, training only: the app runs the exported weights with numpy, see runtime.py).

Grown from the Net class in data/sinlearn.py: same Linear + activation layers, plus
  - configurable hidden sizes / activation (relu, tanh, gelu), dropout and input dropout,
  - two outputs (cognitive and motor fatigue) squeezed into the valid range with a sigmoid,
  - a learned uncertainty per scale, so the net gives probabilities and not just a number,
  - early stopping on people the net has not seen, and an ensemble of several seeds.

Why a score + uncertainty instead of one sigmoid per level:
  the dataset has the exact FSMC score, not only the level. Learning the score uses all that information
  (important with ~100 rows) and the probability of every level comes out of it, always consistent:
      P(score >= cut) = sigmoid((expected - cut) / s)
  where s is the learned spread. So the outputs are still sigmoids, as planned, and
  P(mild) >= P(moderate) >= P(severe) can never be violated.
"""
import copy
        
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ml.fatigue import config as C
from ml.fatigue.data import Scaler, group_holdout

ACTIVATIONS = {'relu': nn.ReLU, 'tanh': nn.Tanh, 'gelu': nn.GELU}
SUB_RANGES = [C.SCALE_RANGE[k] for k in C.SUBSCALES]          # [(10, 50), (10, 50)]


class FatigueNet(nn.Module):

    def __init__(self, n_inputs, hidden=(32, 16), activation='tanh', dropout=0.2, input_dropout=0.1):
        super().__init__()
        layers = [nn.Dropout(input_dropout)]
        size = n_inputs
        for h in hidden:
            layers += [nn.Linear(size, h), ACTIVATIONS[activation](), nn.Dropout(dropout)]
            size = h
        self.body = nn.Sequential(*layers)
        self.out = nn.Linear(size, len(SUB_RANGES))   # one output per subscale (before the sigmoid)

        lo, width = zip(*[(a, b - a) for a, b in SUB_RANGES])
        self.register_buffer('lo', torch.tensor(lo, dtype=torch.float32))
        self.register_buffer('width', torch.tensor(width, dtype=torch.float32))
        # logistic spread s for cognitive, motor and total (in score points), learned
        self.log_s = nn.Parameter(torch.log(torch.tensor([6.0, 6.0, 10.0])))

    def forward(self, x):
        """Expected score (n, 3): cognitive, motor, total."""
        sub = self.lo + self.width * torch.sigmoid(self.out(self.body(x)))
        return torch.cat([sub, sub.sum(dim=1, keepdim=True)], dim=1)

    def init_output(self, y_mean):
        """Start the output at the mean score of the train data: faster and more stable training."""
        p = (torch.as_tensor(y_mean, dtype=torch.float32) - self.lo) / self.width
        with torch.no_grad():
            self.out.bias.copy_(torch.logit(p.clamp(0.05, 0.95)))

    @property
    def s(self):
        return self.log_s.exp()


def logistic_nll(y, mu, s):
    """Negative log-likelihood of y under a logistic distribution (centre mu, spread s).
    Same family as the sigmoid used for the probabilities. y, mu: (n, 3); s: (3,)."""
    z = (y - mu) / s
    return (z + 2 * F.softplus(-z) + torch.log(s)).sum(dim=1).mean()


def _with_total(y):
    y = torch.as_tensor(y, dtype=torch.float32)
    return torch.cat([y, y.sum(dim=1, keepdim=True)], dim=1)


def train_net(X_tr, Y_tr, X_val, Y_val, seed, model_cfg=None, train_cfg=None):
    """Full-batch training with early stopping on (X_val, Y_val). Returns (net, history, best_epoch)."""
    m, t = {**C.MODEL, **(model_cfg or {})}, {**C.TRAIN, **(train_cfg or {})}
    torch.manual_seed(seed)
    net = FatigueNet(X_tr.shape[1], m['hidden'], m['activation'], m['dropout'], m['input_dropout'])
    net.init_output(Y_tr.mean(axis=0))
    opt = torch.optim.AdamW(net.parameters(), lr=t['lr'], weight_decay=t['weight_decay'])

    X_tr, X_val = torch.as_tensor(X_tr), torch.as_tensor(X_val)
    Y_tr, Y_val = _with_total(Y_tr), _with_total(Y_val)
    history = {'train': [], 'val': []}
    best, best_state, best_epoch = float('inf'), None, 0

    for epoch in range(t['max_epochs']):
        net.train()
        loss = logistic_nll(Y_tr, net(X_tr), net.s)
        opt.zero_grad()
        loss.backward()
        opt.step()

        net.eval()
        with torch.no_grad():
            val_loss = logistic_nll(Y_val, net(X_val), net.s).item()
        history['train'].append(loss.item())
        history['val'].append(val_loss)

        if val_loss < best - 1e-4:
            best, best_state, best_epoch = val_loss, copy.deepcopy(net.state_dict()), epoch
        elif epoch - best_epoch > t['patience']:
            break

    net.load_state_dict(best_state)
    net.eval()
    return net, history, best_epoch


class Ensemble:
    """Several FatigueNets trained with different seeds and different early-stopping people.
    Predictions are averaged. Also keeps the scaler, so it works on raw (unscaled) rows."""

    def __init__(self, nets, scaler, histories=None, s=None):
        self.nets = nets
        self.scaler = scaler
        self.histories = histories or []
        self.s = s     # spread measured on held-out people (honest); None -> the spread learned in training

    @classmethod
    def fit(cls, df, features, seed=0, model_cfg=None, train_cfg=None):
        t = {**C.TRAIN, **(train_cfg or {})}
        if not t['train_on_controls']:
            df = df[df['es_pacient'] == 1]
        df = df.reset_index(drop=True)
        scaler = Scaler(features).fit(df)
        X = scaler.transform(df)
        Y = df[list(C.SUBSCALES.values())].to_numpy(dtype=np.float32)

        nets, histories, val_res = [], [], []
        for k in range(t['ensemble']):
            s = seed * 1000 + k
            tr, val = group_holdout(df[C.ID_COL], t['val_fraction'], seed=s)
            net, hist, best_epoch = train_net(X[tr], Y[tr], X[val], Y[val], seed=s,
                                              model_cfg=model_cfg, train_cfg=train_cfg)
            hist['best_epoch'] = best_epoch
            nets.append(net)
            histories.append(hist)
            with torch.no_grad():
                val_res.append((_with_total(Y[val]) - net(torch.as_tensor(X[val]))).numpy())
        # The spread learned on the training rows is too optimistic (the net has seen them):
        # use the errors on the early-stopping people instead, converted to a logistic spread.
        s = np.concatenate(val_res).std(axis=0) * np.sqrt(3) / np.pi
        return cls(nets, scaler, histories, s)

    def predict(self, df):
        """(mu, s): expected scores (n, 3) [cognitive, motor, total] and spreads (3,)."""
        X = torch.as_tensor(self.scaler.transform(df))
        with torch.no_grad():
            mu = torch.stack([n(X) for n in self.nets]).mean(dim=0).numpy()
            s = self.s if self.s is not None else torch.stack([n.s for n in self.nets]).mean(dim=0).numpy()
        return mu, s

    def to_dict(self, model_cfg=None):
        """Plain lists, readable by runtime.py with numpy only (no torch on the phone)."""
        m = {**C.MODEL, **(model_cfg or {})}
        members = []
        for net in self.nets:
            linears = [l for l in net.body if isinstance(l, nn.Linear)] + [net.out]
            members.append({
                'layers': [{'W': l.weight.detach().numpy().T.tolist(), 'b': l.bias.detach().numpy().tolist()}
                           for l in linears],
                's': net.s.detach().numpy().tolist(),
            })
        return {'activation': m['activation'], 'scaler': self.scaler.to_dict(),
                'sub_ranges': SUB_RANGES, 'members': members}
