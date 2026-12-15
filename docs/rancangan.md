# Rancangan: Peramalan Titik Panas Mingguan di Kalimantan Barat dengan Interval Prediksi

Kelompok 5, Data Science (DS 3). Status: draf kerja, angka dari hasil awal (`hasil/`).
Susunan mengikuti rubrik RTM3: rancangan konseptual, contoh kasus, langkah penyelesaian,
rancangan basis data dan antarmuka, algoritma.

## 1. Rancangan konseptual

**Masalah.** Petugas penanggulangan kebakaran hutan dan lahan perlu tahu lebih awal kapan harus bersiaga.
Satu angka perkiraan tidak cukup, karena jumlah titik panas berubah tajam antar minggu dan antar tahun
(2019: 95.010 titik; 2020: 12.821 titik).

**Keluaran.** Untuk setiap minggu: perkiraan jumlah titik panas minggu depan, ditambah batas bawah dan
batas atas (rentang 80%).

**Kontribusi yang direncanakan** (dari tinjauan 4 penelitian):
1. Memeriksa seberapa sering angka sebenarnya masuk rentang (coverage), termasuk pada minggu terparah.
2. Memasukkan hujan serta indeks El Niño (Niño 3.4) dan IOD (DMI).
3. Membandingkan dua cara membuat rentang: quantile regression dan conformal prediction.

```mermaid
flowchart LR
  A[NASA FIRMS<br/>titik panas harian] --> D[Siapkan data mingguan<br/>Kalbar, tipe 0]
  B[CHIRPS v3<br/>hujan harian] --> D
  C[NOAA PSL<br/>Nino 3.4 dan IOD bulanan] --> D
  D --> E[Fitur 1 minggu ke depan<br/>lag, hujan, indeks berjeda]
  E --> F1[Pembanding]
  E --> F2[SARIMAX]
  E --> F3[LightGBM quantile]
  E --> F4[LightGBM conformal]
  F1 & F2 & F3 & F4 --> G[Uji bergulir 2022-2025]
  G --> H[(SQLite karhutla.db)]
  H --> I[Dasbor HTML]
  D --> J[Model beku<br/>SARIMAX utama dan cadangan]
  J --> K[(SQLite aplikasi.db)]
  G --> K
  K --> L[Aplikasi web Streamlit]
```

## 2. Contoh kasus (dari hasil nyata)

Pada akhir minggu **28 Agustus 2023**: titik panas minggu itu 4.980, hujan 8,4 mm, Niño 3.4 sekitar 1,6.
Pertanyaan: berapa titik panas minggu **4 September 2023**? Angka sebenarnya: **1.910**.

| Cara | Perkiraan | Rentang 80% | Angka sebenarnya masuk? |
|---|---|---|---|
| Minggu yang sama tahun lalu | 522 | tidak ada | tidak ada rentang |
| SARIMAX + cuaca | 1.714 | 314 sampai 9.350 | ya |
| LightGBM quantile + cuaca | 5.768 | 1.209 sampai 6.847 | ya |
| LightGBM conformal + cuaca | 4.281 | 432 sampai 42.326 | ya (rentang sangat lebar) |

Minggu **25 September 2023** (sebenarnya 4.424) memperlihatkan perbedaannya: angka sebenarnya melampaui batas atas SARIMAX (113 sampai 3.402) dan
quantile (871 sampai 3.441), sedangkan conformal (157 sampai 15.393) masih memuatnya,
dengan harga rentang yang jauh lebih lebar.

## 3. Langkah penyelesaian

1. **Siapkan data.** Saring titik panas tipe 0 di kotak Kalbar, jumlahkan per minggu Senin-Minggu (365 minggu,
   2019-01-07 s.d. 2025-12-29), tempelkan hujan mingguan, Niño 3.4, dan IOD.
2. **Bangun fitur.** Pada akhir minggu t: titik panas (log) minggu t sampai t-3 dan rata-rata 4 minggu, hujan minggu t
   serta rata-rata 4 dan 8 minggu, Niño 3.4 dan IOD berjeda 8 minggu, penanda musim (sinus dan kosinus pekan).
3. **Latih dan uji bergulir.** Untuk tiap tahun uji (2022 sampai 2025): latih dengan semua data sebelum tahun itu,
   uji pada tahun tersebut. Data tidak pernah diacak.
4. **Bandingkan cara.** Pembanding, SARIMAX, LightGBM quantile, LightGBM conformal; masing-masing dengan dan tanpa cuaca.
5. **Nilai.** MAE, RMSE, coverage, lebar rentang, pinball loss; terpisah untuk 10% minggu terparah.
6. **Simpan dan tampilkan.** Hasil uji masuk SQLite dan dasbor HTML. Perkiraan model beku dan riwayatnya masuk `aplikasi.db`, lalu aplikasi web.

## 4. Rancangan basis data

### 4.1 Aplikasi web (SQLite: `hasil/web/aplikasi.db`)

```mermaid
erDiagram
  minggu    |o--o{ perkiraan : "minggu_mulai = minggu_target"
  perkiraan }o--o{ metrik    : "jenis = periode, model"
  perkiraan |o--o| pantau_cakupan : "minggu_target (uji_2026, SARIMAX)"
  minggu { int minggu_mulai PK "Unix timestamp, UTC"
           int titik_panas
           int hari_kosong
           real hujan_mm
           real nino34
           real iod_dmi
           int tanpa_type }
  perkiraan { text jenis PK
              text model PK
              int minggu_target PK "Unix timestamp, UTC"
              text model_dipakai
              real perkiraan
              real batas_bawah
              real batas_atas
              text siaga_perkiraan
              text siaga_batas_atas
              real nilai_asli
              text siaga_aktual
              int minggu_parah }
  metrik { text periode PK
           text bagian PK
           text model PK
           int n
           real mae
           real cakupan
           int minggu_masuk_rentang
           real lebar_rata2 }
  info { text kunci PK
         text nilai }
  pantau_cakupan { int minggu_target PK "Unix timestamp, UTC"
                   text model_dipakai
                   int masuk
                   int meleset_atas
                   int meleset_bawah
                   int masuk_8_terakhir
                   real cakupan_8_terakhir }
  ukuran_berhasil { text ukuran PK
                    int terpenuhi
                    text nilai
                    real selisih
                    real ci95_bawah
                    real ci95_atas
                    text jenis_ukuran
                    real nilai_model
                    real nilai_pembanding
                    int minggu_masuk
                    int n
                    real p_kupiec }
```

Definisi lengkap ada di `src/09_siapkan_data_web.py`.

- **Waktu.** `minggu_mulai` dan `minggu_target` adalah detik Unix pada Senin 00.00 UTC, misalnya 1766966400 = 29 Des 2025.
  Aplikasi menampilkannya sebagai tanggal biasa, selalu dalam UTC.
- **`jenis`:** `minggu_depan` (satu baris, `nilai_asli` kosong), `uji_2022_2025`, dan `uji_2026` (terisi setelah T3).
- **`model_dipakai`:** `utama` atau `cadangan`; kosong untuk model pembanding.
- **Hubungan antar tabel** tidak dipasang sebagai kunci asing, karena minggu yang diperkirakan belum punya baris di `minggu`.
- **`metrik`** merangkum banyak baris `perkiraan`; `bagian` bernilai `semua` atau `minggu_parah`, dan untuk `uji_2026` juga
  `model_utama`, `cadangan`, dan `tanpa_minggu_bertanda_type`.
- **`pantau_cakupan`** (T3): satu baris per minggu uji 2026 untuk model SARIMAX gabungan, disalin dari `hasil/uji_2026_pantau/`.
  `masuk_8_terakhir` kosong untuk tujuh minggu pertama. Hanya dipantau; tidak dipakai mengubah model.
- **`ukuran_berhasil`** (T3): tiga ukuran berhasil uji 2026 dari `hasil/uji_2026/ukuran_berhasil.csv`; untuk dua ukuran MAE,
  selisih dan CI 95% bootstrap dari `uji_bootstrap.csv`. Kedua tabel kosong sebelum uji 2026.
  Kolom angka (T4): `jenis_ukuran` (`cakupan` atau `mae`), `nilai_model` (cakupan atau MAE SARIMAX), `nilai_pembanding`
  (target 0,80 atau MAE pembanding), dan khusus baris cakupan `minggu_masuk`, `n`, `p_kupiec`. Semuanya disalin dari
  `metrik.csv` dan `uji_cakupan.csv`, lalu dicocokkan dengan teks `nilai`. CI cakupan tidak dihitung, karena ukuran itu
  dinilai dengan uji Kupiec yang ditetapkan sebelum uji.
- **`info`** berdiri sendiri: ambang siaga, minggu data terakhir, data cuaca yang kosong, sha256 manifes model beku, dan waktu dibuat.

### 4.2 Hasil uji awal (SQLite: `hasil/karhutla.db`)

Dipakai `hasil/dasbor.html`, tidak dibaca aplikasi web. Tanggal di sini masih berupa teks.

```mermaid
erDiagram
  minggu ||--o{ prediksi : "minggu_target"
  model  ||--o{ prediksi : "model_nama"
  model  ||--o{ metrik   : "model_nama"
  minggu { text minggu_mulai PK
           int titik_panas
           int hari_kosong
           real nino34
           real iod_dmi
           real hujan_mm }
  model { text nama PK
          text keluarga
          int pakai_cuaca
          text cara_rentang }
  prediksi { int id PK
             text model_nama FK
             text minggu_target FK
             int tahun_uji
             real nilai_asli
             real perkiraan
             real batas_bawah
             real batas_atas }
  metrik { text model_nama FK
           text cakupan
           int tahun
           int n
           real mae
           real rmse
           real coverage
           real lebar_rata2
           real pinball_10_90 }
```

Definisi lengkap ada di `src/03_simpan_basis_data.py`. Kolom `cakupan` bernilai `total`, `tahun`, atau `minggu_parah`.

## 5. Rancangan antarmuka (aplikasi web `web/app.py`)

Empat halaman dengan menu di atas (di HP menjadi menu samping).

```
+--------------------------------------------------------------+
| [Minggu depan]  Riwayat  Evaluasi 2026  Cara kerja           |
+--------------------------------------------------------------+
| Perkiraan minggu depan (judul berubah bila sudah lewat)      |
| 29 Des 2025 – 4 Jan 2026        data terakhir 28 Des 2025    |
| [peringatan bila minggu itu sudah lewat]                     |
| [Tingkat siaga]  [Perkiraan titik panas]  [Rentang 80%]      |
| Tingkat siaga pada batas atas rentang                        |
| Model yang dipakai: Utama (dengan cuaca) / Cadangan          |
| [Batas penggunaan: bukan peringatan resmi, minggu parah,     |
|  model cadangan, hasil uji 2026; angka dari aplikasi.db]     |
| Grafik 12 minggu terakhir + perkiraan dan rentangnya         |
| > Lihat sebagai tabel                                        |
| Catatan ambang siaga dan wilayah                             |
| [Unduh perkiraan (CSV)]  cara membuka di Excel               |
+--------------------------------------------------------------+

+--------------------------------------------------------------+
|  Minggu depan  [Riwayat]  Evaluasi 2026  Cara kerja          |
+--------------------------------------------------------------+
| Tahun [v]   Minggu [v]          keterangan periode uji       |
| Bandingkan dengan: (LightGBM conformal) (Sama dengan mg ini) |
| [Angka asli]  [Perkiraan]  [Rentang 80%]                     |
| Masuk rentang atau tidak, tingkat siaga, model yang dipakai, |
| pembanding, tanda bila ada hari tanpa data satelit           |
| Grafik satu tahun: SARIMAX dan pitanya, pembanding sebagai   |
| garis, segitiga = minggu parah, garis tegak = minggu dipilih |
| Definisi minggu parah periode ini                            |
| Tabel MAE dan masuk rentang ketiga model, tahun ini saja     |
| Uji 2026: pantauan cakupan 8 minggu terakhir (grafik)        |
| > Lihat sebagai tabel                                        |
| [Unduh riwayat <tahun> (CSV)]  cara membuka di Excel         |
+--------------------------------------------------------------+

+--------------------------------------------------------------+
|  Minggu depan  Riwayat  [Evaluasi 2026]  Cara kerja          |
+--------------------------------------------------------------+
| Periode uji, model beku, ukuran ditetapkan sebelum uji       |
| Tabel ukuran berhasil: status, nilai, selisih, CI 95%        |
| Ringkasan per model: MAE, masuk rentang, lebar rentang       |
| Hasil model utama, cadangan, tanpa minggu bertanda           |
| Kelemahan pada minggu parah, ketepatan tingkat siaga         |
| (sebelum uji 2026: "belum dijalankan")                       |
+--------------------------------------------------------------+

+--------------------------------------------------------------+
|  Minggu depan  Riwayat  Evaluasi 2026  [Cara kerja]          |
+--------------------------------------------------------------+
| Diagram alur: pengumpulan data sampai evaluasi               |
| Model utama, cadangan, dan tingkat siaga                     |
| Evaluasi 2022-2025: tabel MAE, masuk rentang, lebar rentang  |
| Kelemahan pada minggu parah: tabel dan ketepatan siaga       |
| Tautan ke halaman Evaluasi 2026                              |
| Keterbatasan lain, sumber data                               |
+--------------------------------------------------------------+
```

Pengguna: petugas dan pengambil keputusan. Bahasa sehari-hari; istilah teknis hanya di halaman Cara kerja.
Dasbor lama `hasil/dasbor.html` tetap ada sebagai ringkasan uji awal (209 minggu).

## 6. Algoritma (ringkas)

```
untuk tahun Y dalam [2022, 2023, 2024, 2025]:
    latih = baris dengan minggu_target < 1 Jan Y ; uji = baris pada tahun Y
    # Cara A: LightGBM quantile
    untuk tau dalam [0.1, 0.5, 0.9]: model_tau = LGBM(objective=quantile, alpha=tau).fit(latih)
    rentang = [Q0.1, Q0.9] diurutkan, perkiraan = Q0.5
    # Cara B: LightGBM + conformal
    inti, kalibrasi = latih[:-52], latih[-52:]
    model = LGBM(objective=l2).fit(inti)
    sisa  = |z_kalibrasi - model(kalibrasi)|        # z = log(1 + titik panas)
    q     = kuantil ke-ceil((n+1)*0.8)/n dari sisa
    rentang = [model(uji) - q, model(uji) + q]
    # SARIMAX(1,0,1) dengan peubah luar; perkiraan 1 langkah, parameter dari data latih
    balik ke skala asli: expm1, batas bawah tidak kurang dari 0
```

## 7. Temuan awal dan keterbatasan

Ringkasan (209 minggu uji, rentang 80%, lihat `hasil/metrik_total.csv`):

| Model | MAE | Coverage |
|---|---|---|
| SARIMAX + cuaca | 343 | 83,7% |
| LightGBM conformal + cuaca | 373 | 79,4% |
| LightGBM quantile + cuaca | 364 | 65,6% |
| Minggu sama tahun lalu | 540 | tidak ada |

- Quantile regression **kurang dari target 80%** (66% sampai 70%), sedangkan SARIMAX dan conformal mendekati atau
  melewati 80%. Pada 10% minggu terparah, coverage turun untuk semua cara (33% sampai 76%).
- Pengaruh cuaca **tidak seragam**. MAE membaik dengan cuaca pada ketiga cara (SARIMAX 353 ke 343, quantile 373 ke 364,
  conformal 387 ke 373), tetapi RMSE quantile justru memburuk (934 ke 990). Pada 10% minggu terparah, coverage dengan cuaca
  lebih rendah untuk kedua cara LightGBM dan lebih tinggi untuk SARIMAX. Belum cukup bukti untuk menyimpulkan cuaca
  selalu membantu.
- Rentang conformal lebih lebar daripada SARIMAX (rata-rata 1.643 vs 1.135 titik), jadi coverage yang baik dibayar
  dengan rentang lebih lebar.
- Keterbatasan: wilayah berupa kotak kasar; hanya 4 tahun uji dengan satu tahun parah (2023); data latih awal hanya
  147 minggu; parameter model belum disetel; satu kali pembagian waktu, tanpa uji signifikansi (keadaan saat rancangan ditulis; penyetelan dan uji signifikansi dilakukan kemudian, lihat `docs/pengujian.md`).
