# Tugas

Kerjakan berurutan. Tanda [x] hanya setelah hasilnya ditunjukkan.

## [x] T1 Kunci model (16 Des 2026)
Status 15 Des 2026: selesai, sudah di-commit dan di-push pemilik (`2cff2f3`). Anomali tidak dipakai. Hasil: `docs/pembekuan_model.md`.
- Uji anomali hujan sebagai fitur (skrip baru, hasil lama tidak ditimpa). Klimatologi hanya dari data latih, uji bergulir 2022-2025.
- Aturan, ditetapkan sebelum dijalankan: pakai anomali hanya jika MAE turun, 95% CI bootstrap blok selisihnya tidak memuat nol, dan cakupan tidak di bawah 78%. Selain itu tanpa anomali.
- Data latih beku: minggu target sampai 2025-12-22. Minggu 2025-12-29 belum lengkap, masuk periode uji 2026.
- Model utama SARIMAX(1,0,1) + cuaca. Pembanding: LightGBM conformal dan "sama dengan minggu ini".
- Setel parameter sekali dari data latih beku, lalu catat. Tetapkan juga cadangan bila data hujan belum tersedia.
- Hitung ulang ambang siaga (persentil 75 dan 90) dari data latih beku.
- Ukuran berhasil: cakupan mendekati 80% dan MAE di bawah pembanding.
- Tulis docs/pembekuan_model.md: fitur, parameter, ambang, ukuran berhasil, versi pustaka, sha256 data dan kode.
- Buat skrip uji 2026 yang memakai pengaturan beku tanpa mengubahnya. Uji jalannya dengan data lama.
- Tinjau dengan peninjau. Pemilik commit dan push sebelum data 2026 diunduh.

## [ ] T2 Prototipe web (21 Des 2026)
Status 15 Des 2026: `specs/T2.md` disetujui, dikerjakan, dan ditinjau. **Menunggu pemeriksaan, commit, push, dan deploy pemilik.** Diubah pemilik: Streamlit, bukan TypeScript.
- Satu aplikasi Streamlit (`web/app.py`), tiga halaman: Minggu depan, Riwayat, Cara kerja.
- Membaca dari hasil/. Tidak melatih atau menyetel model.
- Berkas yang tercantum di `hasil/beku/sha256.csv` tidak diubah.
- minggu_mulai dan minggu_target disimpan sebagai Unix timestamp (UTC), ditampilkan sebagai tanggal biasa.
- Tampilkan model yang dipakai (utama atau cadangan).
- Cara kerja menampilkan alur dari pengumpulan data sampai evaluasi, termasuk kelemahan pada minggu parah.
- Siap untuk Streamlit Community Cloud; cara menjalankan ditulis di README. Deploy dilakukan pemilik.
- Perbarui bagian antarmuka dan basis data (ERD) di `docs/rancangan.md`.

## [ ] T3 Data 2026 dan uji (27 Des 2026)
Status 15 Des 2026: data diunduh dan di-commit (`a1a355e`), uji dijalankan sekali, pantauan dan aplikasi diperbarui, ditinjau `peninjau`. Ukuran berhasil cakupan dan MAE terhadap "sama dengan minggu ini" tidak terpenuhi (`specs/T3.md` bagian 11). **Menunggu pemeriksaan, commit, dan push pemilik.**
- Pemilik mengunduh FIRMS (perlu akun). Lengkapi minggu 2025-12-29.
- Jalankan model beku, isi halaman Riwayat.
- Pantau cakupan beberapa minggu terakhir. Hanya dipantau, tidak dikalibrasi ulang.
- Tinjau dengan peninjau.

## [ ] T4 Penyempurnaan aplikasi (15 Des 2026)
Status 15 Des 2026: `specs/T4.md` disetujui (K1–K7), dikerjakan, diperiksa (bagian 10), ditinjau `peninjau` (bagian 11). Bunyi catatan cadangan diputuskan pemilik. **Menunggu pemeriksaan, commit, dan push pemilik.**
- Halaman Evaluasi 2026: ukuran berhasil (status, nilai, selisih, CI 95%) dan ringkasan metrik per model.
- Riwayat: perbandingan SARIMAX, LightGBM conformal, dan "sama dengan minggu ini"; penanda minggu parah.
- Minggu depan: batas penggunaan (minggu parah, model cadangan, bukan peringatan resmi), angka dari `aplikasi.db`.
- Tombol unduh CSV untuk perkiraan dan riwayat per tahun.
- Model beku dan `hasil/uji_2026/` tidak diubah; data baru hanya lewat `src/09_siapkan_data_web.py`.

## [ ] T5 Angka dan gambar untuk laporan (28 Des 2026)
Semula T4, digeser 15 Des 2026 (keputusan K1 `specs/T4.md`).
- Tabel metrik, grafik, diagram alur, semuanya dibuat dari hasil/. Teks laporan ditulis pemilik.
