"""Bekukan model (T1). Aturan: specs/T1.md bagian 3 dan docs/pembekuan_model.md.

Pakai: python src/07_bekukan_model.py                         (keluaran di hasil/beku/, tidak menimpa)
       python src/07_bekukan_model.py --sampai 2024-12-30 --keluar <folder>      (uji jalan dengan data lama)
"""
import argparse
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import beku, fitur, modelku, tuning

ROOT = Path(__file__).resolve().parents[1]
DATA = "data/tabel_mingguan.csv"
KODE = ["src/fitur.py", "src/modelku.py", "src/tuning.py", "src/evaluasi.py", "src/beku.py",
        "src/05_pengujian.py", "src/07_bekukan_model.py", "src/08_uji_beku.py"]
PUSTAKA = ["pandas", "numpy", "scipy", "statsmodels", "lightgbm", "scikit-learn"]


def main(sampai, keluar):
    if keluar.exists() and any(keluar.iterdir()):
        sys.exit(f"BERHENTI: {keluar} sudah berisi. Model beku tidak ditimpa.")
    d = fitur.muat(ROOT / DATA)
    d = d[d.minggu_mulai <= sampai].reset_index(drop=True)
    latih = fitur.bangun(d)
    assert latih.minggu_target.max() == d.minggu_mulai.max() == sampai

    utama = beku.latih_sarimax(latih, fitur.KOLOM_CUACA)
    cadangan = beku.latih_sarimax(latih, [])
    aic = {str(o): round(modelku.aic_sarimax(latih, fitur.KOLOM_CUACA, o), 3) for o in tuning.ORDE}
    lg, teks = {}, {}
    for nama, cols in (("cuaca", modelku.SEMUA), ("tanpa_cuaca", modelku.DASAR)):
        param, pilihan, skor = tuning.pilih_titik(latih, cols)
        teks[nama], q = beku.latih_conformal(latih, cols, param, modelku.ALPHA)
        lg[nama] = {"fitur": cols, "param": param, "dipilih": pilihan, "skor_validasi": float(skor), "q_log": q,
                    "berkas": f"lgbm_conformal_{nama}.txt"}
    isi = {"data_latih": {"minggu_target_awal": str(latih.minggu_target.min().date()), "minggu_target_akhir": str(sampai.date()),
                          "baris_fitur": len(latih), "baris_tabel": len(d)},
           "alpha": modelku.ALPHA, "anomali_hujan": False,
           "sarimax_utama": utama, "sarimax_cadangan": cadangan, "aic_orde_cuaca": aic, "lgbm_conformal": lg,
           "ambang_siaga": {"p75": float(d.titik_panas.quantile(0.75)), "p90": float(d.titik_panas.quantile(0.90))},
           "versi": {"python": platform.python_version(), **{p: version(p) for p in PUSTAKA}}}

    keluar.mkdir(parents=True, exist_ok=True)
    tulis = lambda nama, t: (keluar / nama).write_bytes(t.encode("utf-8"))
    tulis("model_beku.json", json.dumps(isi, indent=1, ensure_ascii=False) + "\n")
    for nama, t in teks.items():
        tulis(lg[nama]["berkas"], t)
    baris = [(p, beku.sha256(ROOT / p)) for p in [DATA, *KODE]]
    baris += [(f"beku/{p.name}", beku.sha256(p)) for p in sorted(keluar.iterdir())]
    tulis("sha256.csv", "berkas,sha256\n" + "".join(f"{a},{b}\n" for a, b in baris))
    print(json.dumps({k: isi[k] for k in ("data_latih", "ambang_siaga", "aic_orde_cuaca", "versi")}, indent=1))
    print("sha256 manifes (hasil/beku/sha256.csv):", beku.sha256(keluar / "sha256.csv"))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--sampai", type=pd.Timestamp, default=pd.Timestamp("2025-12-22"))
    a.add_argument("--keluar", type=Path, default=ROOT / "hasil/beku")
    main(**vars(a.parse_args()))
