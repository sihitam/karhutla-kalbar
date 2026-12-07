"""Pengujian lanjutan (Minggu 14, bagian pengujian):
  1. penyetelan parameter (hanya dari data latih), dibandingkan dengan pengaturan awal
  2. uji cakupan (Kupiec, Christoffersen) dan selisih antar model (bootstrap blok)
  3. uji tiap fitur (hujan, Nino 3.4, IOD)
  4. perkiraan 4 minggu ke depan
  5. rentang 90% sebagai uji kepekaan

Pakai: python src/05_pengujian.py     (keluaran di hasil/pengujian/)
"""
import sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import xlogy
from scipy.stats import chi2
sys.path.insert(0, str(Path(__file__).parent))
import fitur, modelku, evaluasi, tuning

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "hasil/pengujian"
TAHUN = [2022, 2023, 2024, 2025]
SEED = 20261207


def jalankan(f, h, spek, tahun=TAHUN):
    """spek: nama -> fungsi(latih, uji) -> (p, lo, hi). Latih hanya memakai target yang sudah diketahui
    saat perkiraan pertama dibuat (target <= minggu asal pertama = minggu_target pertama - h minggu)."""
    th = f.minggu_target.dt.year
    baris, param = [], []
    for Y in tahun:
        uji = f[th == Y].reset_index(drop=True)
        t0 = uji.minggu_target.min() - pd.Timedelta(weeks=h)
        latih = f[f.minggu_target <= t0].reset_index(drop=True)
        assert latih.minggu_target.max() < uji.minggu_target.min()
        hasil = dict(modelku.pembanding(uji))
        for nama, fn in spek.items():
            r = fn(latih, uji)
            if len(r) == 4: *r, info = r; param.append({"model": nama, "tahun": Y, "h": h, **info})
            hasil[nama] = tuple(r)
        for nama, (p, lo, hi) in hasil.items():
            baris.append(pd.DataFrame({"model": nama, "tahun": Y, "minggu_target": uji.minggu_target,
                                       "y": uji.y, "p": p, "lo": lo, "hi": hi}))
    return pd.concat(baris, ignore_index=True), pd.DataFrame(param)


def parah(pred, q=0.90):
    ambang = pred.groupby("minggu_target").y.first().quantile(q)
    return pred[pred.y >= ambang]


# ---------- spesifikasi model ----------
def spek_setel():
    def sar(cols):
        def fn(a, b):
            o, _ = tuning.pilih_orde(a, cols); return (*modelku.sarimax(a, b, cols, order=o), {"orde": str(o)})
        return fn
    def qr(cols):
        def fn(a, b):
            p, g, _ = tuning.pilih_quantile(a, cols); return (*modelku.lgbm_quantile(a, b, cols, param=p), g)
        return fn
    def cp(cols):
        def fn(a, b):
            p, g, _ = tuning.pilih_titik(a, cols); return (*modelku.lgbm_conformal(a, b, cols, param=p), g)
        return fn
    S, D, C = modelku.SEMUA, modelku.DASAR, fitur.KOLOM_CUACA
    return {"SARIMAX_cuaca": sar(C), "SARIMAX_tanpa_cuaca": sar([]),
            "LGBM_quantile_cuaca": qr(S), "LGBM_quantile_tanpa_cuaca": qr(D),
            "LGBM_conformal_cuaca": cp(S), "LGBM_conformal_tanpa_cuaca": cp(D)}


def spek_ablasi():
    kel = fitur.KELOMPOK
    varian = {"tanpa": [], "hujan": kel["hujan"], "nino": kel["nino"], "iod": kel["iod"], "semua": fitur.KOLOM_CUACA}
    s = {}
    for v, c in varian.items():
        s[f"SARIMAX|{v}"] = (lambda a, b, c=c: modelku.sarimax(a, b, c))
        s[f"LGBM_quantile|{v}"] = (lambda a, b, c=c: modelku.lgbm_quantile(a, b, modelku.DASAR + c))
        s[f"LGBM_conformal|{v}"] = (lambda a, b, c=c: modelku.lgbm_conformal(a, b, modelku.DASAR + c))
    return s


# ---------- uji statistik ----------
def uji_cakupan(pred, alpha=evaluasi.ALPHA):
    out = []
    for m, d in pred[pred.lo.notna()].groupby("model"):
        d = d.sort_values("minggu_target"); kena = ((d.y >= d.lo) & (d.y <= d.hi)).astype(int).values
        n, x = len(kena), int((1 - kena).sum()); p = alpha
        ph = x / n
        lr_pof = -2 * (xlogy(n - x, 1 - p) + xlogy(x, p)) + 2 * (xlogy(n - x, 1 - ph) + xlogy(x, ph))
        a, b = kena[:-1], kena[1:]                       # 1 = kena, 0 = meleset
        n00, n01, n10, n11 = [int(((a == i) & (b == j)).sum()) for i in (0, 1) for j in (0, 1)]
        pi01, pi11 = n01 / max(n00 + n01, 1), n11 / max(n10 + n11, 1)
        pi = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)
        ll1 = xlogy(n00, 1 - pi01) + xlogy(n01, pi01) + xlogy(n10, 1 - pi11) + xlogy(n11, pi11)
        ll0 = xlogy(n00 + n10, 1 - pi) + xlogy(n01 + n11, pi)
        lr_ind = -2 * (ll0 - ll1)
        out.append({"model": m, "n": n, "meleset": x, "coverage": 1 - ph, "target": 1 - alpha,
                    "p_kupiec": chi2.sf(lr_pof, 1), "p_independen": chi2.sf(lr_ind, 1),
                    "p_bersyarat": chi2.sf(lr_pof + lr_ind, 2), "meleset_beruntun": n00})
    return pd.DataFrame(out).round(4)


def bootstrap(pred, pasangan, B=2000, L=8, seed=SEED):
    """Selisih rata-rata antar dua model pada minggu uji yang sama. Bootstrap blok bergerak (blok 8 minggu)."""
    rng = np.random.default_rng(seed)
    w = {}
    for m, d in pred.groupby("model"):
        d = d.sort_values("minggu_target").set_index("minggu_target")
        w[m] = pd.DataFrame({"ae": (d.y - d.p).abs(), "kena": ((d.y >= d.lo) & (d.y <= d.hi)).astype(float), "lebar": d.hi - d.lo})
    n = len(next(iter(w.values())))
    nb = int(np.ceil(n / L)); out = []
    idx = np.concatenate([(rng.integers(0, n - L + 1, size=(B, nb))[:, :, None] + np.arange(L)) .reshape(B, -1)[:, :n]], axis=0)
    for a, b, ukuran in pasangan:
        if ukuran != "ae" and (w[a][ukuran].isna().any() or w[b][ukuran].isna().any()): continue
        sel = (w[a][ukuran].values - w[b][ukuran].values)
        bs = sel[idx].mean(axis=1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out.append({"model_A": a, "model_B": b, "ukuran": {"ae": "MAE", "kena": "coverage", "lebar": "lebar"}[ukuran],
                    "selisih_A_minus_B": sel.mean(), "ci95_bawah": lo, "ci95_atas": hi, "tanda_pasti": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(out).round(4)


def main():
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    f1 = fitur.bangun(fitur.muat(ROOT / "data/tabel_mingguan.csv"))
    dasar = pd.read_csv(ROOT / "hasil/prediksi.csv", parse_dates=["minggu_target"])

    # 1. penyetelan
    setel, par = jalankan(f1, 1, spek_setel())
    setel = setel[~setel.model.str.startswith("naive")]
    par.to_csv(OUT / "parameter_terpilih.csv", index=False)
    setel.to_csv(OUT / "prediksi_setel.csv", index=False, float_format="%.2f")
    a = evaluasi.tabel(dasar[~dasar.model.str.startswith("naive")]).assign(versi="awal")
    b = evaluasi.tabel(setel).assign(versi="setel")
    pa = evaluasi.tabel(parah(dasar[~dasar.model.str.startswith("naive")])).assign(versi="awal", cakupan="minggu_parah")
    pb = evaluasi.tabel(parah(setel)).assign(versi="setel", cakupan="minggu_parah")
    pd.concat([a.assign(cakupan="total"), b.assign(cakupan="total"), pa, pb]).round(3).to_csv(OUT / "metrik_setel_vs_awal.csv", index=False)
    print("1 setel", round(time.time() - t0))

    # 2. uji statistik (pada model pengaturan awal dan setel)
    for nama, p in (("awal", dasar), ("setel", pd.concat([setel, dasar[dasar.model.str.startswith("naive")]]))):
        uji_cakupan(p).to_csv(OUT / f"uji_cakupan_{nama}.csv", index=False)
        pas = [("SARIMAX_cuaca", "naive_minggu_ini", "ae"), ("LGBM_conformal_cuaca", "naive_minggu_ini", "ae"),
               ("LGBM_conformal_cuaca", "SARIMAX_cuaca", "ae"), ("LGBM_conformal_cuaca", "SARIMAX_cuaca", "kena"),
               ("LGBM_conformal_cuaca", "SARIMAX_cuaca", "lebar"), ("LGBM_quantile_cuaca", "LGBM_conformal_cuaca", "kena")]
        for m in ("SARIMAX", "LGBM_quantile", "LGBM_conformal"):
            pas += [(f"{m}_cuaca", f"{m}_tanpa_cuaca", u) for u in ("ae", "kena", "lebar")]
        bootstrap(p, pas).to_csv(OUT / f"uji_bootstrap_{nama}.csv", index=False)
    print("2 uji", round(time.time() - t0))

    # 3. ablasi fitur
    abl, _ = jalankan(f1, 1, spek_ablasi())
    abl = abl[~abl.model.str.startswith("naive")]
    t = evaluasi.tabel(abl); t[["metode", "fitur"]] = t.model.str.split("|", expand=True)
    t2 = evaluasi.tabel(parah(abl)); t2[["metode", "fitur"]] = t2.model.str.split("|", expand=True)
    pd.concat([t.assign(cakupan="total"), t2.assign(cakupan="minggu_parah")]).drop(columns="model").round(3).to_csv(OUT / "metrik_ablasi.csv", index=False)
    print("3 ablasi", round(time.time() - t0))

    # 4. horizon 4 minggu (SARIMAX tidak dipakai: perkiraan 1 langkah tidak sah untuk h>1)
    f4 = fitur.bangun(fitur.muat(ROOT / "data/tabel_mingguan.csv"), h=4)
    s4 = {k: v for k, v in modelku.MODEL.items() if not k.startswith("SARIMAX")}
    h4, _ = jalankan(f4, 4, s4)
    h4.to_csv(OUT / "prediksi_h4.csv", index=False, float_format="%.2f")
    pd.concat([evaluasi.tabel(h4).assign(cakupan="total"), evaluasi.tabel(parah(h4)).assign(cakupan="minggu_parah")]).round(3).to_csv(OUT / "metrik_horizon4.csv", index=False)
    print("4 h4", round(time.time() - t0))

    # 5. rentang 90%
    s90 = {"SARIMAX_cuaca": lambda a, b: modelku.sarimax(a, b, fitur.KOLOM_CUACA, alpha=0.10),
           "LGBM_quantile_cuaca": lambda a, b: modelku.lgbm_quantile(a, b, modelku.SEMUA, alpha=0.10),
           "LGBM_conformal_cuaca": lambda a, b: modelku.lgbm_conformal(a, b, modelku.SEMUA, alpha=0.10)}
    r90, _ = jalankan(f1, 1, s90); r90 = r90[~r90.model.str.startswith("naive")]
    pd.concat([evaluasi.tabel(r90, alpha=0.10).assign(cakupan="total"),
               evaluasi.tabel(parah(r90), alpha=0.10).assign(cakupan="minggu_parah")]).round(3).to_csv(OUT / "metrik_rentang90.csv", index=False)
    print("5 r90", round(time.time() - t0))


if __name__ == "__main__":
    main()
