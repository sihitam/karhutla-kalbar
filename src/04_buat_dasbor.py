"""Buat dasbor HTML mandiri (hasil/dasbor.html) dari basis data hasil/karhutla.db."""
import base64, io, sqlite3, sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WARNA = {"asli": "#222222", "sar": "#c8501e", "cp": "#1f6f5c"}
NAMA = {"SARIMAX_cuaca": "SARIMAX + cuaca", "SARIMAX_tanpa_cuaca": "SARIMAX tanpa cuaca",
        "LGBM_quantile_cuaca": "LightGBM quantile + cuaca", "LGBM_quantile_tanpa_cuaca": "LightGBM quantile tanpa cuaca",
        "LGBM_conformal_cuaca": "LightGBM conformal + cuaca", "LGBM_conformal_tanpa_cuaca": "LightGBM conformal tanpa cuaca",
        "naive_minggu_sama_tahun_lalu": "Minggu sama tahun lalu", "naive_minggu_ini": "Sama dengan minggu ini"}


def png(fig):
    b = io.BytesIO(); fig.savefig(b, format="png", dpi=110, bbox_inches="tight"); plt.close(fig)
    return base64.b64encode(b.getvalue()).decode()


def grafik_rentang(p, model, warna, judul):
    d = p[p.model == model].sort_values("minggu_target")
    f, a = plt.subplots(figsize=(10, 3.4))
    a.fill_between(d.minggu_target, d.lo + 1, d.hi + 1, color=warna, alpha=.25, label="rentang perkiraan 80%")
    a.plot(d.minggu_target, d.p + 1, color=warna, lw=1.4, label="perkiraan")
    a.plot(d.minggu_target, d.y + 1, color=WARNA["asli"], lw=1, label="angka sebenarnya")
    a.set_yscale("log"); a.set_ylabel("titik panas (skala log)"); a.set_title(judul, loc="left", fontsize=11)
    a.legend(frameon=False, fontsize=8, ncol=3, loc="upper left"); a.spines[["top", "right"]].set_visible(False)
    return png(f)


def grafik_cakupan(m):
    d = m[(m.cakupan == "total") & m.coverage.notna()].sort_values("coverage")
    f, a = plt.subplots(figsize=(6.5, 3))
    a.barh([NAMA[x] for x in d.model_nama], d.coverage * 100, color="#6b7f99")
    a.axvline(80, color="#c8501e", ls="--", lw=1); a.text(80.5, -0.45, "target 80%", color="#c8501e", fontsize=8)
    a.set_xlim(0, 100); a.set_xlabel("% minggu di mana angka sebenarnya masuk rentang"); a.spines[["top", "right"]].set_visible(False)
    return png(f)


def tabel(df, kol):
    fm = {"mae": "{:,.0f}", "rmse": "{:,.0f}", "lebar_rata2": "{:,.0f}", "pinball_10_90": "{:,.0f}", "coverage": "{:.1f}"}
    fmt = {k: (lambda v, f=f: f.format(v)) for k, f in fm.items()}
    return df[kol].rename(columns={"model_nama": "Model", "n": "Jumlah minggu", "mae": "Rata-rata selisih (MAE)",
                                   "rmse": "RMSE", "coverage": "Masuk rentang (%)", "lebar_rata2": "Lebar rentang rata-rata",
                                   "pinball_10_90": "Pinball loss"}).to_html(index=False, classes="t", border=0, na_rep="–", formatters={ {"mae":"Rata-rata selisih (MAE)","rmse":"RMSE","coverage":"Masuk rentang (%)","lebar_rata2":"Lebar rentang rata-rata","pinball_10_90":"Pinball loss"}[k]: v for k, v in fmt.items() })


def main(root=ROOT):
    root = Path(root); c = sqlite3.connect(root / "hasil/karhutla.db")
    p = pd.read_sql("SELECT model_nama model, tahun_uji tahun, minggu_target, nilai_asli y, perkiraan p, batas_bawah lo, batas_atas hi FROM prediksi", c, parse_dates=["minggu_target"])
    m_raw = pd.read_sql("SELECT * FROM metrik", c); c.close()
    m = m_raw.assign(model_nama=m_raw.model_nama.map(NAMA))
    g1 = grafik_rentang(p, "SARIMAX_cuaca", WARNA["sar"], "SARIMAX + cuaca: perkiraan 1 minggu ke depan, 2022-2025")
    g2 = grafik_rentang(p, "LGBM_conformal_cuaca", WARNA["cp"], "LightGBM + conformal + cuaca: perkiraan 1 minggu ke depan, 2022-2025")
    g3 = grafik_cakupan(m_raw)
    def ringkas(cak):
        d = m[m.cakupan == cak].copy(); d["coverage"] = d.coverage * 100
        return d
    tot = ringkas("total"); par = ringkas("minggu_parah")
    kol = ["model_nama", "n", "mae", "rmse", "coverage", "lebar_rata2", "pinball_10_90"]
    html = f"""<!doctype html><html lang="id"><meta charset="utf-8"><title>Perkiraan Titik Panas Kalbar</title>
<style>body{{font:15px/1.5 system-ui,Segoe UI,Arial;max-width:980px;margin:24px auto;padding:0 16px;color:#222}}
h1{{font-size:22px}}h2{{font-size:17px;margin-top:28px}}img{{max-width:100%}}
.t{{border-collapse:collapse;font-size:13px}}.t th,.t td{{padding:4px 8px;border-bottom:1px solid #ddd;text-align:right}}.t th:first-child,.t td:first-child{{text-align:left}}
.cat{{background:#fff6e5;border-left:4px solid #c8501e;padding:8px 12px;font-size:13px}}</style>
<h1>Perkiraan Titik Panas Mingguan di Kalimantan Barat</h1>
<p>Kelompok 5, Data Science (DS 3). Perkiraan satu minggu ke depan, diuji bergulir pada 2022-2025 (209 minggu).</p>
<div class="cat">Hasil awal dari data 2019-2025. Wilayah memakai kotak kasar, bukan batas provinsi, dan hanya ada dua tahun kebakaran parah (2019, 2023). Angka di sini belum final.</div>
<h2>Seberapa sering angka sebenarnya masuk rentang?</h2><img src="data:image/png;base64,{g3}">
<h2>Perkiraan dan rentangnya</h2><img src="data:image/png;base64,{g1}"><img src="data:image/png;base64,{g2}">
<h2>Semua minggu uji</h2>{tabel(tot, kol)}
<h2>Hanya 10% minggu paling parah</h2>{tabel(par, kol)}
<p style="font-size:12px;color:#666">Sumber data: NASA FIRMS (VIIRS NOAA-20), CHIRPS v3 (UCSB CHC), Niño 3.4 dan DMI (NOAA PSL).</p></html>"""
    (root / "hasil/dasbor.html").write_text(html, encoding="utf-8")
    print("dasbor.html", len(html) // 1024, "KB")


if __name__ == "__main__":
    main(*sys.argv[1:2])
