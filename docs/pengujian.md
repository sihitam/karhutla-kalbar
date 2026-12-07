# Hasil pengujian (Minggu 14, bagian pengujian)

Kelompok 5, Data Science (DS 3). Status: hasil kerja untuk dibahas kelompok, **bukan teks laporan**. Semua angka dibuat
oleh `src/05_pengujian.py` dan tersimpan di `hasil/pengujian/`. Perkiraan 1 minggu ke depan kecuali disebut lain,
209 minggu uji (2022 sampai 2025), rentang 80%.

## 1. Temuan utama

1. **Cara terbaik tidak jelas.** Setelah penyetelan, LightGBM conformal + cuaca (MAE 352, masuk rentang 83,7%) dan
   SARIMAX + cuaca (MAE 343, 83,7%) tidak berbeda nyata: selisih MAE 9 titik dengan CI 95% −40 sampai +59.
2. **Keduanya nyata lebih baik daripada "sama dengan minggu ini"** (selisih MAE −85 dan −76, CI tidak melewati nol).
3. **Quantile regression tetap kurang dari target.** Setelah disetel, masuk rentang naik dari 65,6% menjadi 73,7%,
   masih di bawah 80% (uji Kupiec p = 0,028) dan nyata lebih rendah daripada conformal (selisih −10 poin persen, CI −19 sampai −3).
4. **Manfaat cuaca belum terbukti nyata untuk ketepatan.** Selisih MAE antara dengan dan tanpa cuaca tidak pasti di semua cara.
   Yang konsisten hanya rentang SARIMAX yang lebih sempit dengan cuaca (−93 titik, CI −169 sampai −39). Pada 10% minggu terparah,
   cuaca justru memperburuk kedua cara LightGBM.
5. **Minggu terparah tetap titik lemah.** Coverage turun pada hampir semua cara, dan hanya conformal tanpa cuaca yang mencapai 80% di sana
   (81,0%), dengan rentang rata-rata sekitar 8.075 titik.

## 2. Protokol

- **Uji bergulir:** untuk tiap tahun uji (2022 sampai 2025) model dilatih dengan data sebelum tahun itu, lalu diuji pada tahun tersebut. Tanpa pengacakan.
- **Tanpa kebocoran:** latih hanya memakai target yang sudah diketahui saat perkiraan pertama dibuat. Niño 3.4 dan IOD bulanan diberi jeda 8 minggu.
- **Penyetelan hanya dari data latih:** LightGBM quantile disetel pada 52 minggu terakhir data latih; model titik conformal pada 26 minggu sebelum 52 minggu kalibrasi
  (supaya minggu kalibrasi tidak dipakai memilih parameter); orde SARIMAX dipilih dengan AIC. Data uji tidak pernah dipakai memilih apa pun.
- **Catatan jujur:** kisi parameter ditetapkan setelah hasil awal terlihat, jadi ada peluang bias kecil walau data uji tidak dipakai langsung.
- **Uji statistik:** uji cakupan Kupiec (apakah proporsi masuk rentang = 80%) dan Christoffersen (apakah kegagalan tidak bergerombol);
  selisih antar model dengan bootstrap blok bergerak (blok 8 minggu, 2.000 ulangan, benih tetap).
- **Minggu parah:** 10% minggu uji dengan titik panas tertinggi (21 minggu).

## 3. Penyetelan parameter

Semua minggu uji:

| Model | MAE awal | MAE setel | Masuk rentang awal | Masuk rentang setel | Lebar awal | Lebar setel |
|---|--:|--:|--:|--:|--:|--:|
| SARIMAX + cuaca | 343 | 343 | 83,7% | 83,7% | 1.135 | 1.135 |
| SARIMAX tanpa cuaca | 353 | 353 | 80,9% | 80,9% | 1.228 | 1.228 |
| LightGBM quantile + cuaca | 364 | 358 | 65,6% | 73,7% | 575 | 761 |
| LightGBM quantile tanpa cuaca | 373 | 370 | 70,3% | 74,6% | 888 | 1.041 |
| LightGBM conformal + cuaca | 373 | 352 | 79,4% | 83,7% | 1.643 | 1.866 |
| LightGBM conformal tanpa cuaca | 387 | 372 | 83,7% | 80,9% | 2.670 | 1.865 |

10% minggu terparah:

| Model | MAE awal | MAE setel | Masuk rentang awal | Masuk rentang setel | Lebar awal | Lebar setel |
|---|--:|--:|--:|--:|--:|--:|
| SARIMAX + cuaca | 2.451 | 2.451 | 66,7% | 66,7% | 4.836 | 4.836 |
| SARIMAX tanpa cuaca | 2.489 | 2.489 | 52,4% | 52,4% | 4.828 | 4.828 |
| LightGBM quantile + cuaca | 2.472 | 2.300 | 33,3% | 42,9% | 2.293 | 3.057 |
| LightGBM quantile tanpa cuaca | 2.078 | 2.206 | 57,1% | 57,1% | 3.790 | 4.444 |
| LightGBM conformal + cuaca | 2.681 | 2.317 | 52,4% | 66,7% | 8.182 | 9.961 |
| LightGBM conformal tanpa cuaca | 2.120 | 2.287 | 76,2% | 81,0% | 11.465 | 8.075 |

Penyetelan memperbaiki LightGBM (MAE turun, masuk rentang naik). SARIMAX tidak berubah karena orde (1,0,1) terpilih pada setiap tahun.
Parameter terpilih ada di `hasil/pengujian/parameter_terpilih.csv`. Model yang terpilih cenderung kecil (4 daun), wajar untuk data hanya 150 sampai 300 minggu.

## 4. Uji cakupan (model setel)

| Model | Meleset (dari 209) | Masuk rentang | p Kupiec | p independensi | p bersyarat |
|---|--:|--:|--:|--:|--:|
| LightGBM conformal + cuaca | 34 | 83,7% | 0,167 | 0,080 | 0,083 |
| LightGBM conformal tanpa cuaca | 40 | 80,9% | 0,754 | 0,024 | 0,075 |
| LightGBM quantile + cuaca | 55 | 73,7% | 0,028 | 0,335 | 0,055 |
| LightGBM quantile tanpa cuaca | 53 | 74,6% | 0,060 | 0,087 | 0,040 |
| SARIMAX + cuaca | 34 | 83,7% | 0,167 | 0,423 | 0,279 |
| SARIMAX tanpa cuaca | 40 | 80,9% | 0,754 | 0,823 | 0,929 |

Kupiec menguji apakah proporsi masuk rentang sama dengan 80%; p kecil berarti menyimpang. Independensi menguji apakah kegagalan tidak bergerombol.
Hasil: SARIMAX (dua versi) dan kedua versi conformal tidak ditolak pada 80%; quantile + cuaca ditolak (p 0,028) dan quantile tanpa cuaca hampir ditolak (p 0,060). Conformal tanpa cuaca menunjukkan tanda kegagalan bergerombol (p independensi 0,024).
Uji ini disusun dari urutan waktu semua tahun uji digabung, sehingga batas antar tahun tidak dipisahkan.

## 5. Selisih antar model (bootstrap blok, model setel)

| A | B | Ukuran | Selisih A−B | CI 95% | Pasti ≠ 0 |
|---|--:|--:|--:|--:|--:|
| SARIMAX + cuaca | Sama dengan minggu ini | MAE | -85 | -174 s.d. -9 | ya |
| LightGBM conformal + cuaca | Sama dengan minggu ini | MAE | -76 | -169 s.d. -9 | ya |
| LightGBM conformal + cuaca | SARIMAX + cuaca | MAE | 9 | -40 s.d. 59 | tidak |
| LightGBM conformal + cuaca | SARIMAX + cuaca | coverage | 0,000 | -0,062 s.d. 0,057 | tidak |
| LightGBM conformal + cuaca | SARIMAX + cuaca | lebar | 732 | -213 s.d. 2,118 | tidak |
| LightGBM quantile + cuaca | LightGBM conformal + cuaca | coverage | -0,101 | -0,191 s.d. -0,029 | ya |
| SARIMAX + cuaca | SARIMAX tanpa cuaca | MAE | -11 | -26 s.d. 2 | tidak |
| SARIMAX + cuaca | SARIMAX tanpa cuaca | coverage | 0,029 | -0,010 s.d. 0,072 | tidak |
| SARIMAX + cuaca | SARIMAX tanpa cuaca | lebar | -93 | -169 s.d. -39 | ya |
| LightGBM quantile + cuaca | LightGBM quantile tanpa cuaca | MAE | -12 | -66 s.d. 41 | tidak |
| LightGBM quantile + cuaca | LightGBM quantile tanpa cuaca | coverage | -0,010 | -0,081 s.d. 0,048 | tidak |
| LightGBM quantile + cuaca | LightGBM quantile tanpa cuaca | lebar | -280 | -691 s.d. 40 | tidak |
| LightGBM conformal + cuaca | LightGBM conformal tanpa cuaca | MAE | -21 | -62 s.d. 15 | tidak |
| LightGBM conformal + cuaca | LightGBM conformal tanpa cuaca | coverage | 0,029 | -0,029 s.d. 0,105 | tidak |
| LightGBM conformal + cuaca | LightGBM conformal tanpa cuaca | lebar | 1 | -763 s.d. 884 | tidak |

"Pasti ≠ 0" berarti CI 95% tidak memuat nol. Dengan hanya 209 minggu dan satu tahun parah, CI lebar dan banyak selisih tidak bisa dibedakan dari nol.
Tidak ada koreksi untuk banyaknya perbandingan. Hasil yang sama untuk model pengaturan awal ada di `uji_bootstrap_awal.csv`.

## 6. Uji tiap fitur (pengaturan awal)

Fitur dasar selalu ada; satu kelompok cuaca ditambahkan sendiri-sendiri.

MAE, semua minggu:

| Cara | tanpa cuaca | + hujan | + Niño 3.4 | + IOD | + semua |
|---|--:|--:|--:|--:|--:|
| LightGBM conformal | 387 | 388 | 393 | 389 | 373 |
| LightGBM quantile | 373 | 376 | 357 | 345 | 364 |
| SARIMAX | 353 | 343 | 354 | 344 | 343 |

Masuk rentang, semua minggu:

| Cara | tanpa cuaca | + hujan | + Niño 3.4 | + IOD | + semua |
|---|--:|--:|--:|--:|--:|
| LightGBM conformal | 83,7% | 84,7% | 84,7% | 88,0% | 79,4% |
| LightGBM quantile | 70,3% | 66,0% | 69,4% | 67,9% | 65,6% |
| SARIMAX | 80,9% | 84,7% | 80,9% | 81,3% | 83,7% |

MAE, 10% minggu terparah:

| Cara | tanpa cuaca | + hujan | + Niño 3.4 | + IOD | + semua |
|---|--:|--:|--:|--:|--:|
| LightGBM conformal | 2.120 | 2.533 | 2.144 | 2.244 | 2.681 |
| LightGBM quantile | 2.078 | 2.408 | 2.074 | 2.183 | 2.472 |
| SARIMAX | 2.489 | 2.414 | 2.495 | 2.442 | 2.451 |

Masuk rentang, 10% minggu terparah:

| Cara | tanpa cuaca | + hujan | + Niño 3.4 | + IOD | + semua |
|---|--:|--:|--:|--:|--:|
| LightGBM conformal | 76,2% | 71,4% | 76,2% | 57,1% | 52,4% |
| LightGBM quantile | 57,1% | 33,3% | 52,4% | 47,6% | 33,3% |
| SARIMAX | 52,4% | 71,4% | 52,4% | 61,9% | 66,7% |

Bacaan hati-hati: hujan dan IOD tampak membantu SARIMAX; IOD paling membantu quantile. Niño 3.4 sendirian tidak membantu SARIMAX dan conformal (MAE 354 dan 393, dibanding 353 dan 387 tanpa cuaca), tetapi membantu quantile (357 dibanding 373).
Tetapi pada minggu terparah, menambah fitur cuaca ke LightGBM justru memperbesar kesalahan. Ini satu pembagian waktu dengan satu tahun parah, jadi jangan dibaca
sebagai urutan pasti pentingnya fitur.

## 7. Perkiraan 4 minggu ke depan (pengaturan awal)

SARIMAX tidak dipakai di sini: perkiraan satu langkah tidak sah untuk jarak lebih dari satu minggu (nilai sebelumnya belum diketahui).

Semua minggu:

| Model | MAE | RMSE | Masuk rentang | Lebar rata-rata |
|---|--:|--:|--:|--:|
| LightGBM conformal + cuaca | 448 | 1.258 | 83,7% | 2.474 |
| LightGBM conformal tanpa cuaca | 469 | 1.380 | 81,3% | 3.699 |
| LightGBM quantile + cuaca | 373 | 980 | 61,7% | 706 |
| LightGBM quantile tanpa cuaca | 401 | 1.008 | 59,3% | 902 |
| Sama dengan minggu ini | 543 | 1.235 | – | – |
| Minggu sama tahun lalu | 540 | 1.265 | – | – |

10% minggu terparah:

| Model | MAE | RMSE | Masuk rentang | Lebar rata-rata |
|---|--:|--:|--:|--:|
| LightGBM conformal + cuaca | 2.940 | 3.372 | 61,9% | 12.147 |
| LightGBM conformal tanpa cuaca | 2.456 | 3.274 | 90,5% | 18.027 |
| LightGBM quantile + cuaca | 2.474 | 2.868 | 33,3% | 2.996 |
| LightGBM quantile tanpa cuaca | 2.508 | 2.874 | 47,6% | 3.690 |
| Sama dengan minggu ini | 2.278 | 2.620 | – | – |
| Minggu sama tahun lalu | 2.647 | 3.093 | – | – |

LightGBM conformal + cuaca masih lebih baik daripada pembanding pada MAE (448 vs 543), tetapi RMSE-nya (1.258) tidak lebih baik daripada "sama dengan minggu ini" (1.235).

## 8. Rentang 90% (uji kepekaan, pengaturan awal)

Semua minggu:

| Model | MAE | RMSE | Masuk rentang | Lebar rata-rata |
|---|--:|--:|--:|--:|
| LightGBM conformal + cuaca | 373 | 999 | 90,9% | 2.779 |
| LightGBM quantile + cuaca | 364 | 990 | 77,0% | 728 |
| SARIMAX + cuaca | 343 | 952 | 92,3% | 1.860 |

10% minggu terparah:

| Model | MAE | RMSE | Masuk rentang | Lebar rata-rata |
|---|--:|--:|--:|--:|
| LightGBM conformal + cuaca | 2.681 | 3.052 | 76,2% | 13.328 |
| LightGBM quantile + cuaca | 2.472 | 2.912 | 33,3% | 2.759 |
| SARIMAX + cuaca | 2.451 | 2.925 | 81,0% | 7.937 |

Pola sama: quantile (77,0%) kurang dari target 90%, conformal (90,9%) dan SARIMAX (92,3%) mencapainya.

## 9. Keterbatasan

- Hanya 4 tahun uji dan satu tahun parah (2023); 2019 hanya dipakai sebagai data latih. Kesimpulan tentang minggu parah sangat lemah.
- Wilayah masih kotak kasar, bukan batas provinsi.
- Data latih awal pendek (147 minggu untuk uji 2022).
- Satu pembagian waktu, tanpa koreksi perbandingan ganda, bootstrap dengan blok 8 minggu.
- Rentang conformal bersimetri pada skala log, dan lebar rentang tidak menyesuaikan diri dengan kondisi (tidak adaptif).
- Kolom `meleset_beruntun` pada `uji_cakupan_*.csv` berarti jumlah pasangan minggu berurutan yang keduanya meleset.

## 10. Menjalankan ulang

```
python src/05_pengujian.py     # sekitar 1 menit, keluaran di hasil/pengujian/
```
