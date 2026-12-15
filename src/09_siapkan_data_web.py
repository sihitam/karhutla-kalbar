"""Siapkan data aplikasi web dari model beku. Tidak ada pelatihan, penyetelan, atau pengubahan ambang.

Masukan : hasil/beku/, hasil/anomali/ (uji bergulir 2022-2025), data/tabel_mingguan.csv.
          Bila hasil/uji_2026/ sudah ada (T3), minggu 2026 ikut masuk dan "minggu depan" maju; pantauan cakupan
          (hasil/uji_2026_pantau/, src/11_pantau_cakupan.py) dan ukuran berhasil ikut disalin.
Keluaran: hasil/web/aplikasi.db, satu-satunya berkas yang dibaca web/app.py. Dibuat ulang setiap kali dijalankan.

minggu_mulai dan minggu_target disimpan sebagai Unix timestamp (detik, UTC): Senin 00.00 UTC.

Pakai: python src/09_siapkan_data_web.py      (pustaka: requirements_beku.txt)
"""
import argparse
import importlib.util
import json
import sqlite3
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import beku, fitur

ROOT = Path(__file__).resolve().parents[1]
SARIMAX, LGBM, NAIF = "SARIMAX", "LightGBM conformal", "Sama dengan minggu ini"
NAMA_LAMA = {"SARIMAX_cuaca": SARIMAX, "LGBM_conformal_cuaca": LGBM, "naive_minggu_ini": NAIF}
NAMA_UJI = {"SARIMAX_beku": SARIMAX, "LGBM_conformal_beku": LGBM, "naive_minggu_ini": NAIF}
ASAL_CUACA = {"hujan_t": "hujan", "hujan_rata4": "hujan", "hujan_rata8": "hujan", "nino_jeda8": "Niño 3.4", "iod_jeda8": "IOD"}
SKEMA = """
CREATE TABLE minggu (
  minggu_mulai INTEGER PRIMARY KEY, titik_panas INTEGER NOT NULL, hari_kosong INTEGER NOT NULL,
  hujan_mm REAL, nino34 REAL, iod_dmi REAL, tanpa_type INTEGER);
CREATE TABLE perkiraan (
  minggu_target INTEGER NOT NULL,
  jenis TEXT NOT NULL CHECK (jenis IN ('minggu_depan', 'uji_2022_2025', 'uji_2026')),
  model TEXT NOT NULL, model_dipakai TEXT CHECK (model_dipakai IN ('utama', 'cadangan')),
  perkiraan REAL NOT NULL, batas_bawah REAL, batas_atas REAL,
  siaga_perkiraan TEXT NOT NULL, siaga_batas_atas TEXT,
  nilai_asli REAL, siaga_aktual TEXT, minggu_parah INTEGER,
  PRIMARY KEY (jenis, model, minggu_target));
CREATE TABLE metrik (
  periode TEXT NOT NULL, bagian TEXT NOT NULL, model TEXT NOT NULL,
  n INTEGER NOT NULL, mae REAL NOT NULL, cakupan REAL, minggu_masuk_rentang INTEGER, lebar_rata2 REAL,
  PRIMARY KEY (periode, bagian, model));
CREATE TABLE info (kunci TEXT PRIMARY KEY, nilai TEXT NOT NULL);
CREATE TABLE pantau_cakupan (
  minggu_target INTEGER PRIMARY KEY, model_dipakai TEXT NOT NULL CHECK (model_dipakai IN ('utama', 'cadangan')),
  masuk INTEGER NOT NULL, meleset_atas INTEGER NOT NULL, meleset_bawah INTEGER NOT NULL,
  masuk_8_terakhir INTEGER, cakupan_8_terakhir REAL);
CREATE TABLE ukuran_berhasil (ukuran TEXT PRIMARY KEY, terpenuhi INTEGER NOT NULL, nilai TEXT NOT NULL,
  selisih REAL, ci95_bawah REAL, ci95_atas REAL,
  jenis_ukuran TEXT NOT NULL CHECK (jenis_ukuran IN ('cakupan', 'mae')), nilai_model REAL NOT NULL, nilai_pembanding REAL NOT NULL,
  minggu_masuk INTEGER, n INTEGER, p_kupiec REAL);
"""
BAGIAN_2026 = ["semua", "minggu_parah", "model_utama", "cadangan", "tanpa_minggu_bertanda_type"]


def muat_skrip(nama):
    sp = importlib.util.spec_from_file_location(nama, Path(__file__).parent / f"{nama}.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def unix(t):
    """Detik sejak 1970-01-01 UTC. Tidak memakai astype(int64): satuannya bergantung versi pandas."""
    return (pd.to_datetime(t) - pd.Timestamp(0)) // pd.Timedelta(seconds=1)


def perkiraan_minggu_depan(m, gabungan):
    """Satu perkiraan untuk minggu setelah data terakhir. Baris target hanya wadah: isinya tidak masuk ke fitur
    maupun ke perkiraan satu langkah, karena semua fitur diambil dari minggu asalnya."""
    target = gabungan.minggu_mulai.max() + pd.Timedelta(weeks=1)
    wadah = {"minggu_mulai": target, "titik_panas": 0, "hari_kosong": 0, "hujan_mm": 0.0, "nino34": 0.0, "iod_dmi": 0.0}
    f = beku.bangun_boleh_kosong(pd.concat([gabungan, pd.DataFrame([wadah])], ignore_index=True))
    assert f.minggu_target.iloc[-1] == target
    kosong = [c for c in fitur.KOLOM_CUACA if pd.isna(f[c].iloc[-1])]
    s = m["sarimax_cadangan" if kosong else "sarimax_utama"]
    p, lo, hi = beku.pakai_sarimax(s, f, len(f) - 1, m["alpha"])[:, 0]
    assert not np.isnan([p, lo, hi]).any()
    d = pd.DataFrame([{"model": SARIMAX, "minggu_target": target, "p": p, "lo": lo, "hi": hi,
                       "model_dipakai": "cadangan" if kosong else "utama"}])
    return d, list(dict.fromkeys(ASAL_CUACA[c] for c in kosong))


def lengkapi(d, jenis, ambang):
    """Tambahkan tingkat siaga dengan ambang beku, lalu samakan nama kolom dengan tabel perkiraan."""
    t = lambda v: beku.tingkat(v, ambang["p75"], ambang["p90"])
    d = d.assign(jenis=jenis, siaga_perkiraan=t(d.p), minggu_target=unix(d.minggu_target))
    d["siaga_batas_atas"] = np.where(d.hi.notna(), t(d.hi), None)
    if "y" in d:
        d["siaga_aktual"] = t(d.y)
    d = d.rename(columns={"p": "perkiraan", "lo": "batas_bawah", "hi": "batas_atas", "y": "nilai_asli"})
    kolom = ["minggu_target", "jenis", "model", "model_dipakai", "perkiraan", "batas_bawah", "batas_atas",
             "siaga_perkiraan", "siaga_batas_atas", "nilai_asli", "siaga_aktual", "minggu_parah"]
    return d.reindex(columns=kolom)


def siapkan_metrik(tabel, nama, periode, pred):
    """Metrik disalin dari hasil/. Jumlah minggu masuk rentang dihitung dari perkiraan dan dicocokkan dengan cakupannya."""
    t = tabel[tabel.model.isin(nama)].assign(model=lambda x: x.model.map(nama), periode=periode)
    d = pred[pred.lo.notna()].assign(kena=lambda x: (x.y >= x.lo) & (x.y <= x.hi))
    bagian = {"semua": d, "minggu_parah": d[d.minggu_parah == 1]}
    if "fitur_cuaca" in d:                                        # uji 2026: definisi sama dengan 08_uji_beku.py
        bagian |= {"model_utama": d[d.fitur_cuaca == "lengkap"], "cadangan": d[d.fitur_cuaca == "kosong"],
                   "tanpa_minggu_bertanda_type": d[d.tanpa_type == 0]}
    t["minggu_masuk_rentang"] = [bagian[r.bagian].query("model == @r.model").kena.sum() if pd.notna(r.coverage) else None
                                 for r in t.itertuples()]
    ada = t.coverage.notna()
    assert np.allclose(t.minggu_masuk_rentang[ada].astype(float) / t.n[ada], t.coverage[ada], atol=6e-4)
    return t.rename(columns={"MAE": "mae", "coverage": "cakupan"})[
        ["periode", "bagian", "model", "n", "mae", "cakupan", "minggu_masuk_rentang", "lebar_rata2"]]


def riwayat_2022_2025(p5):
    semua = pd.read_csv(ROOT / "hasil/anomali/prediksi.csv", parse_dates=["minggu_target"])
    parah = set(p5.parah(semua).minggu_target)                     # definisi yang sama dengan metrik_minggu_parah.csv
    d = semua[semua.model.isin(NAMA_LAMA)].assign(model=lambda x: x.model.map(NAMA_LAMA))
    d["minggu_parah"] = d.minggu_target.isin(parah).astype(int)
    d["model_dipakai"] = np.where(d.model == SARIMAX, "utama", None)    # cuaca lengkap di seluruh periode ini
    t = pd.concat([pd.read_csv(ROOT / f"hasil/anomali/metrik_{b}.csv").assign(bagian=g)
                   for b, g in [("total", "semua"), ("minggu_parah", "minggu_parah")]])
    return d, siapkan_metrik(t, NAMA_LAMA, "uji_2022_2025", d)


def riwayat_2026(folder, p90):
    semua = pd.read_csv(folder / "prediksi.csv", parse_dates=["minggu_target"])
    d = semua[semua.model.isin(NAMA_UJI)].assign(model=lambda x: x.model.map(NAMA_UJI))
    d["minggu_parah"] = (d.y > p90).astype(int)                   # definisi yang sama dengan 08_uji_beku.py
    d["model_dipakai"] = np.where(d.model == SARIMAX, np.where(d.fitur_cuaca == "kosong", "cadangan", "utama"), None)
    t = pd.read_csv(folder / "metrik.csv")
    return d, siapkan_metrik(t[t.bagian.isin(BAGIAN_2026)], NAMA_UJI, "uji_2026", d)


def angka_ukuran(folder, ukuran, nilai, pembanding):
    """Angka di balik teks ukuran_berhasil.nilai (T4), disalin dari metrik.csv dan uji_cakupan.csv, lalu dicocokkan dengan teksnya.
    Tidak ada perhitungan baru: cakupan dinilai dengan uji Kupiec yang ditetapkan sebelum uji."""
    met = pd.read_csv(folder / "metrik.csv").query("bagian == 'semua'").set_index("model")
    cak = pd.read_csv(folder / "uji_cakupan.csv").set_index("model").loc["SARIMAX_beku"]
    s = met.loc["SARIMAX_beku"]
    assert int(s.n) == int(cak.n) and abs(s.coverage - cak.coverage) < 1e-9 and int(s.minggu_masuk_rentang) == int(cak.n - cak.meleset)
    baris = []
    for teks, isi, b in zip(ukuran, nilai, pembanding):
        if pd.isna(b):
            assert teks.startswith("cakupan")
            assert isi.startswith(f"{int(s.minggu_masuk_rentang)} dari {int(s.n)} minggu ({s.coverage:.1%})") and isi.endswith(f"p = {cak.p_kupiec:.3f}")
            baris.append({"jenis_ukuran": "cakupan", "nilai_model": s.coverage, "nilai_pembanding": cak.target,
                          "minggu_masuk": int(s.minggu_masuk_rentang), "n": int(s.n), "p_kupiec": cak.p_kupiec})
        else:
            assert isi == f"{s.MAE:.1f} vs {met.MAE[b]:.1f}"
            baris.append({"jenis_ukuran": "mae", "nilai_model": s.MAE, "nilai_pembanding": met.MAE[b],
                          "minggu_masuk": None, "n": None, "p_kupiec": None})
    return pd.DataFrame(baris, index=ukuran.index).astype({"minggu_masuk": "Int64", "n": "Int64", "p_kupiec": "float"})


def pantauan_2026(folder, pantau, d):
    """Salin pantauan cakupan dan ukuran berhasil; pantauan dicocokkan dengan perkiraan SARIMAX yang sama."""
    if not (pantau / "cakupan_bergulir.csv").exists():
        sys.exit(f"BERHENTI: {pantau} belum ada. Jalankan src/11_pantau_cakupan.py lebih dulu.")
    c = pd.read_csv(pantau / "cakupan_bergulir.csv", parse_dates=["minggu_target"])
    s = d[d.model == SARIMAX].sort_values("minggu_target")
    assert list(c.minggu_target) == list(s.minggu_target) and list(c.model_dipakai) == list(s.model_dipakai)
    assert (c.masuk == ((s.y >= s.lo) & (s.y <= s.hi)).astype(int).values).all()
    c = c.assign(minggu_target=unix(c.minggu_target))[["minggu_target", "model_dipakai", "masuk", "meleset_atas", "meleset_bawah",
                                                       "masuk_8_terakhir", "cakupan_8_terakhir"]]
    u = pd.read_csv(folder / "ukuran_berhasil.csv")
    b = pd.read_csv(folder / "uji_bootstrap.csv").query("model_A == 'SARIMAX_beku' and ukuran == 'MAE'").set_index("model_B")
    pembanding = u.ukuran.str.extract(r"^MAE lebih kecil daripada (\S+)$")[0]      # CI bootstrap selisih MAE (pembekuan bagian 2)
    for k, s in [("selisih", "selisih_A_minus_B"), ("ci95_bawah", "ci95_bawah"), ("ci95_atas", "ci95_atas")]:
        u[k] = pembanding.map(b[s])
    assert u.selisih.notna().sum() == pembanding.notna().sum() == 2
    u = pd.concat([u, angka_ukuran(folder, u.ukuran, u.nilai, pembanding)], axis=1)
    u = u.assign(terpenuhi=u.terpenuhi.astype(str).map({"True": 1, "False": 0}), ukuran=u.ukuran.str.replace("naive_minggu_ini", NAIF)
                 .str.replace("LGBM_conformal_beku", LGBM))
    assert u.terpenuhi.notna().all()
    return c, u


def main(folder, uji, pantau, data_baru, keluar):
    s8, p5 = muat_skrip("08_uji_beku"), muat_skrip("05_pengujian")
    s8.periksa_sha(folder)
    m = json.loads((folder / "model_beku.json").read_text(encoding="utf-8"))
    for p, v in m["versi"].items():
        if p != "python" and version(p) != v:
            print(f"PERINGATAN: {p} {version(p)}, saat dibekukan {v}")
    ambang, batas = m["ambang_siaga"], pd.Timestamp(m["data_latih"]["minggu_target_akhir"])
    tambahan = None

    d, metrik = riwayat_2022_2025(p5)
    perkiraan, metrik = [lengkapi(d, "uji_2022_2025", ambang)], [metrik]
    gabungan = fitur.muat(ROOT / "data/tabel_mingguan.csv")
    gabungan = gabungan[gabungan.minggu_mulai <= batas]
    if uji.exists():
        if not (uji / "info.json").exists():
            s8.berhenti(f"{uji} tidak lengkap. Jalankan ulang 08_uji_beku.py.")
        info = json.loads((uji / "info.json").read_text(encoding="utf-8"))
        if info["sha256_data_baru"] != beku.sha256(data_baru) or info["sha256_manifes_beku"] != beku.sha256(folder / "sha256.csv"):
            s8.berhenti(f"{uji} tidak berasal dari {data_baru.name} dan model beku ini. Jalankan ulang 08_uji_beku.py.")
        gabungan, _ = s8.muat_gabungan(batas, data_baru, pd.Timestamp(info["data_firms_lengkap_sampai"]))
        d, t = riwayat_2026(uji, ambang["p90"])
        tambahan = pantauan_2026(uji, pantau, d)
        perkiraan.append(lengkapi(d, "uji_2026", ambang)); metrik.append(t)
    elif data_baru.exists():
        s8.berhenti(f"{data_baru.name} ada tetapi {uji} belum ada. Jalankan 08_uji_beku.py lebih dulu.")
    d, cuaca_kosong = perkiraan_minggu_depan(m, gabungan)
    perkiraan.append(lengkapi(d, "minggu_depan", ambang))

    minggu = gabungan.reindex(columns=["minggu_mulai", "titik_panas", "hari_kosong", "hujan_mm", "nino34", "iod_dmi", "tanpa_type"])
    info = {"ambang_p75": ambang["p75"], "ambang_p90": ambang["p90"],
            "minggu_data_terakhir": unix(gabungan.minggu_mulai.max()), "cuaca_kosong": ", ".join(cuaca_kosong),
            "sha256_manifes_beku": beku.sha256(folder / "sha256.csv"),
            "dibuat": unix(datetime.now(timezone.utc).replace(tzinfo=None))}

    keluar.mkdir(parents=True, exist_ok=True)
    sementara = keluar / "aplikasi.db.tmp"
    sementara.unlink(missing_ok=True)
    c = sqlite3.connect(sementara)
    c.executescript(SKEMA)
    for nama, t in [("minggu", minggu.assign(minggu_mulai=unix(minggu.minggu_mulai))), *(("perkiraan", p) for p in perkiraan),
                    *(("metrik", t) for t in metrik), ("info", pd.DataFrame(info.items(), columns=["kunci", "nilai"]).astype(str)),
                    *(zip(("pantau_cakupan", "ukuran_berhasil"), tambahan) if tambahan else [])]:
        t.to_sql(nama, c, if_exists="append", index=False)
    c.commit()
    for tb in ("minggu", "perkiraan", "metrik", "info", "pantau_cakupan", "ukuran_berhasil"):
        print(tb, c.execute(f"SELECT COUNT(*) FROM {tb}").fetchone()[0])
    c.close()
    sementara.replace(keluar / "aplikasi.db")
    print(d.to_string(index=False, float_format="%.2f"))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--beku", dest="folder", type=Path, default=ROOT / "hasil/beku")
    a.add_argument("--uji", type=Path, default=ROOT / "hasil/uji_2026")
    a.add_argument("--pantau", type=Path, default=ROOT / "hasil/uji_2026_pantau")
    a.add_argument("--data-baru", type=Path, default=ROOT / "data/tabel_uji_2026.csv")
    a.add_argument("--keluar", type=Path, default=ROOT / "hasil/web")
    main(**vars(a.parse_args()))
