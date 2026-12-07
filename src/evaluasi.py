"""Ukuran penilaian."""
import numpy as np
import pandas as pd

ALPHA = 0.20


def pinball(y, q, tau):
    d = y - q
    return np.mean(np.maximum(tau * d, (tau - 1) * d))


def ukur(y, pred, lo=None, hi=None, alpha=ALPHA):
    y, pred = np.asarray(y, float), np.asarray(pred, float)
    r = {"n": len(y), "MAE": np.mean(np.abs(y - pred)), "RMSE": np.sqrt(np.mean((y - pred) ** 2))}
    if lo is not None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        r["coverage"] = np.mean((y >= lo) & (y <= hi))
        r["lebar_rata2"] = np.mean(hi - lo)
        r["pinball_10_90"] = 0.5 * (pinball(y, lo, alpha / 2) + pinball(y, hi, 1 - alpha / 2))
    return r


def tabel(pred, kelompok=None, alpha=ALPHA):
    """pred: kolom model, y, lo, hi, p (titik). kelompok: nama kolom untuk dikelompokkan."""
    baris = []
    for (m, *g), d in pred.groupby(["model"] + ([kelompok] if kelompok else [])):
        r = {"model": m, **({kelompok: g[0]} if kelompok else {})}
        has = d.lo.notna().all()
        r.update(ukur(d.y, d.p, d.lo if has else None, d.hi if has else None, alpha))
        baris.append(r)
    return pd.DataFrame(baris)
