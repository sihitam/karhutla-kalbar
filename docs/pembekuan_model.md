# Pembekuan model

Status: **model dibekukan 15 Des 2026** (commit `2cff2f3`). Data 2026 diunduh 15 Des 2026 dan di-commit (`a1a355e`) sebelum uji; uji 2026 dijalankan sekali (bagian 10).
Aturan di bagian 1 sampai 3 ditulis sebelum uji anomali dijalankan. Rincian langkah: `specs/T1.md`.

## 1. Aturan yang ditetapkan sebelum hasil terlihat

- **Anomali hujan** dipakai hanya bila pada SARIMAX, 2022-2025: MAE turun, CI 95% bootstrap blok selisihnya tidak memuat nol,
  dan cakupan tidak di bawah 78%. Bentuknya satu: terstandar, jendela ±3 pekan, menggantikan tiga kolom hujan.
- **Data latih beku:** minggu target sampai 2025-12-22. Minggu 2025-12-29 masuk periode uji 2026.
- **Model utama** SARIMAX(1,0,1) + cuaca. **Pembanding** LightGBM conformal dan "sama dengan minggu ini".
- **Cadangan** SARIMAX(1,0,1) tanpa cuaca, dipakai bila satu saja fitur cuaca kosong. Nilai kosong tidak diisi.
- **Tingkat siaga** dari perkiraan titik (persentil 75 dan 90 data beku). Tingkat pada batas atas hanya pendamping.
- **Baris FIRMS tanpa kolom `type`** dihitung semua dan minggunya ditandai.

## 2. Ukuran berhasil uji 2026

- **Cakupan mendekati 80%:** uji Kupiec p ≥ 0,05.
- **MAE** lebih kecil daripada kedua pembanding, dilaporkan satu per satu dengan CI bootstrap.
- Dinilai pada gabungan model utama dan cadangan; hasil tiap model dan minggu parah dilaporkan terpisah.
- Cakupan selalu ditulis sebagai angka **dan** jumlah minggu (misalnya "41 dari 51 minggu"), disertai lebar rentang.
- **Batas uji Kupiec:** dengan 51 minggu daya ujinya lemah. Cakupan 35 sampai 45 minggu (68,6% sampai 88,2%) semuanya lolos.
  Lolos tidak membuktikan cakupannya 80%.

## 3. Indeks iklim untuk uji 2026

- Berkas Niño 3.4 dan IOD diperbarui **sekali**, pada saat data 2026 diunduh.
- **Jeda terbit IOD bisa lebih dari 8 minggu.** Uji mundur ini bisa memakai nilai yang saat itu belum tersedia,
  sehingga hasilnya bisa lebih baik daripada pemakaian nyata setiap minggu.

| Berkas | Tanggal unduh | sha256 |
|---|---|---|
| Niño 3.4 (`data/mentah_indeks_2026/nino34.long.anom.data.txt`, sampai Okt 2026) | 15 Des 2026 | `beccdf74fddde5f64cb0291912d765a3da2512d85f0700ce04d9320ca63e8454` |
| IOD (`data/mentah_indeks_2026/dmi.had.long.data.txt`, versi 26 Okt 2026, sampai Jul 2026; lihat bagian 9) | disalin 15 Des 2026 | `e243536c69444c7348fa6ea26ec39dec20094bdcac2436284348909826f804c2` |
| FIRMS arsip (`fire_archive_J1V-C2_864756.csv`, 2025-12-29 s.d. 2026-08-31) | 15 Des 2026 | `05dd5007826d9bab80e67c544fd8b48024efea358c8352e7b5a971844ff37ebd` |
| FIRMS NRT (`fire_nrt_J1V-C2_864756.csv`, 2026-09-01 s.d. 2026-12-13) | 15 Des 2026 | `39d651532439766a530f1cb36e0c21e31ae20ab6ce7c8dc0d2d5a6ae6979e4a8` |
| Hujan CHIRPS v3 (`data/hujan_mingguan_uji_2026.csv`, sampai 2026-10-31) | 15 Des 2026 | `2f1c21d6b88b2639088ec52efe6cde4888b330a507e1fb4dd02dacbcceea6c07` |
| `data/tabel_uji_2026.csv` (skrip 10) | 15 Des 2026 | `59d77d4968146f8191333fc6b601ed3b469d61a62ce9f1595b55ba1b1fd23f04` |

## 4. Hasil uji anomali

Anomali **tidak dipakai**. Uji bergulir 2022-2025, 208 minggu (tanpa 2025-12-29), sumber `hasil/anomali/`.

| Model | MAE | Minggu masuk rentang | Cakupan | Lebar rata-rata |
|---|--:|--:|--:|--:|
| SARIMAX + cuaca | 344,1 | 175 dari 208 | 84,1% | 1.140 |
| SARIMAX + anomali | 347,9 | 177 dari 208 | 85,1% | 1.164 |
| LightGBM conformal + cuaca | 353,3 | 175 dari 208 | 84,1% | 1.875 |
| LightGBM conformal + anomali | 367,3 | 171 dari 208 | 82,2% | 1.912 |
| Sama dengan minggu ini | 429,9 | – | – | – |

Selisih MAE SARIMAX (anomali − sekarang): **+3,8**, CI 95% -3,8 sampai +11,6.
Jalan pertama skrip berhenti karena galat teknis di bootstrap; yang diubah hanya penyaringan pembanding, rancangan ujinya tetap.
Syarat MAE turun dan syarat CI tidak terpenuhi; hanya syarat cakupan yang terpenuhi.

Pada 21 minggu terparah, MAE SARIMAX + cuaca 2.451, lebih besar daripada "sama dengan minggu ini" (2.302). Model ini lemah justru pada minggu parah.

## 5. Model beku

Data latih: 355 baris, minggu target 2019-03-11 sampai 2025-12-22. LightGBM dilatih pada 303 baris, 52 minggu terakhir untuk kalibrasi. Nilai lengkap di `hasil/beku/model_beku.json`.

**Fitur.** Titik panas (log) minggu t sampai t-3 dan rata-rata 4 minggu (hanya LightGBM); hujan minggu t, rata-rata 4 dan 8 minggu;
Niño 3.4 dan IOD berjeda 8 minggu; sinus dan kosinus pekan. Pada SARIMAX, riwayat titik panas masuk lewat suku AR dan MA.

**SARIMAX(1,0,1)**, koefisien pada fitur yang dibakukan, skala log:

| Koefisien | Utama (+ cuaca) | Cadangan (tanpa cuaca) |
|---|--:|--:|
| `intercept` | 1,2484 | 1,5561 |
| `musim_sin` | -0,8767 | -1,0138 |
| `musim_cos` | -0,6855 | -0,7370 |
| `hujan_t` | -0,2260 | – |
| `hujan_rata4` | 0,8359 | – |
| `hujan_rata8` | -0,8352 | – |
| `nino_jeda8` | -0,2867 | – |
| `iod_jeda8` | 0,3536 | – |
| `ar.L1` | 0,7085 | 0,6376 |
| `ma.L1` | -0,2438 | -0,0855 |
| `sigma2` | 1,5337 | 1,6623 |

AIC pada data beku, versi + cuaca: terendah (1, 0, 1) (1174,8), sama dengan orde yang ditetapkan.

**LightGBM conformal**, disetel sekali dengan `tuning.pilih_titik` pada data latih beku:

| Versi | Daun | Laju belajar | Pohon | Min. data per daun | Lebar conformal (log) |
|---|--:|--:|--:|--:|--:|
| + cuaca | 4 | 0,03 | 300 | 20 | ± 1,4358 |
| tanpa cuaca | 4 | 0,03 | 300 | 5 | ± 1,4450 |

Versi tanpa cuaca dipakai untuk pembanding pada minggu yang sama dengan cadangan SARIMAX, supaya perbandingannya setara.
Ini tambahan terhadap `specs/T1.md`, ditetapkan sebelum data 2026 ada.

**Ambang siaga** (definisi kelompok, bukan ambang resmi), dari 364 minggu 2019-01-07 sampai 2025-12-22:

| Tingkat | Titik panas per minggu |
|---|---|
| Rendah | sampai 241,75 (persentil 75) |
| Sedang | di atas 241,75 sampai 1.346,6 (persentil 90) |
| Tinggi | di atas 1.346,6 |

## 6. Cara uji 2026

1. Simpan minggu baru saja, mulai 2025-12-29, ke `data/tabel_uji_2026.csv`. Jangan menimpa `data/tabel_mingguan.csv`.
   Kolomnya sama dengan tabel lama, ditambah `hari_hujan` (jumlah hari data hujan) dan `tanpa_type` (jumlah titik FIRMS tanpa `type`).
2. Hujan atau indeks yang belum terbit **dikosongkan**. Kode nilai hilang (-9999, -99,99) jangan disalin; skrip menolaknya. Riwayat sampai 2025-12-22 selalu diambil dari tabel beku, walaupun indeks versi baru merevisinya.
   Hujan dengan `hari_hujan` di bawah 7 dianggap kosong, karena jumlahnya terlalu rendah.
3. `pip install -r requirements_beku.txt`, lalu `python src/08_uji_beku.py --data-sampai <hari terakhir data FIRMS yang lengkap>`. Keluaran di `hasil/uji_2026/`.
   Tanggalnya berformat YYYY-MM-DD dan harus sebelum hari ini.

Skrip tidak melatih ulang. Skrip berhenti bila sha256 berbeda, kolom wajib hilang, minggu tidak berurutan atau belum selesai, nilainya kosong atau tidak masuk akal,
atau folder keluaran sudah berisi. Skrip memperingatkan bila titik panas minggu 2025-12-29 masih sama dengan tabel lama (0); pastikan sudah dilengkapi.
Minggu dengan `tanpa_type` atau `hari_kosong` di atas 0 tetap dihitung, ditandai di `prediksi.csv`, dan metrik tanpa minggu itu ikut dilaporkan,
kecuali bila semua minggu bertanda. CI bootstrap hanya dihitung bila ada minimal 24 minggu.
`info.json` mencatat waktu jalan, sha256 masukan, dan versi pustaka.

**Yang tidak boleh berubah saat membuat tabel 2026:** satelit VIIRS NOAA-20, kotak lat -3,1 s.d. 2,1 dan lon 108,6 s.d. 114,2, `type == 0` bila kolomnya ada,
minggu Senin sampai Minggu, hujan CHIRPS v3 DAILY_RNL, dan bulan indeks dari pertengahan minggu.

**Skenario cadangan:** `SARIMAX_cadangan_semua_minggu` menunjukkan hasil bila cuaca tidak pernah tersedia tepat waktu. Hanya informasi, bukan ukuran berhasil.
Setelah cuaca kosong, model utama menganggap minggu itu tidak teramati, sehingga rentangnya bisa lebih lebar saat dipakai lagi.

**Uji jalan dengan data lama** (dibekukan sampai 2024-12-30, diuji pada 52 minggu 2025; hasilnya di `hasil/uji_jalan_2025/`):

```
python src/07_bekukan_model.py --sampai 2024-12-30 --keluar <folder>
python src/08_uji_beku.py --beku <folder> --data-baru hasil/uji_jalan_2025/masukan.csv --data-sampai 2026-01-04 --keluar <folder lain>
```

- Perkiraan dan rentang sama dengan uji bergulir 2025 pada lingkungan yang sama (selisih sampai 0,005, dari pembulatan).
- Dengan cuaca sengaja dikosongkan, 16 minggu memakai cadangan dan hasilnya sama dengan SARIMAX tanpa cuaca yang lama.
- Skrip berhenti saat berkas beku diubah, kolom hilang, minggu dilewati atau belum selesai, kode nilai hilang tersalin, dan folder keluaran sudah berisi.
- Masuk rentang 44 dari 52 minggu (84,6%), lebar rata-rata 979. Dengan cadangan di semua minggu: 43 dari 52 (82,7%), lebar 1.116, MAE 381,6.
- Pada 2025, SARIMAX kalah dari LightGBM conformal (MAE 370,3 dan 340,1). Syarat MAE terhadap pembanding ini bisa saja tidak tercapai pada 2026.

## 7. Yang perlu disebut di laporan

- Uji 2022-2025 sudah dipakai memutuskan anomali, jadi periode itu data pengembangan. Uji baru hanya 2026.
- Berkas Niño 3.4 (sampai Sep 2026) dan IOD (sampai Jul 2026) sudah ada di repositori sejak 7 Des 2026 dan terlihat saat spec disusun. Nilainya tidak dipakai memilih apa pun.
- **Hujan juga bisa terlambat terbit.** Model memakai hujan minggu asal itu sendiri. Jadwal terbit CHIRPS v3 belum diperiksa `[VERIFIKASI]`. Bila terlambat, pemakaian nyata setiap Senin akan memakai cadangan.
- Baris hujan minggu 2025-12-29 di tabel lama sudah memuat 1-4 Jan 2026. Tidak dipakai melatih.
- Hasil lama di `hasil/` memuat minggu 2025-12-29 yang belum lengkap (209 minggu). Keputusan di sini memakai 208 minggu.
- Uji 2026 adalah uji mundur dengan data yang diunduh belakangan, bukan perkiraan yang benar-benar dikirim setiap minggu.

## 8. Versi pustaka dan sha256

Python 3.14.4; pandas 3.1.2, numpy 2.5.5, scipy 1.18.1, statsmodels 0.15.0, lightgbm 4.7.0, scikit-learn 1.10.0 (`requirements_beku.txt`).
sha256 dihitung setelah akhir baris disamakan ke LF. Daftar ini tersimpan di `hasil/beku/sha256.csv`.

| Berkas | sha256 |
|---|---|
| `data/tabel_mingguan.csv` | `87f6f047740e7153e575a745d2666afae5dccf96055ef780c7da2b7cff752bdb` |
| `src/fitur.py` | `cb8258a0d8959229c13d5c76ca6b3183ba8cb278f82c03eccbd57859e1753943` |
| `src/modelku.py` | `8b26f8517b49e94450a25a1067d3179b5783eebb917c94a06464dc4b722beb4f` |
| `src/tuning.py` | `694147b0e2aae9348109db095b9642b0884e5f9b2c0623ac2b2f8db79892fcc6` |
| `src/evaluasi.py` | `67f3a16aad828146ae6b1e09689318ea87e1af25fa4ee8ab805147bb2d7c8581` |
| `src/beku.py` | `11c3ea0f7e977c139759cd666fac0bb618f1baf39b3e4d6b6aab5646912194db` |
| `src/05_pengujian.py` | `2ecaf35708436bf888c74555992d18de43bfeef1ab84a5c4a3a32c78f0218b9a` |
| `src/07_bekukan_model.py` | `478174a5d98da5a743ac6a800b53abb32ef6725950defa2994d0cfcc1a1d313a` |
| `src/08_uji_beku.py` | `2d47584ff3e22cce9508fe76780c9e29c933781819ba865ebc68591a53c0f5af` |
| `hasil/beku/lgbm_conformal_cuaca.txt` | `dc4cde3258bcdd8e8f1be0d68997a541e403492780fd7234d75ae8b95df54d32` |
| `hasil/beku/lgbm_conformal_tanpa_cuaca.txt` | `09c37ef761da8662edeb220c6ba37ac44aa8c0160123b63eeb6b72e66d42f2f4` |
| `hasil/beku/model_beku.json` | `502f177b7b0cc994767e47768e38381fc7c0d07da8b3a091995fbb8c10847109` |
| `hasil/beku/sha256.csv` | `62f55978bd97e1b4349b7e6010d796768e3fe0c98ca97c14f6b8abd6d149db2f` |

## 9. Perubahan jadwal uji 2026 (keputusan pemilik, 15 Des 2026, sebelum data diunduh)

Ditulis sebelum satu pun data 2026 diunduh. Rincian: `specs/T3.md`. Aturan di bagian 1 sampai 6 tidak berubah.

- **Semua data diambil 15 Des 2026**, satu kali: FIRMS, CHIRPS v3, Niño 3.4, IOD.
- **Periode uji 50 minggu:** minggu target 2025-12-29 sampai 2026-12-07 (minggu yang berakhir Minggu 13 Des 2026).
  Skrip 08 dijalankan dengan `--data-sampai 2026-12-13`. Rencana sebelumnya 51 minggu.
- **Data tidak ditambah setelah hasil terlihat.** CHIRPS yang terbit sesudah 15 Des, FIRMS sesudah 13 Des, dan indeks bulan berikutnya tidak dimasukkan.
- **CHIRPS v3 DAILY_RNL tersedia sampai 2026-10-31** (katalog Earth Engine dan server CHC, diperiksa 15 Des 2026; produk final terbit sekali sebulan,
  biasanya pekan ketiga bulan berikutnya). Hujan dipotong di tanggal itu. Minggu tanpa hujan lengkap memakai **model cadangan**, sesuai bagian 1:
  minggu target 2026-11-02 sampai 2026-12-07 (6 minggu), ditambah minggu yang indeksnya belum terbit. Jumlah pastinya dicatat setelah unduh: **10 minggu** (hujan 6, IOD 4: target 2026-10-05 s.d. 10-26), utama 40.
  Ini menjawab `[VERIFIKASI]` jadwal terbit CHIRPS di bagian 7.
- **Batas uji Kupiec untuk 50 minggu:** lolos bila 35 sampai 45 minggu masuk rentang (70% sampai 90%). Menggantikan angka 51 minggu di bagian 2; daya ujinya tetap lemah.
- **Penyimpangan IOD (dicatat 15 Des 2026, sebelum skrip 10 dan uji dijalankan).** Berkas DMI yang diunduh 15 Des 2026 ternyata versi lebih lama
  ("Created" 25 Jul 2026, data sampai Mei 2026) daripada berkas yang sudah ada di `data/mentah_indeks/` ("Created Mon Oct 26 11:34:10 MDT 2026", sampai Jul 2026).
  Atas keputusan pemilik, dipakai **versi 26 Okt**, disalin tanpa perubahan ke `data/mentah_indeks_2026/dmi.had.long.data.txt`
  (sha256 `e243536c69444c7348fa6ea26ec39dec20094bdcac2436284348909826f804c2`, sama dengan berkas di `data/mentah_indeks/`).
  Unduhan versi 25 Jul tidak disimpan, jadi sha256-nya tidak tercatat. Artinya IOD praktis tidak diperbarui pada 15 Des;
  minggu target yang butuh IOD sesudah Juli 2026 memakai cadangan. Niño 3.4 diunduh baru (sampai Okt 2026).

## 10. Hasil uji 2026 (15 Des 2026)

Dijalankan sekali setelah commit `a1a355e`: `python src/08_uji_beku.py --data-sampai 2026-12-13`. Sumber `hasil/uji_2026/`, rincian `specs/T3.md` bagian 11.
Tidak ada model, ambang, atau data yang diubah setelah hasil terlihat. PERINGATAN minggu 2025-12-29 (tetap 0) diperiksa: tidak ada titik di kotak minggu itu.

- **Cakupan: tidak terpenuhi.** 34 dari 50 minggu (68,0%), lebar rata-rata 4.274; Kupiec p = 0,046.
- **MAE terhadap "sama dengan minggu ini": tidak terpenuhi.** 3.126 lawan 1.777; selisih +1.350, CI 95% +13 sampai +3.652.
- **MAE terhadap LightGBM conformal:** 3.126 lawan 3.239, selisih −113, CI 95% −406 sampai +68. Lebih kecil menurut angka, tetapi tidak pasti.
- Utama 27 dari 40 minggu masuk rentang, cadangan 7 dari 10. Minggu parah (> 1.346,6): 5 dari 14, perkiraan terlalu rendah pada 14 dari 14.
- 2026 tahun ekstrem: 197.047 titik dalam 50 minggu, minggu terparah 26.050 (data latih: 24.213 pada 2019).
