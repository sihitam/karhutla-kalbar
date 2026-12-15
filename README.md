# Peramalan Titik Panas Mingguan di Kalimantan Barat dengan Interval Prediksi

Proyek mata kuliah Data Science (PJ050, DS 3), S2 PJJ Informatika AMIKOM. Kelompok 5.
Status: model, rancangan, implementasi, dan pengujian sudah ada. Belum ditinjau seluruh kelompok; laporan menyusul.

## Tujuan
Memperkirakan jumlah titik panas minggu depan di Kalimantan Barat, lengkap dengan batas bawah dan batas atas
(rentang 80%), memakai hujan serta indeks El Niño (Niño 3.4) dan IOD (DMI).

## Cara menjalankan
```
pip install -r requirements.txt
python src/run_all.py                # model -> basis data -> dasbor (sekitar 1-2 menit)
python src/run_all.py --pengujian    # ditambah pengujian lanjutan (sekitar 1 menit lagi)
```
Lalu buka `hasil/dasbor.html` di browser. Tabel `data/tabel_mingguan.csv` sudah tersedia, jadi data mentah
tidak diperlukan untuk menjalankan model. Untuk membuat tabel itu dari nol, lihat bagian "Data".

## Aplikasi web

Empat halaman: **Minggu depan** (perkiraan, rentang 80%, tingkat siaga, model yang dipakai, batas penggunaan),
**Riwayat** (perbandingan dengan LightGBM conformal dan "sama dengan minggu ini", penanda minggu parah),
**Evaluasi 2026** (ukuran berhasil dan metrik per model), dan **Cara kerja**.
Perkiraan dan riwayat per tahun bisa diunduh sebagai CSV (pemisah koma, desimal titik).
Aplikasi hanya membaca `hasil/web/aplikasi.db`; tidak melatih atau menjalankan model.

Menjalankan di komputer sendiri:
```
pip install -r web/requirements.txt
streamlit run web/app.py
```
Lalu buka http://localhost:8501.

Memperbarui datanya (hanya bila hasil model berubah, misalnya setelah uji 2026):
```
pip install -r requirements_beku.txt
python src/09_siapkan_data_web.py
```
Skrip ini memakai model beku tanpa melatih ulang dan berhenti bila sha256 berkas beku berbeda. Commit `hasil/web/aplikasi.db` sesudahnya.

Deploy ke Streamlit Community Cloud:
1. Pastikan `web/` dan `hasil/web/aplikasi.db` sudah ada di GitHub.
2. Masuk ke https://share.streamlit.io dengan akun GitHub, lalu pilih **Create app**.
3. Isi repositori `sihitam/karhutla-kalbar`, branch `main`, dan berkas utama `web/app.py`.
4. Di **Advanced settings**, pilih Python 3.14 bila tersedia (versi yang diuji). Tidak ada kunci atau kata sandi yang perlu diisi.
5. Pilih **Deploy**. Server memasang `web/requirements.txt`, bukan `requirements.txt` di akar.

Sampai data 2026 masuk, halaman Minggu depan menampilkan minggu setelah data terakhir, yaitu 29 Des 2025 – 4 Jan 2026.

## Struktur
| Lokasi | Isi |
|---|---|
| `docs/rancangan.md` | Rancangan: konsep, contoh kasus, langkah, basis data, antarmuka, algoritma, temuan awal |
| `docs/pengujian.md` | Hasil pengujian: penyetelan, uji statistik, uji fitur, perkiraan 4 minggu, rentang 90% |
| `src/fitur.py` | Fitur perkiraan 1 minggu ke depan (tanpa kebocoran waktu) |
| `src/modelku.py` | Pembanding, SARIMAX, LightGBM quantile, LightGBM + conformal |
| `src/evaluasi.py` | MAE, RMSE, coverage, lebar rentang, pinball loss |
| `src/02_jalankan_model.py` | Uji bergulir 2022-2025 |
| `src/03_simpan_basis_data.py` | Simpan ke SQLite (`hasil/karhutla.db`) |
| `src/04_buat_dasbor.py` | Buat `hasil/dasbor.html` |
| `src/tuning.py` | Penyetelan parameter (hanya dari data latih) |
| `src/05_pengujian.py` | Pengujian lanjutan, keluaran di `hasil/pengujian/` |
| `docs/pembekuan_model.md` | Model beku untuk uji 2026: aturan, parameter, ambang, sha256 |
| `src/06_uji_anomali.py` | Uji anomali hujan sebagai fitur, keluaran di `hasil/anomali/` |
| `src/beku.py`, `src/07_bekukan_model.py` | Membekukan model ke `hasil/beku/` |
| `src/08_uji_beku.py` | Uji 2026 dengan model beku, tanpa melatih ulang (pustaka: `requirements_beku.txt`) |
| `src/09_siapkan_data_web.py` | Data aplikasi web dari model beku, keluaran `hasil/web/aplikasi.db` |
| `web/app.py`, `web/requirements.txt` | Aplikasi web (Streamlit) dan pustakanya |
| `src/01_bangun_tabel_mingguan.py` | Bangun tabel mingguan dari data mentah |
| `notebooks/01_data_dan_eksplorasi.ipynb` | Melihat data: deret, musiman, hubungan dengan hujan, Niño, IOD |
| `notebooks/02_model_dan_perkiraan.ipynb` | Menjalankan model, metrik, grafik perkiraan 2023 |
| `notebooks/03_pengujian.ipynb` | Menampilkan hasil pengujian dari `hasil/pengujian/` |
| `gee/hujan_mingguan_chirps3.js` | Skrip Earth Engine untuk hujan mingguan |
| `hasil/` | `prediksi.csv`, `metrik_*.csv`, `karhutla.db`, `dasbor.html` |

## Metode
- Perkiraan 1 minggu ke depan. Fitur: titik panas (log) 4 minggu terakhir, hujan, Niño 3.4 dan IOD berjeda 8 minggu
  (nilai bulanan baru diketahui setelah bulan selesai), penanda musim.
- Pembanding: minggu yang sama tahun lalu, dan sama dengan minggu ini.
- SARIMAX(1,0,1), LightGBM quantile (kuantil 10%, 50%, 90%), LightGBM + conformal prediction (kalibrasi 52 minggu).
- Masing-masing dengan dan tanpa data cuaca.
- Uji bergulir (expanding window): latih sampai akhir tahun sebelumnya, uji satu tahun (2022 sampai 2025). Tanpa pengacakan.

## Hasil awal (209 minggu uji, rentang 80%, parameter bawaan)
| Model | MAE | Masuk rentang |
|---|---|---|
| SARIMAX + cuaca | 343 | 83,7% |
| LightGBM conformal + cuaca | 373 | 79,4% |
| LightGBM quantile + cuaca | 364 | 65,6% |
| Minggu sama tahun lalu | 540 | tidak ada |

Quantile regression di bawah target 80%. Pada 10% minggu terparah, hampir semua cara turun. Pengaruh cuaca tidak seragam.
Penjelasan dan batasannya ada di `docs/rancangan.md` bagian 7.

## Menjalankan notebook di Google Colab

| Notebook | Colab |
|---|---|
| 01 Data dan eksplorasi | [![Buka di Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sihitam/karhutla-kalbar/blob/main/notebooks/01_data_dan_eksplorasi.ipynb) |
| 02 Model dan perkiraan | [![Buka di Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sihitam/karhutla-kalbar/blob/main/notebooks/02_model_dan_perkiraan.ipynb) |
| 03 Pengujian | [![Buka di Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sihitam/karhutla-kalbar/blob/main/notebooks/03_pengujian.ipynb) |

1. Klik tombol di tabel di atas (repositori harus publik).
2. Jalankan sel pertama. Colab memasang paket yang kurang lalu mengambil data dan skrip dari repositori ini (`REPO_URL` di sel itu; kosongkan bila ingin memakai salinan lain).
3. Jalankan sel berikutnya. Notebook 02 butuh sekitar satu menit. Bila repositori privat, Colab perlu token.

## Hasil pengujian (ringkas, rincian di `docs/pengujian.md`)
- Setelah penyetelan, LightGBM conformal + cuaca (MAE 352, masuk rentang 83,7%) tidak berbeda nyata dari SARIMAX + cuaca (MAE 343, 83,7%).
- Keduanya nyata lebih baik daripada "sama dengan minggu ini"; quantile regression tetap di bawah 80% (73,7%) dan nyata lebih rendah daripada conformal.
- Manfaat cuaca untuk MAE belum terbukti nyata; yang konsisten hanya rentang SARIMAX yang lebih sempit. Pada 10% minggu terparah, cuaca memperburuk LightGBM.
- Perkiraan 4 minggu: conformal + cuaca MAE 448 (pembanding 543), tetapi RMSE tidak lebih baik daripada pembanding.

## Data
| Berkas | Isi |
|---|---|
| `data/tabel_mingguan.csv` | **Tabel utama**: 365 minggu (Senin-Minggu, 2019-01-07 s.d. 2025-12-29) |
| `data/titik_panas_mingguan.csv` | Titik panas per minggu + Niño 3.4 + IOD |
| `data/hujan_mingguan_chirps3.csv` | Hujan mingguan (mm), hasil `gee/` |
| `data/mentah_indeks/` | Berkas asli Niño 3.4 (HadISST) dan DMI dari NOAA PSL |
| `data/mentah_firms/` | Taruh CSV mentah FIRMS di sini (tidak ikut git, 91 MB) |

Kolom `tabel_mingguan.csv`: `minggu_mulai`, `titik_panas`, `hari_kosong`, `nino34`, `iod_dmi`, `hujan_mm`.

Membuat ulang dari nol:
1. Unduh data titik panas dari [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/download/)
   (VIIRS NOAA-20, Indonesia, 2019-01-01 s.d. 2025-12-31), simpan di `data/mentah_firms/`.
2. Hujan: jalankan `gee/hujan_mingguan_chirps3.js` di Google Earth Engine, simpan CSV ke `data/hujan_mingguan_chirps3.csv`.
3. `python src/01_bangun_tabel_mingguan.py data/mentah_firms/<berkas>.csv`

Tabel uji 2026 (`data/tabel_uji_2026.csv`, 50 minggu 2025-12-29 s.d. 2026-12-13): unduh sesuai `specs/T3.md` bagian 3, lalu
`python src/10_bangun_tabel_uji_2026.py data/mentah_firms/2026/*.csv`. Hujan dari `gee/hujan_mingguan_uji_2026.js`,
indeks di `data/mentah_indeks_2026/`. Skrip lama tidak dipakai untuk 2026.

## Data besar (tidak ikut repositori)

Data mentah titik panas **NASA FIRMS VIIRS NOAA-20, seluruh Indonesia, 2019-2025** (1.126.534 baris, sekitar 91 MB) tidak disertakan
karena terlalu besar untuk Git (batas keras GitHub 100 MB per berkas). Folder `data/mentah_firms/` sengaja kosong dan dikecualikan oleh `.gitignore`.

- **Untuk menjalankan notebook dan skrip model, data mentah tidak diperlukan.** Semuanya memakai `data/tabel_mingguan.csv` (365 baris, sudah memuat titik panas Kalimantan Barat per minggu).
- **Untuk membangun ulang tabel dari nol:** unduh dari [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/download/) (VIIRS NOAA-20, Indonesia, 2019-01-01 s.d. 2025-12-31; perlu mendaftar), simpan di `data/mentah_firms/`, lalu jalankan `python src/01_bangun_tabel_mingguan.py data/mentah_firms/<berkas>.csv`. Tabel hasilnya harus sama dengan `data/tabel_mingguan.csv`.
- Jangan menambahkan berkas mentah itu ke Git. Bila perlu dibagikan, gunakan GitHub Releases atau tautan Drive.

## Keterbatasan
- Wilayah memakai **kotak kasar** (lat -3.1 s.d. 2.1, lon 108.6 s.d. 114.2), bukan batas provinsi.
- Hanya titik bertipe 0 (kebakaran vegetasi). Hari tanpa data satelit: 19-22 Jul 2023, 30 Sep 2023, 4-5 Feb 2024.
- Tahun parah hanya 2019 dan 2023; 2019 hanya dipakai sebagai data latih.
- Data latih awal pendek (147 minggu pada uji 2022). Parameter disetel dari data latih, tetapi setelah melihat hasil awal (risiko bias kecil, perlu disebut di laporan). Hanya satu tahun parah (2023) pada periode uji.
- Hujan: CHIRPS v3 (rnl), rata-rata titik darat dalam kotak, mm per minggu.

## Sumber data
NASA FIRMS (VIIRS NOAA-20); NOAA PSL (Niño 3.4 HadISST, Dipole Mode Index); UCSB Climate Hazards Center (CHIRPS v3).
