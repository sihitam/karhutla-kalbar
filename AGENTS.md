# AGENTS.md: aturan untuk AI

Peramalan titik panas mingguan Kalimantan Barat dengan rentang 80%.

## Wajib dibaca dulu
README.md, docs/TASKS.md, docs/pengujian.md.

## Alur
1. Ambil satu tugas dari docs/TASKS.md.
2. Tulis langkahnya di specs/T<nomor>.md, tunggu persetujuan.
3. Sebelum mengubah, jalankan ulang dan cocokkan dengan hasil/metrik_total.csv. Laporkan bila berbeda.
4. Jalankan, tunjukkan hasilnya, perbarui docs/TASKS.md.
5. Pemilik proyek yang commit dan push.

## Sub agen (.claude/agents)
peninjau: wajib setelah T1 dan T3.

## Perintah
pip install -r requirements.txt
python src/run_all.py              (menimpa berkas di hasil/)
python src/run_all.py --pengujian

## Larangan
- Jangan commit atau push.
- Pilihan model (fitur, parameter, ambang) hanya dari data latih.
- Jangan menimpa hasil lama untuk eksperimen baru.
- Data 2026 tidak diunduh sebelum model dikunci dan di-commit.
- Di luar lingkup: conformal adaptif, kalibrasi ulang berbasis drift atau ENSO, analisis cakupan per rezim.
- Berkas di luar folder proyek jangan dibaca atau diubah.
