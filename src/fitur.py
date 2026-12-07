"""Fitur untuk perkiraan 1 minggu ke depan.

Satu baris = satu perkiraan: pada akhir minggu asal t, perkirakan titik panas minggu t+h.
Semua fitur hanya memakai informasi yang sudah diketahui pada minggu t.
Niño 3.4 dan IOD bulanan baru diketahui setelah bulannya selesai, maka diberi jeda 8 minggu.
"""
import numpy as np
import pandas as pd

JEDA_INDEKS = 8
KOLOM_CUACA = ["hujan_t", "hujan_rata4", "hujan_rata8", "nino_jeda8", "iod_jeda8"]
KOLOM_DASAR = ["z_t", "z_t1", "z_t2", "z_t3", "z_rata4", "musim_sin", "musim_cos"]


def muat(path):
    d = pd.read_csv(path, parse_dates=["minggu_mulai"])
    return d.sort_values("minggu_mulai").reset_index(drop=True)


def bangun(d, h=1):
    """Kembalikan DataFrame fitur+target untuk perkiraan h minggu ke depan (default 1).
    'minggu_target' = awal minggu yang diperkirakan."""
    z = np.log1p(d.titik_panas)
    f = pd.DataFrame(index=d.index)
    f["z_t"], f["z_t1"], f["z_t2"], f["z_t3"] = z, z.shift(1), z.shift(2), z.shift(3)
    f["z_rata4"] = z.rolling(4).mean()
    f["hujan_t"] = d.hujan_mm
    f["hujan_rata4"] = d.hujan_mm.rolling(4).mean()
    f["hujan_rata8"] = d.hujan_mm.rolling(8).mean()
    f["nino_jeda8"] = d.nino34.shift(JEDA_INDEKS)
    f["iod_jeda8"] = d.iod_dmi.shift(JEDA_INDEKS)
    tgt = d.minggu_mulai.shift(-h)                       # minggu yang diperkirakan
    pekan = tgt.dt.isocalendar().week.astype("float")
    f["musim_sin"] = np.sin(2 * np.pi * pekan / 52.18)
    f["musim_cos"] = np.cos(2 * np.pi * pekan / 52.18)
    f["minggu_target"] = tgt
    f["y"] = d.titik_panas.shift(-h)
    f["z"] = z.shift(-h)
    f["y_musim_lalu"] = d.titik_panas.shift(52 - h)           # minggu yang sama tahun lalu (t+h-52)
    f["y_minggu_ini"] = d.titik_panas                     # persistensi
    f = f.dropna(subset=["y", "minggu_target"] + KOLOM_DASAR + KOLOM_CUACA)
    return f.reset_index(drop=True)


KELOMPOK = {"hujan": ["hujan_t", "hujan_rata4", "hujan_rata8"], "nino": ["nino_jeda8"], "iod": ["iod_jeda8"]}
