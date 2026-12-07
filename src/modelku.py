"""Model perkiraan: pembanding, SARIMAX, LightGBM quantile, LightGBM + conformal.

Fungsi menerima daftar kolom fitur (`cols`) sehingga bisa dipakai untuk uji tiap fitur.
"""
import warnings
import numpy as np
import pandas as pd
import lightgbm as lgb
from statsmodels.tsa.statespace.sarimax import SARIMAX
from fitur import KOLOM_CUACA, KOLOM_DASAR

ALPHA = 0.20                        # rentang 80%: kuantil 10% dan 90%
PARAM = dict(n_estimators=300, learning_rate=0.03, num_leaves=8, min_child_samples=8,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=42, verbose=-1)
SEMUA = KOLOM_DASAR + KOLOM_CUACA
DASAR = list(KOLOM_DASAR)


def kuantil(alpha):
    return (alpha / 2, 0.5, 1 - alpha / 2)


def _kembali(z):                    # balik dari log1p, tidak boleh negatif
    return np.clip(np.expm1(z), 0, None)


def pembanding(uji):
    return {"naive_minggu_sama_tahun_lalu": (uji.y_musim_lalu.values, None, None),
            "naive_minggu_ini": (uji.y_minggu_ini.values, None, None)}


def sarimax(latih, uji, cols_luar, order=(1, 0, 1), alpha=ALPHA):
    """Perkiraan 1 langkah (hanya sah untuk h=1). cols_luar = peubah luar tambahan selain musim."""
    ex = ["musim_sin", "musim_cos"] + list(cols_luar)
    mu, sd = latih[ex].mean(), latih[ex].std().replace(0, 1)
    X = lambda t: ((t[ex] - mu) / sd).values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = SARIMAX(latih.z.values, exog=X(latih), order=order, trend="c",
                    enforce_stationarity=False, enforce_invertibility=False).fit(disp=False, maxiter=200)
        hasil = m.apply(np.r_[latih.z.values, uji.z.values], exog=np.vstack([X(latih), X(uji)]), refit=False)
        p = hasil.get_prediction(start=len(latih))
        mean, ci = p.predicted_mean, p.conf_int(alpha=alpha)
    return _kembali(mean), _kembali(ci[:, 0]), _kembali(ci[:, 1])


def aic_sarimax(latih, cols_luar, order):
    ex = ["musim_sin", "musim_cos"] + list(cols_luar)
    X = ((latih[ex] - latih[ex].mean()) / latih[ex].std().replace(0, 1)).values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return SARIMAX(latih.z.values, exog=X, order=order, trend="c", enforce_stationarity=False,
                       enforce_invertibility=False).fit(disp=False, maxiter=200).aic


def lgbm_quantile(latih, uji, cols, param=PARAM, alpha=ALPHA):
    out = []
    for q in kuantil(alpha):
        m = lgb.LGBMRegressor(objective="quantile", alpha=q, **param).fit(latih[cols], latih.z)
        out.append(m.predict(uji[cols]))
    out = np.sort(np.vstack(out), axis=0)               # cegah kuantil bersilangan
    return _kembali(out[1]), _kembali(out[0]), _kembali(out[2])


def lgbm_conformal(latih, uji, cols, param=PARAM, alpha=ALPHA, n_kalibrasi=52):
    """Split conformal: 52 minggu terakhir data latih dipakai menakar kesalahan."""
    inti, kal = latih.iloc[:-n_kalibrasi], latih.iloc[-n_kalibrasi:]
    m = lgb.LGBMRegressor(objective="regression", **param).fit(inti[cols], inti.z)
    sisa = np.abs(kal.z.values - m.predict(kal[cols]))
    n = len(sisa)
    q = np.quantile(sisa, min(1.0, np.ceil((n + 1) * (1 - alpha)) / n), method="higher")
    mu = m.predict(uji[cols])
    return _kembali(mu), _kembali(mu - q), _kembali(mu + q)


MODEL = {
    "SARIMAX_cuaca": lambda a, b: sarimax(a, b, KOLOM_CUACA),
    "SARIMAX_tanpa_cuaca": lambda a, b: sarimax(a, b, []),
    "LGBM_quantile_cuaca": lambda a, b: lgbm_quantile(a, b, SEMUA),
    "LGBM_quantile_tanpa_cuaca": lambda a, b: lgbm_quantile(a, b, DASAR),
    "LGBM_conformal_cuaca": lambda a, b: lgbm_conformal(a, b, SEMUA),
    "LGBM_conformal_tanpa_cuaca": lambda a, b: lgbm_conformal(a, b, DASAR),
}
