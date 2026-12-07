"""Bangun tabel mingguan titik panas Kalimantan Barat + Nino 3.4 + IOD + hujan.

Pakai:
    python src/01_bangun_tabel_mingguan.py data/mentah_firms/fire_archive_J1V-C2_836381.csv

Masukan : CSV NASA FIRMS (VIIRS NOAA-20, Indonesia, 2019-2025), data/mentah_indeks/*.txt,
          data/hujan_mingguan_chirps3.csv (hasil skrip gee/).
Keluaran: data/titik_panas_mingguan.csv dan data/tabel_mingguan.csv
"""
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LAT, LON = (-3.1, 2.1), (108.6, 114.2)          # kotak kasar Kalimantan Barat
FIRST_MON, LAST_MON = "2019-01-07", "2025-12-29"  # minggu Senin-Minggu penuh


def baca_indeks(path, nilai_kosong):
    """Format PSL: baris 'tahun v1..v12'. Nilai <= nilai_kosong dianggap kosong."""
    out = {}
    for baris in open(path):
        p = baris.split()
        if len(p) == 13 and p[0].isdigit():
            for bulan, v in enumerate(p[1:], 1):
                v = float(v)
                out[(int(p[0]), bulan)] = None if v <= nilai_kosong else v
    return out


def main(firms_csv):
    d = pd.read_csv(firms_csv, usecols=["latitude", "longitude", "acq_date", "type"],
                    parse_dates=["acq_date"])
    k = d[d.latitude.between(*LAT) & d.longitude.between(*LON) & (d.type == 0)]
    k = k.assign(minggu=k.acq_date.dt.to_period("W-SUN").dt.start_time)
    idx = pd.date_range(FIRST_MON, LAST_MON, freq="W-MON")
    w = (k.groupby("minggu").size().reindex(idx, fill_value=0)
          .rename("titik_panas").rename_axis("minggu_mulai").reset_index())

    ada = set(d.acq_date.dt.date)
    kosong = [x.date() for x in pd.date_range("2019-01-01", "2025-12-31") if x.date() not in ada]
    w["hari_kosong"] = w.minggu_mulai.apply(
        lambda s: sum(s.date() <= m <= (s + pd.Timedelta(days=6)).date() for m in kosong))

    nino = baca_indeks(ROOT / "data/mentah_indeks/nino34.long.anom.data.txt", -99)
    iod = baca_indeks(ROOT / "data/mentah_indeks/dmi.had.long.data.txt", -999)
    tengah = w.minggu_mulai + pd.Timedelta(days=3)   # bulan dari pertengahan minggu
    w["nino34"] = [nino.get((t.year, t.month)) for t in tengah]
    w["iod_dmi"] = [iod.get((t.year, t.month)) for t in tengah]
    w.to_csv(ROOT / "data/titik_panas_mingguan.csv", index=False, float_format="%.3f")

    h = pd.read_csv(ROOT / "data/hujan_mingguan_chirps3.csv")
    m = w.merge(h[["minggu_mulai", "hujan_mm"]].assign(minggu_mulai=lambda x: pd.to_datetime(x.minggu_mulai)),
                on="minggu_mulai", validate="1:1")
    assert len(m) == 365 and not m.isna().any().any()
    m["hujan_mm"] = m.hujan_mm.round(2)
    m.to_csv(ROOT / "data/tabel_mingguan.csv", index=False)
    print("OK", m.shape)


if __name__ == "__main__":
    main(sys.argv[1])
