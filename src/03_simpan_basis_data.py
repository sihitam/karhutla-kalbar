"""Simpan tabel mingguan, daftar model, perkiraan, dan metrik ke SQLite (hasil/karhutla.db)."""
import sqlite3, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SKEMA = """
DROP TABLE IF EXISTS metrik; DROP TABLE IF EXISTS prediksi; DROP TABLE IF EXISTS model; DROP TABLE IF EXISTS minggu;
CREATE TABLE minggu (
  minggu_mulai TEXT PRIMARY KEY, titik_panas INTEGER NOT NULL, hari_kosong INTEGER NOT NULL,
  nino34 REAL, iod_dmi REAL, hujan_mm REAL);
CREATE TABLE model (
  nama TEXT PRIMARY KEY, keluarga TEXT NOT NULL, pakai_cuaca INTEGER NOT NULL, cara_rentang TEXT);
CREATE TABLE prediksi (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  model_nama TEXT NOT NULL REFERENCES model(nama), minggu_target TEXT NOT NULL REFERENCES minggu(minggu_mulai),
  tahun_uji INTEGER NOT NULL, nilai_asli REAL NOT NULL, perkiraan REAL NOT NULL,
  batas_bawah REAL, batas_atas REAL);
CREATE INDEX ix_prediksi ON prediksi(model_nama, minggu_target);
CREATE TABLE metrik (
  model_nama TEXT NOT NULL REFERENCES model(nama), cakupan TEXT NOT NULL, tahun INTEGER,
  n INTEGER, mae REAL, rmse REAL, coverage REAL, lebar_rata2 REAL, pinball_10_90 REAL);
"""
INFO = {  # nama: (keluarga, pakai_cuaca, cara_rentang)
    "naive_minggu_sama_tahun_lalu": ("pembanding", 0, None), "naive_minggu_ini": ("pembanding", 0, None),
    "SARIMAX_cuaca": ("SARIMAX", 1, "bawaan model"), "SARIMAX_tanpa_cuaca": ("SARIMAX", 0, "bawaan model"),
    "LGBM_quantile_cuaca": ("LightGBM", 1, "quantile regression"), "LGBM_quantile_tanpa_cuaca": ("LightGBM", 0, "quantile regression"),
    "LGBM_conformal_cuaca": ("LightGBM", 1, "conformal prediction"), "LGBM_conformal_tanpa_cuaca": ("LightGBM", 0, "conformal prediction"),
}


def main(root=ROOT):
    root = Path(root); db = root / "hasil/karhutla.db"
    if db.exists(): db.unlink()
    c = sqlite3.connect(db); c.executescript(SKEMA)
    t = pd.read_csv(root / "data/tabel_mingguan.csv")
    c.executemany("INSERT INTO minggu VALUES (?,?,?,?,?,?)", t[["minggu_mulai", "titik_panas", "hari_kosong", "nino34", "iod_dmi", "hujan_mm"]].values.tolist())
    c.executemany("INSERT INTO model VALUES (?,?,?,?)", [(k, *v) for k, v in INFO.items()])
    p = pd.read_csv(root / "hasil/prediksi.csv")
    p["minggu_target"] = p.minggu_target.str[:10]
    p = p.astype(object).where(p.notna(), None)
    c.executemany("INSERT INTO prediksi (model_nama,minggu_target,tahun_uji,nilai_asli,perkiraan,batas_bawah,batas_atas) VALUES (?,?,?,?,?,?,?)",
                  p[["model", "minggu_target", "tahun", "y", "p", "lo", "hi"]].values.tolist())
    for nama, cak in [("metrik_total", "total"), ("metrik_per_tahun", "tahun"), ("metrik_minggu_parah", "minggu_parah")]:
        m = pd.read_csv(root / f"hasil/{nama}.csv")
        if "tahun" not in m: m["tahun"] = None
        m = m.astype(object).where(m.notna(), None)
        c.executemany("INSERT INTO metrik VALUES (?,?,?,?,?,?,?,?,?)",
                      [(r.model, cak, r.tahun, r.n, r.MAE, r.RMSE, r.coverage, r.lebar_rata2, r.pinball_10_90) for r in m.itertuples()])
    c.commit()
    for tb in ("minggu", "model", "prediksi", "metrik"):
        print(tb, c.execute(f"SELECT COUNT(*) FROM {tb}").fetchone()[0])
    c.close()


if __name__ == "__main__":
    main(*sys.argv[1:2])
