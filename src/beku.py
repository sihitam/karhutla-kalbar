"""Alat bersama untuk model beku: melatih sekali (07) dan memakai tanpa melatih ulang (08)."""
import hashlib
import warnings
import numpy as np
import pandas as pd
import lightgbm as lgb
from statsmodels.tsa.statespace.sarimax import SARIMAX
import fitur, modelku

CUACA_MENTAH = ["hujan_mm", "nino34", "iod_dmi"]
MUSIM = ["musim_sin", "musim_cos"]


def sha256(path):
    """sha256 isi berkas setelah akhir baris disamakan ke LF (git autocrlf dapat mengubahnya)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def bangun_boleh_kosong(d):
    """Sama dengan fitur.bangun, tetapi baris dengan cuaca kosong dipertahankan (fiturnya NaN, tidak diisi)."""
    f = fitur.bangun(d.assign(**{c: d[c].fillna(0.0) for c in CUACA_MENTAH}))
    tanda = fitur.bangun(d.assign(**{c: d[c].isna().astype(float) for c in CUACA_MENTAH}))
    assert f.minggu_target.equals(tanda.minggu_target)
    for c in fitur.KOLOM_CUACA:
        f[c] = f[c].where(tanda[c] < 1e-9)
    return f


# ---------- SARIMAX ----------
def _sarimax(z, X, order):
    return SARIMAX(z, exog=X, order=tuple(order), trend="c", enforce_stationarity=False, enforce_invertibility=False)


def latih_sarimax(latih, cols_luar, order=(1, 0, 1)):
    """Pelatihan identik dengan modelku.sarimax, hasilnya disimpan sebagai angka."""
    ex = MUSIM + list(cols_luar)
    mu, sd = latih[ex].mean(), latih[ex].std().replace(0, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = _sarimax(latih.z.values, ((latih[ex] - mu) / sd).values, order).fit(disp=False, maxiter=200)
    return {"order": list(order), "fitur": ex, "rata": mu.tolist(), "sb": sd.tolist(),
            "nama_koefisien": list(m.model.param_names), "koefisien": [float(v) for v in m.params],
            "konvergen": bool(m.mle_retvals["converged"]), "aic": float(m.aic)}


def pakai_sarimax(s, semua, n_latih, alpha):
    """Perkiraan 1 langkah untuk baris setelah n_latih dengan koefisien beku. Baris berfitur kosong diperlakukan
    sebagai pengamatan hilang (z = NaN), sehingga tidak ada nilai cuaca yang dikarang; perkiraannya NaN."""
    X = (semua[s["fitur"]] - np.array(s["rata"])) / np.array(s["sb"])
    kosong = X.isna().any(axis=1).values
    z = np.where(kosong, np.nan, semua.z.values)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p = _sarimax(z, X.fillna(0.0).values, s["order"]).filter(np.array(s["koefisien"])).get_prediction(start=n_latih)
        ci = p.conf_int(alpha=alpha)
    out = np.vstack([modelku._kembali(p.predicted_mean), modelku._kembali(ci[:, 0]), modelku._kembali(ci[:, 1])])
    out[:, kosong[n_latih:]] = np.nan
    return out


# ---------- LightGBM conformal ----------
def latih_conformal(latih, cols, param, alpha, n_kalibrasi=52):
    """Pelatihan identik dengan modelku.lgbm_conformal. Kembalikan (teks model, lebar q pada skala log)."""
    inti, kal = latih.iloc[:-n_kalibrasi], latih.iloc[-n_kalibrasi:]
    m = lgb.LGBMRegressor(objective="regression", **param).fit(inti[cols], inti.z)
    sisa, n = np.abs(kal.z.values - m.predict(kal[cols])), n_kalibrasi
    q = np.quantile(sisa, min(1.0, np.ceil((n + 1) * (1 - alpha)) / n), method="higher")
    return m.booster_.model_to_string(), float(q)


def pakai_conformal(teks, q, cols, uji):
    mu = lgb.Booster(model_str=teks).predict(uji[cols].values)
    out = np.vstack([modelku._kembali(mu), modelku._kembali(mu - q), modelku._kembali(mu + q)])
    out[:, uji[cols].isna().any(axis=1).values] = np.nan
    return out


def tingkat(nilai, p75, p90):
    return np.select([np.asarray(nilai) <= p75, np.asarray(nilai) <= p90], ["Rendah", "Sedang"], "Tinggi")
