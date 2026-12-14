"""Uji anomali hujan sebagai fitur (T1). Rancangan dan aturan keputusan: specs/T1.md bagian 2.

Anomali terstandar = (hujan - rata-rata pekan) / simpangan baku pekan. Klimatologi memakai jendela +-3 pekan
(melingkar) dan HANYA data latih, dihitung ulang untuk setiap tahun uji. Tiga kolom anomali menggantikan tiga kolom hujan.

Pakai: python src/06_uji_anomali.py     (keluaran di hasil/anomali/)
"""
import importlib.util
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import fitur, modelku, evaluasi, tuning

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hasil/anomali"
KOLOM_HUJAN = fitur.KELOMPOK["hujan"]
JENDELA = 3
BATAS_CAKUPAN = 0.78
TARGET_AKHIR = pd.Timestamp("2025-12-22")     # minggu 2025-12-29 belum lengkap


def _muat(nama):
    sp = importlib.util.spec_from_file_location(nama, Path(__file__).parent / f"{nama}.py")
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def pekan_asal(f):
    """Pekan ISO minggu asal (minggu yang hujannya diukur). Pekan 53 digabung ke 52."""
    return (f.minggu_target - pd.Timedelta(weeks=1)).dt.isocalendar().week.astype(int).clip(upper=52)


def klimatologi(latih):
    """Rata-rata dan simpangan baku per pekan, hanya dari baris latih."""
    pk = pekan_asal(latih)
    baris = []
    for w in range(1, 53):
        jarak = (pk - w).abs()
        d = latih.loc[np.minimum(jarak, 52 - jarak) <= JENDELA, KOLOM_HUJAN]
        baris.append({"pekan": w, "n": len(d), **{f"{k}_rata": d[k].mean() for k in KOLOM_HUJAN},
                      **{f"{k}_sb": d[k].std() for k in KOLOM_HUJAN}})
    return pd.DataFrame(baris).set_index("pekan")


def pakai_anomali(f, klim):
    """Ganti isi tiga kolom hujan dengan anomali terstandar (nama kolom tetap)."""
    f, k = f.copy(), klim.loc[pekan_asal(f)]
    for c in KOLOM_HUJAN:
        f[c] = (f[c].values - k[f"{c}_rata"].values) / k[f"{c}_sb"].values
    return f


def _anomali(fn):
    def jalan(latih, uji):
        klim = klimatologi(latih)
        return fn(pakai_anomali(latih, klim), pakai_anomali(uji, klim))
    return jalan


def _conformal(latih, uji):
    param, _, _ = tuning.pilih_titik(latih, modelku.SEMUA)
    return modelku.lgbm_conformal(latih, uji, modelku.SEMUA, param=param)


def main():
    p5 = _muat("05_pengujian")
    f = fitur.bangun(fitur.muat(ROOT / "data/tabel_mingguan.csv"))
    f = f[f.minggu_target <= TARGET_AKHIR].reset_index(drop=True)
    sar = modelku.MODEL["SARIMAX_cuaca"]
    pred, _ = p5.jalankan(f, 1, {"SARIMAX_cuaca": sar, "SARIMAX_anomali": _anomali(sar),
                                 "LGBM_conformal_cuaca": _conformal, "LGBM_conformal_anomali": _anomali(_conformal)})
    OUT.mkdir(parents=True, exist_ok=True)
    pred.to_csv(OUT / "prediksi.csv", index=False, float_format="%.2f")
    total = evaluasi.tabel(pred); total.round(3).to_csv(OUT / "metrik_total.csv", index=False)
    evaluasi.tabel(pred, "tahun").round(3).to_csv(OUT / "metrik_per_tahun.csv", index=False)
    evaluasi.tabel(p5.parah(pred)).round(3).to_csv(OUT / "metrik_minggu_parah.csv", index=False)
    pas = [(f"{m}_anomali", f"{m}_cuaca", u) for m in ("SARIMAX", "LGBM_conformal") for u in ("ae", "kena", "lebar")]
    bs = p5.bootstrap(pred[pred.lo.notna()], pas); bs.to_csv(OUT / "uji_bootstrap.csv", index=False)

    s = bs[(bs.model_A == "SARIMAX_anomali") & (bs.ukuran == "MAE")].iloc[0]
    cak = total.set_index("model").coverage["SARIMAX_anomali"]
    syarat = {"MAE turun": s.selisih_A_minus_B < 0, "CI 95% tidak memuat nol": bool(s.tanda_pasti),
              "cakupan >= 78%": cak >= BATAS_CAKUPAN}
    pakai = all(syarat.values())
    pd.DataFrame([{"syarat": k, "terpenuhi": bool(v)} for k, v in syarat.items()]
                 + [{"syarat": "KEPUTUSAN: pakai anomali", "terpenuhi": pakai}]).to_csv(OUT / "keputusan.csv", index=False)
    print(total.round(3).to_string()); print(bs.to_string()); print(syarat, "-> pakai anomali:", pakai)


if __name__ == "__main__":
    main()
