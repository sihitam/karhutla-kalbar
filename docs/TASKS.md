# Tugas

Kerjakan berurutan. Tanda [x] hanya setelah hasilnya ditunjukkan.

## [ ] T1 Kunci model (16 Des 2026)
Status 15 Des 2026: dikerjakan dan ditinjau, **menunggu commit dan push pemilik**. Anomali tidak dipakai. Hasil: `docs/pembekuan_model.md`.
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
- Tiga halaman: Minggu depan, Riwayat, Cara kerja. TypeScript, data dari berkas JSON.
- minggu_mulai dan minggu_target sebagai Unix timestamp (UTC).

## [ ] T3 Data 2026 dan uji (27 Des 2026)
- Pemilik mengunduh FIRMS (perlu akun). Lengkapi minggu 2025-12-29.
- Jalankan model beku, isi halaman Riwayat.
- Pantau cakupan beberapa minggu terakhir. Hanya dipantau, tidak dikalibrasi ulang.
- Tinjau dengan peninjau.

## [ ] T4 Angka dan gambar untuk laporan (28 Des 2026)
- Tabel metrik, grafik, diagram alur, semuanya dibuat dari hasil/. Teks laporan ditulis pemilik.
