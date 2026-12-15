"""Pantauan cakupan rentang 80% pada uji 2026. Hanya dipantau: tidak ada kalibrasi ulang, ambang drift, atau analisis per rezim.

Masukan : hasil/uji_2026/prediksi.csv (model gabungan SARIMAX_beku: utama, atau cadangan bila cuaca kosong).
Keluaran: hasil/uji_2026_pantau/ (tidak menimpa)
            cakupan_bergulir.csv : per minggu, masuk rentang atau tidak, meleset ke atas/bawah, model dipakai,
                                   jumlah masuk rentang dari 8 minggu terakhir (kosong untuk 7 minggu pertama)
            ringkas.csv          : 13 minggu terakhir dan semua minggu, jumlah dan persen, lebar rata-rata
Aturan: specs/T3.md bagian 6.
"""
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL, JENDELA, KUARTAL = "SARIMAX_beku", 8, 13


def main(masuk=ROOT / "hasil/uji_2026/prediksi.csv", keluar=ROOT / "hasil/uji_2026_pantau"):
    if keluar.exists() and any(keluar.iterdir()):
        sys.exit(f"BERHENTI: {keluar} sudah berisi. Hasil tidak ditimpa.")
    d = pd.read_csv(masuk, parse_dates=["minggu_target"])
    d = d[d.model == MODEL].sort_values("minggu_target").reset_index(drop=True)
    if d.empty or d[["y", "lo", "hi"]].isna().any().any():
        sys.exit(f"BERHENTI: {MODEL} tidak ada atau berisi nilai kosong di {masuk}")
    t = pd.DataFrame({
        "minggu_target": d.minggu_target.dt.strftime("%Y-%m-%d"),
        "model_dipakai": d.fitur_cuaca.map({"lengkap": "utama", "kosong": "cadangan"}),
        "y": d.y, "lo": d.lo.round(1), "hi": d.hi.round(1),
        "masuk": ((d.y >= d.lo) & (d.y <= d.hi)).astype(int),
        "meleset_atas": (d.y > d.hi).astype(int), "meleset_bawah": (d.y < d.lo).astype(int),
        "lebar": (d.hi - d.lo).round(1),
    })
    assert t.model_dipakai.notna().all()
    t[f"masuk_{JENDELA}_terakhir"] = t.masuk.rolling(JENDELA).sum().astype("Int64")
    t[f"cakupan_{JENDELA}_terakhir"] = (t.masuk.rolling(JENDELA).mean()).round(3)

    def ringkas(bag, x):
        return {"bagian": bag, "dari": x.minggu_target.iloc[0], "sampai": x.minggu_target.iloc[-1], "n": len(x),
                "minggu_masuk_rentang": int(x.masuk.sum()), "cakupan": round(x.masuk.mean(), 3),
                "meleset_atas": int(x.meleset_atas.sum()), "meleset_bawah": int(x.meleset_bawah.sum()),
                "lebar_rata2": round(x.lebar.mean(), 1), "minggu_cadangan": int((x.model_dipakai == "cadangan").sum())}
    r = pd.DataFrame([ringkas(f"{KUARTAL}_minggu_terakhir", t.tail(KUARTAL)), ringkas("semua", t)])

    keluar.mkdir(parents=True, exist_ok=True)
    t.to_csv(keluar / "cakupan_bergulir.csv", index=False)
    r.to_csv(keluar / "ringkas.csv", index=False)
    print(r.to_string(index=False))
    print(t[["minggu_target", "model_dipakai", "masuk", f"masuk_{JENDELA}_terakhir"]].tail(KUARTAL).to_string(index=False))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
