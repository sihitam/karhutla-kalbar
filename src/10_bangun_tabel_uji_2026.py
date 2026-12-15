"""Bangun data/tabel_uji_2026.csv (masukan src/08_uji_beku.py) dari berkas mentah yang diunduh 15 Des 2026.

Pakai:
    python src/10_bangun_tabel_uji_2026.py data/mentah_firms/2026/*.csv

Masukan : CSV NASA FIRMS VIIRS NOAA-20, Indonesia (arsip dengan kolom type dan/atau NRT tanpa type);
          data/hujan_mingguan_uji_2026.csv (hasil gee/hujan_mingguan_uji_2026.js);
          data/mentah_indeks_2026/nino34.long.anom.data.txt dan dmi.had.long.data.txt.
Keluaran: data/tabel_uji_2026.csv (tidak menimpa). Aturan: docs/pembekuan_model.md bagian 6 dan 9, specs/T3.md bagian 5.

Aturan yang sama dengan src/01_bangun_tabel_mingguan.py: kotak, minggu Senin-Minggu, type == 0, hari_kosong dari seluruh
Indonesia, bulan indeks dari pertengahan minggu, kode kosong indeks. Tambahan: baris tanpa type dihitung semua (tanpa_type),
pada tanggal yang ada di arsip dan NRT dipakai arsip, hari_hujan dari jumlah_hari.
Opsi --mulai/--minggu/--data-sampai/--hujan/--indeks/--keluar hanya untuk uji dengan data lama.
"""
import argparse
import importlib.util
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import beku

ROOT = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("bangun01", Path(__file__).parent / "01_bangun_tabel_mingguan.py")
b01 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(b01)
LAT, LON, baca_indeks = b01.LAT, b01.LON, b01.baca_indeks
SATELIT_NOAA20 = {"1", "N20", "J1", "NOAA-20", "NOAA20", "NOAA 20"}
KOLOM_FIRMS = ["latitude", "longitude", "acq_date", "acq_time", "satellite"]


def berhenti(pesan):
    sys.exit(f"BERHENTI: {pesan}")


def baca_firms(berkas, data_sampai):
    arsip, nrt = [], []
    for p in berkas:
        kepala = list(pd.read_csv(p, nrows=0).columns)
        hilang = [k for k in KOLOM_FIRMS if k not in kepala]
        if hilang:
            berhenti(f"{p.name}: kolom {hilang} tidak ada. Benarkah ini CSV FIRMS?")
        ambil = KOLOM_FIRMS + [k for k in ("type", "instrument", "version") if k in kepala]
        d = pd.read_csv(p, usecols=ambil, parse_dates=["acq_date"], dtype={"satellite": str, "version": str})
        sat = sorted(d.satellite.dropna().unique())
        ver = sorted(d.version.dropna().unique()) if "version" in d else "-"
        print(f"{p.name}: {len(d)} baris, {d.acq_date.min().date()} s.d. {d.acq_date.max().date()}, "
              f"{'arsip (ada type)' if 'type' in d else 'NRT (tanpa type)'}, satellite {sat}, version {ver}")
        if not set(sat) <= SATELIT_NOAA20:
            berhenti(f"{p.name}: satellite {sat} bukan NOAA-20. Unduh ulang dengan sumber VIIRS NOAA-20.")
        if "instrument" in d and set(d.instrument.dropna()) - {"VIIRS"}:
            berhenti(f"{p.name}: instrument bukan VIIRS")
        (arsip if "type" in d else nrt).append(d)
    arsip = pd.concat(arsip, ignore_index=True) if arsip else pd.DataFrame(columns=KOLOM_FIRMS + ["type"])
    nrt = pd.concat(nrt, ignore_index=True).assign(type=pd.NA) if nrt else pd.DataFrame(columns=KOLOM_FIRMS + ["type"])
    tumpang = set(nrt.acq_date) & set(arsip.acq_date)
    if tumpang:
        print(f"{len(tumpang)} tanggal ada di arsip dan NRT ({min(tumpang).date()} s.d. {max(tumpang).date()}): dipakai arsip")
        nrt = nrt[~nrt.acq_date.isin(tumpang)]
    d = pd.concat([arsip, nrt], ignore_index=True)
    d["acq_date"] = pd.to_datetime(d.acq_date)
    kembar = d.duplicated(["latitude", "longitude", "acq_date", "acq_time"]).sum()
    if kembar:
        print(f"Catatan: {kembar} baris kembar di dalam satu berkas, tetap dihitung (sama dengan skrip 01)")
    if d.acq_date.max() < data_sampai:
        berhenti(f"data FIRMS hanya sampai {d.acq_date.max().date()}, harus sampai {data_sampai.date()}")
    return d[d.acq_date <= data_sampai]


def main(a):
    if a.keluar.exists():
        berhenti(f"{a.keluar} sudah ada. Tabel tidak ditimpa.")
    idx = pd.date_range(a.mulai, periods=a.minggu, freq="W-MON")
    if a.mulai.day_of_week != 0:
        berhenti("--mulai harus hari Senin")
    if idx[-1] + pd.Timedelta(days=6) != a.data_sampai:
        berhenti(f"minggu terakhir berakhir {(idx[-1] + pd.Timedelta(days=6)).date()}, bukan {a.data_sampai.date()}")

    d = baca_firms(a.firms, a.data_sampai)
    d = d[d.acq_date >= a.mulai]
    minggu = d.acq_date.dt.to_period("W-SUN").dt.start_time
    kotak = d.latitude.between(*LAT) & d.longitude.between(*LON)
    tanpa = d.type.isna()
    pakai = kotak & (tanpa | (d.type == 0))
    w = pd.DataFrame({"minggu_mulai": idx})
    w["titik_panas"] = minggu[pakai].value_counts().reindex(idx, fill_value=0).values
    w["tanpa_type"] = minggu[pakai & tanpa].value_counts().reindex(idx, fill_value=0).values

    ada = set(d.acq_date)
    kosong = [h for h in pd.date_range(a.mulai, a.data_sampai) if h not in ada]
    w["hari_kosong"] = [sum(s <= h <= s + pd.Timedelta(days=6) for h in kosong) for s in idx]
    if (w.hari_kosong == 7).any():
        berhenti(f"minggu tanpa satu pun baris FIRMS se-Indonesia: {list(w.minggu_mulai[w.hari_kosong == 7].dt.date)}")

    nino = baca_indeks(a.indeks / "nino34.long.anom.data.txt", -99)
    iod = baca_indeks(a.indeks / "dmi.had.long.data.txt", -999)
    tengah = w.minggu_mulai + pd.Timedelta(days=3)       # bulan dari pertengahan minggu
    w["nino34"] = pd.array([nino.get((t.year, t.month)) for t in tengah], dtype="Float64")
    w["iod_dmi"] = pd.array([iod.get((t.year, t.month)) for t in tengah], dtype="Float64")

    h = pd.read_csv(a.hujan, parse_dates=["minggu_mulai"])
    if list(h.minggu_mulai) != list(idx):
        berhenti(f"{a.hujan.name}: minggu harus {idx[0].date()} s.d. {idx[-1].date()} berurutan ({len(idx)} baris)")
    if h.hujan_mm.notna().ne(h.jumlah_hari > 0).any():
        berhenti(f"{a.hujan.name}: hujan_mm kosong harus sama dengan jumlah_hari 0")
    w["hujan_mm"] = h.hujan_mm.round(2).values
    w["hari_hujan"] = h.jumlah_hari.astype(int).values

    w = w[["minggu_mulai", "titik_panas", "hari_kosong", "nino34", "iod_dmi", "hujan_mm", "hari_hujan", "tanpa_type"]]
    a.keluar.parent.mkdir(parents=True, exist_ok=True)
    w.to_csv(a.keluar, index=False, date_format="%Y-%m-%d")

    print(f"\nOK {a.keluar} {w.shape}")
    print(f"titik panas {w.titik_panas.sum()}, minggu bertanda tanpa_type {(w.tanpa_type > 0).sum()}, "
          f"minggu dengan hari_kosong {(w.hari_kosong > 0).sum()}")
    print(f"hujan lengkap (7 hari) {(w.hari_hujan == 7).sum()} minggu; Niño kosong {w.nino34.isna().sum()}, IOD kosong {w.iod_dmi.isna().sum()}")
    print("\nsha256 (untuk docs/pembekuan_model.md bagian 3):")
    for p in list(a.firms) + [a.hujan, a.indeks / "nino34.long.anom.data.txt", a.indeks / "dmi.had.long.data.txt", a.keluar]:
        print(f"  {p.name}: {beku.sha256(p)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("firms", type=Path, nargs="+")
    ap.add_argument("--mulai", type=pd.Timestamp, default=pd.Timestamp("2025-12-29"))
    ap.add_argument("--minggu", type=int, default=50)
    ap.add_argument("--data-sampai", type=pd.Timestamp, default=pd.Timestamp("2026-12-13"))
    ap.add_argument("--hujan", type=Path, default=ROOT / "data/hujan_mingguan_uji_2026.csv")
    ap.add_argument("--indeks", type=Path, default=ROOT / "data/mentah_indeks_2026")
    ap.add_argument("--keluar", type=Path, default=ROOT / "data/tabel_uji_2026.csv")
    main(ap.parse_args())
