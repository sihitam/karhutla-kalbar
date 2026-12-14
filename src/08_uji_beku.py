"""Uji model beku pada data baru. Tidak ada pelatihan, penyetelan, atau pengubahan ambang.

Masukan : hasil/beku/ dan data/tabel_uji_2026.csv, HANYA minggu baru mulai 2025-12-29. Kolom wajib: kolom
          tabel_mingguan.csv, ditambah
            hari_hujan : jumlah hari data hujan pada minggu itu; di bawah 7 berarti hujannya dianggap kosong
            tanpa_type : jumlah titik FIRMS tanpa kolom type (ikut dihitung semua); di atas 0 berarti minggunya ditandai
          hujan/nino34/iod_dmi boleh kosong bila belum terbit; titik_panas dan hari_kosong harus terisi.
          Kode nilai hilang (-9999, -99.99) ditolak: kosongkan selnya.
          --data-sampai = hari terakhir data FIRMS yang lengkap (YYYY-MM-DD, sebelum hari ini);
          minggu yang belum selesai ditolak.
Keluaran: hasil/uji_2026/ (tidak menimpa). Aturan: docs/pembekuan_model.md.

Pakai: python src/08_uji_beku.py --data-sampai YYYY-MM-DD [--beku folder] [--data-baru csv] [--keluar folder]
"""
import argparse
import importlib.util
import json
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import beku, evaluasi, fitur

ROOT = Path(__file__).resolve().parents[1]
BEKU = ROOT / "hasil/beku"
SISTEM, LGBM, NAIF = "SARIMAX_beku", "LGBM_conformal_beku", "naive_minggu_ini"
CAD_SEMUA = "SARIMAX_cadangan_semua_minggu"     # informasi: seandainya cuaca tidak pernah tersedia tepat waktu
KOLOM_WAJIB = ["minggu_mulai", "titik_panas", "hari_kosong", "nino34", "iod_dmi", "hujan_mm", "hari_hujan", "tanpa_type"]
KOLOM_HITUNGAN = ["titik_panas", "hari_kosong", "hari_hujan", "tanpa_type"]
BATAS_CUACA = {"hujan_mm": (0, 2000), "nino34": (-10, 10), "iod_dmi": (-10, 10)}    # di luar ini pasti kode kosong atau salah isi
MIN_BOOTSTRAP = 24


def berhenti(pesan):
    sys.exit(f"BERHENTI: {pesan}")


def periksa_sha(folder):
    manifes = folder / "sha256.csv"
    for _, b in pd.read_csv(manifes).iterrows():
        p = folder / b.berkas[5:] if b.berkas.startswith("beku/") else ROOT / b.berkas
        if not p.exists() or beku.sha256(p) != b.sha256:
            berhenti(f"sha256 berbeda dari saat dibekukan: {b.berkas}")
    if folder.resolve() == BEKU.resolve():
        if beku.sha256(manifes) not in (ROOT / "docs/pembekuan_model.md").read_text(encoding="utf-8"):
            berhenti("sha256 manifes tidak tercatat di docs/pembekuan_model.md")


def tanggal_lengkap(teks):
    try:
        t = datetime.strptime(teks, "%Y-%m-%d")
    except ValueError:
        berhenti(f"--data-sampai harus berformat YYYY-MM-DD, bukan '{teks}'")
    if t.date() >= datetime.now().date():
        berhenti(f"--data-sampai {teks} belum lewat; isi hari terakhir yang datanya sudah lengkap")
    return pd.Timestamp(t)


def periksa_nilai(baru):
    """Tolak nilai yang tidak mungkin, terutama kode nilai hilang NOAA/CHIRPS. Nilai cuaca kosong (NaN) boleh."""
    for k in KOLOM_HITUNGAN + list(BATAS_CUACA):
        if not pd.api.types.is_numeric_dtype(baru[k]):
            berhenti(f"kolom {k} berisi teks, bukan angka")
    h = baru[KOLOM_HITUNGAN]
    if h.isna().any().any():
        berhenti(f"nilai kosong pada kolom {list(h.columns[h.isna().any()])}")
    salah = (h < 0) | (h % 1 != 0)
    salah["hari_kosong"] |= h.hari_kosong > 7
    salah["hari_hujan"] |= h.hari_hujan > 7
    salah["tanpa_type"] |= h.tanpa_type > h.titik_panas
    for k, (lo, hi) in BATAS_CUACA.items():
        salah[k] = baru[k].notna() & ~baru[k].between(lo, hi)
    for k in salah.columns[salah.any()]:
        d = baru[salah[k]].iloc[0]
        berhenti(f"{k} = {d[k]} pada minggu {d.minggu_mulai.date()} tidak masuk akal. Cuaca yang belum terbit harus dikosongkan.")


def muat_gabungan(batas, data_baru, data_sampai):
    lama = fitur.muat(ROOT / "data/tabel_mingguan.csv")
    semua_lama, lama = lama, lama[lama.minggu_mulai <= batas]   # sejarah selalu dari tabel beku
    hilang = [k for k in KOLOM_WAJIB if k not in pd.read_csv(data_baru, nrows=0)]
    if hilang:
        berhenti(f"kolom wajib tidak ada: {hilang}")
    baru = fitur.muat(data_baru)
    harap = pd.date_range(batas + pd.Timedelta(weeks=1), periods=len(baru), freq="W-MON")
    if not len(baru) or list(baru.minggu_mulai) != list(harap):
        berhenti(f"data baru harus berurutan per Senin mulai {harap[0].date() if len(harap) else batas}")
    periksa_nilai(baru)
    akhir = baru.minggu_mulai.max() + pd.Timedelta(days=6)
    if akhir > data_sampai:
        berhenti(f"minggu terakhir selesai {akhir.date()}, data FIRMS hanya lengkap sampai {data_sampai.date()}")
    sama = semua_lama[semua_lama.minggu_mulai == baru.minggu_mulai[0]]
    if len(sama) and sama.titik_panas.iloc[0] == baru.titik_panas[0]:
        print(f"PERINGATAN: titik_panas minggu {baru.minggu_mulai[0].date()} sama dengan tabel lama. Pastikan sudah dilengkapi.")
    baru["hujan_mm"] = baru.hujan_mm.where(baru.hari_hujan >= 7)
    return pd.concat([lama, baru], ignore_index=True), baru


def ringkas(pred, bagian):
    """Metrik + cakupan sebagai jumlah minggu. Uji Kupiec dihitung terpisah untuk semua minggu."""
    t = evaluasi.tabel(pred)
    d = pred[pred.lo.notna()]
    kena = ((d.y >= d.lo) & (d.y <= d.hi)).groupby(d.model).sum()
    t.insert(0, "bagian", bagian)
    t["minggu_masuk_rentang"] = t.model.map(kena)
    return t


def main(folder, data_baru, keluar, data_sampai):
    data_sampai = tanggal_lengkap(data_sampai)
    if keluar.exists() and any(keluar.iterdir()):
        berhenti(f"{keluar} sudah berisi. Hasil uji tidak ditimpa.")
    periksa_sha(folder)
    m = json.loads((folder / "model_beku.json").read_text(encoding="utf-8"))
    for p, v in m["versi"].items():
        if p != "python" and version(p) != v:
            print(f"PERINGATAN: {p} {version(p)}, saat dibekukan {v}")
    batas = pd.Timestamp(m["data_latih"]["minggu_target_akhir"])
    gabungan, baru = muat_gabungan(batas, data_baru, data_sampai)
    f = beku.bangun_boleh_kosong(gabungan)
    n = int((f.minggu_target <= batas).sum())
    assert n == m["data_latih"]["baris_fitur"]
    uji, alpha = f.iloc[n:].reset_index(drop=True), m["alpha"]

    # model utama; cadangan hanya pada baris yang fitur cuacanya kosong
    utama = beku.pakai_sarimax(m["sarimax_utama"], f, n, alpha)
    cad = beku.pakai_sarimax(m["sarimax_cadangan"], f, n, alpha)
    kosong = uji[fitur.KOLOM_CUACA].isna().any(axis=1).values
    sistem = np.where(kosong, cad, utama)
    lg = {}
    for k, s in m["lgbm_conformal"].items():
        lg[k] = beku.pakai_conformal((folder / s["berkas"]).read_text(encoding="utf-8"), s["q_log"], s["fitur"], uji)
    lgbm = np.where(kosong, lg["tanpa_cuaca"], lg["cuaca"])
    assert not np.isnan(sistem).any() and not np.isnan(lgbm).any()

    print(f"{len(uji)} minggu uji: model utama {(~kosong).sum()}, cadangan {kosong.sum()}")
    assert list(uji.minggu_target) == list(baru.minggu_mulai)

    a = m["ambang_siaga"]
    baris = []
    for nama, (p, lo, hi) in {SISTEM: sistem, CAD_SEMUA: cad, LGBM: lgbm, NAIF: (uji.y_minggu_ini.values, np.nan, np.nan)}.items():
        baris.append(pd.DataFrame({"model": nama, "minggu_target": uji.minggu_target, "y": uji.y, "p": p, "lo": lo, "hi": hi,
                                   "fitur_cuaca": np.where(kosong, "kosong", "lengkap"),
                                   "hari_kosong": baru.hari_kosong, "tanpa_type": baru.tanpa_type}))
    pred = pd.concat(baris, ignore_index=True)
    pred["siaga_perkiraan"] = beku.tingkat(pred.p, a["p75"], a["p90"])
    pred["siaga_batas_atas"] = np.where(pred.hi.notna(), beku.tingkat(pred.hi, a["p75"], a["p90"]), "")
    pred["siaga_aktual"] = beku.tingkat(pred.y, a["p75"], a["p90"])

    bagian = [("semua", pred), ("model_utama", pred[pred.fitur_cuaca == "lengkap"]),
              ("cadangan", pred[pred.fitur_cuaca == "kosong"]), ("minggu_parah", pred[pred.y > a["p90"]])]
    if (pred.tanpa_type > 0).any():
        bagian.append(("tanpa_minggu_bertanda_type", pred[pred.tanpa_type == 0]))
    if (pred.hari_kosong > 0).any():
        bagian.append(("tanpa_minggu_berhari_kosong", pred[pred.hari_kosong == 0]))
    metrik = pd.concat([ringkas(d, b) for b, d in bagian if len(d)], ignore_index=True)

    sp = importlib.util.spec_from_file_location("p5", Path(__file__).parent / "05_pengujian.py")
    p5 = importlib.util.module_from_spec(sp); sp.loader.exec_module(p5)
    cakupan = p5.uji_cakupan(pred)
    selisih = pd.DataFrame([{"catatan": f"tidak dihitung: kurang dari {MIN_BOOTSTRAP} minggu"}])
    if len(uji) >= MIN_BOOTSTRAP:
        selisih = p5.bootstrap(pred, [(SISTEM, NAIF, "ae"), (SISTEM, LGBM, "ae"), (SISTEM, LGBM, "kena"), (SISTEM, LGBM, "lebar")])
    s, c = metrik[metrik.bagian == "semua"].set_index("model"), cakupan.set_index("model").loc[SISTEM]
    ukuran = pd.DataFrame([
        {"ukuran": "cakupan: Kupiec p >= 0,05 (daya uji lemah, lolos bukan bukti cakupan 80%)", "terpenuhi": bool(c.p_kupiec >= 0.05),
         "nilai": f"{int(c.n - c.meleset)} dari {int(c.n)} minggu ({c.coverage:.1%}); lebar rata-rata {s.lebar_rata2[SISTEM]:.0f}; p = {c.p_kupiec:.3f}"},
        *({"ukuran": f"MAE lebih kecil daripada {b}", "terpenuhi": bool(s.MAE[SISTEM] < s.MAE[b]),
           "nilai": f"{s.MAE[SISTEM]:.1f} vs {s.MAE[b]:.1f}"} for b in (NAIF, LGBM))])

    keluar.mkdir(parents=True, exist_ok=True)
    pred.to_csv(keluar / "prediksi.csv", index=False, float_format="%.2f")
    metrik.round(3).to_csv(keluar / "metrik.csv", index=False)
    cakupan.to_csv(keluar / "uji_cakupan.csv", index=False)
    selisih.to_csv(keluar / "uji_bootstrap.csv", index=False)
    ukuran.to_csv(keluar / "ukuran_berhasil.csv", index=False)
    info = {"waktu_jalan": datetime.now().isoformat(timespec="seconds"), "data_firms_lengkap_sampai": str(data_sampai.date()),
            "data_baru": data_baru.name, "sha256_data_baru": beku.sha256(data_baru),
            "sha256_manifes_beku": beku.sha256(folder / "sha256.csv"), "minggu_uji": len(uji),
            "minggu_model_utama": int((~kosong).sum()), "minggu_cadangan": int(kosong.sum()),
            "versi": {p: version(p) for p in m["versi"] if p != "python"}}
    (keluar / "info.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    print(metrik.round(3).to_string()); print(selisih.to_string()); print(ukuran.to_string())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--beku", dest="folder", type=Path, default=BEKU)
    a.add_argument("--data-baru", type=Path, default=ROOT / "data/tabel_uji_2026.csv")
    a.add_argument("--keluar", type=Path, default=ROOT / "hasil/uji_2026")
    a.add_argument("--data-sampai", required=True, help="YYYY-MM-DD, hari terakhir data FIRMS yang lengkap")
    main(**vars(a.parse_args()))
