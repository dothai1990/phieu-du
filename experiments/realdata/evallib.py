"""Metrics + calibration helpers shared by round-2 scripts."""
import numpy as np

FH = 3.3


def floors(h):
    return np.maximum(1, np.round((np.asarray(h, float) - 0.6) / FH))


def metrics(pred, truth):
    p = np.asarray(pred, float); t = np.asarray(truth, float)
    if len(p) == 0:
        return {"n": 0}
    d = p - t
    fp, ft = floors(p), floors(t)
    return {"n": int(len(p)), "MAE_m": round(float(np.abs(d).mean()), 2), "bias_m": round(float(d.mean()), 2),
            "RMSE_m": round(float(np.sqrt((d ** 2).mean())), 2), "MAE_fl": round(float(np.abs(fp - ft).mean()), 2),
            "in1": round(float((np.abs(fp - ft) <= 1).mean() * 100)), "in0": round(float((fp == ft).mean() * 100))}


def fit_lin(x, y, robust=True):
    """y = a + b x ; least absolute deviation via IRLS if robust."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    A = np.c_[np.ones_like(x), x]
    w = np.ones_like(x)
    for _ in range(30 if robust else 1):
        W = np.sqrt(w)[:, None]
        coef = np.linalg.lstsq(A * W, y * W[:, 0], rcond=None)[0]
        r = np.abs(y - A @ coef)
        w = 1 / np.maximum(r, 0.5)
    return float(coef[0]), float(coef[1])


def clsof(area):
    return "small" if area < 150 else "mid" if area < 600 else "large"
