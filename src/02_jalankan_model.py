"""Pengujian bergulir (expanding window): latih sampai akhir tahun sebelumnya, uji satu tahun.

Pakai: python src/02_jalankan_model.py [data/tabel_mingguan.csv] [hasil]
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import fitur, modelku, evaluasi

ROOT = Path(__file__).resolve().parents[1]
TAHUN_UJI = [2022, 2023, 2024, 2025]


def main(data=None, keluar=None):
    data = Path(data or ROOT / "data/tabel_mingguan.csv")
    keluar = Path(keluar or ROOT / "hasil"); keluar.mkdir(exist_ok=True)
    f = fitur.bangun(fitur.muat(data))
    th = f.minggu_target.dt.year
    baris = []
    for Y in TAHUN_UJI:
        latih, uji = f[th < Y].reset_index(drop=True), f[th == Y].reset_index(drop=True)
        assert latih.minggu_target.max() < uji.minggu_target.min()            # tanpa tumpang tindih waktu
        hasil = dict(modelku.pembanding(uji))
        for nama, fn in modelku.MODEL.items():
            hasil[nama] = fn(latih, uji)
        for nama, (p, lo, hi) in hasil.items():
            baris.append(pd.DataFrame({"model": nama, "tahun": Y, "minggu_target": uji.minggu_target,
                                       "y": uji.y, "p": p, "lo": lo, "hi": hi}))
        print(f"tahun uji {Y}: latih {len(latih)} baris, uji {len(uji)} baris")
    pred = pd.concat(baris, ignore_index=True)
    pred.to_csv(keluar / "prediksi.csv", index=False, float_format="%.2f")

    evaluasi.tabel(pred).round(3).to_csv(keluar / "metrik_total.csv", index=False)
    evaluasi.tabel(pred, "tahun").round(3).to_csv(keluar / "metrik_per_tahun.csv", index=False)
    # minggu paling parah: 10% minggu dengan titik panas tertinggi di seluruh periode uji
    ambang = pred.groupby("minggu_target").y.first().quantile(0.90)
    parah = pred[pred.y >= ambang]
    evaluasi.tabel(parah).round(3).to_csv(keluar / "metrik_minggu_parah.csv", index=False)
    print("ambang minggu parah:", round(ambang))
    return pred


if __name__ == "__main__":
    main(*sys.argv[1:3])
