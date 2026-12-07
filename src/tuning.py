"""Penyetelan parameter. Semua pilihan dibuat dari data LATIH saja (validasi di ujung periode latih).

- LightGBM quantile : latih pada inti, nilai pada 52 minggu terakhir (pinball loss rata-rata 3 kuantil, skala log).
- LightGBM conformal: model titik disetel pada 26 minggu tepat sebelum 52 minggu kalibrasi,
                      agar minggu kalibrasi tidak dipakai memilih parameter (menjaga jaminan conformal).
- SARIMAX           : orde (p,0,q) dipilih dengan AIC pada data latih.
"""
import itertools
import numpy as np
import lightgbm as lgb
import modelku
from evaluasi import pinball

GRID = [dict(num_leaves=nl, learning_rate=lr, n_estimators=n, min_child_samples=mc)
        for nl, (lr, n), mc in itertools.product([4, 8, 16], [(0.03, 300), (0.05, 150), (0.02, 600)], [5, 10, 20])]
ORDE = [(1, 0, 0), (1, 0, 1), (2, 0, 0), (2, 0, 1), (0, 0, 1)]


def _param(g):
    return {**modelku.PARAM, **g}


def pilih_quantile(latih, cols, alpha=modelku.ALPHA, n_val=52):
    inti, val = latih.iloc[:-n_val], latih.iloc[-n_val:]
    skor = []
    for g in GRID:
        tot = 0
        for q in modelku.kuantil(alpha):
            m = lgb.LGBMRegressor(objective="quantile", alpha=q, **_param(g)).fit(inti[cols], inti.z)
            tot += pinball(val.z.values, m.predict(val[cols]), q)
        skor.append(tot / 3)
    i = int(np.argmin(skor)); return _param(GRID[i]), GRID[i], skor[i]


def pilih_titik(latih, cols, n_kal=52, n_val=26):
    akhir = len(latih) - n_kal
    inti, val = latih.iloc[:akhir - n_val], latih.iloc[akhir - n_val:akhir]
    skor = []
    for g in GRID:
        m = lgb.LGBMRegressor(objective="regression", **_param(g)).fit(inti[cols], inti.z)
        skor.append(np.mean(np.abs(val.z.values - m.predict(val[cols]))))
    i = int(np.argmin(skor)); return _param(GRID[i]), GRID[i], skor[i]


def pilih_orde(latih, cols_luar):
    skor = [modelku.aic_sarimax(latih, cols_luar, o) for o in ORDE]
    i = int(np.argmin(skor)); return ORDE[i], skor[i]
