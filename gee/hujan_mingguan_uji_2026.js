// Hujan mingguan Kalimantan Barat untuk uji 2026, CHIRPS v3 (rnl). Aturan: docs/pembekuan_model.md bagian 9, specs/T3.md.
// Tempel di https://code.earthengine.google.com lalu Run, kemudian jalankan tugas di tab Tasks.
// Sama dengan gee/hujan_mingguan_chirps3.js (kotak, band, skala, cara rata-rata), kecuali:
//   - mulai Senin 2025-12-29, 50 minggu (minggu terakhir 2026-12-07 s.d. 2026-12-13);
//   - hujan dipotong tetap di 2026-10-31 (data terakhir pada 15 Des 2026), jadi hasilnya sama walau CHIRPS November sudah terbit;
//   - minggu tanpa data hujan ditulis kosong dengan jumlah_hari 0 (skrip lama tidak pernah menemui minggu kosong).
// Minggu dengan jumlah_hari di bawah 7 dianggap kosong oleh src/08_uji_beku.py, lalu model cadangan yang dipakai.
var wilayah = ee.Geometry.Rectangle([108.6, -3.1, 114.2, 2.1]);
var BAND = 'precipitation';
var awal = ee.Date('2025-12-29');
var BATAS = ee.Date('2026-11-01');   // eksklusif: hari terakhir yang dipakai 2026-10-31
var JUMLAH_MINGGU = 50;
var hujan = ee.ImageCollection('UCSB-CHC/CHIRPS/V3/DAILY_RNL').filterDate(awal, BATAS);
print('Hari hujan terakhir yang dipakai (harus 2026-10-31):',
      ee.Date(hujan.aggregate_max('system:time_start')).format('YYYY-MM-dd'));

var fitur = ee.List.sequence(0, JUMLAH_MINGGU - 1).map(function (i) {
  var mulai = awal.advance(ee.Number(i).multiply(7), 'day');
  var akhir = mulai.advance(7, 'day');
  var minggu = hujan.filterDate(mulai, akhir).select(BAND);
  var n = minggu.size();
  var rata = ee.Algorithms.If(n.gt(0), minggu.sum().reduceRegion({
    reducer: ee.Reducer.mean(), geometry: wilayah, scale: 5566,
    maxPixels: 1e9, bestEffort: true
  }).get(BAND), null);
  return ee.Feature(null, {minggu_mulai: mulai.format('YYYY-MM-dd'), hujan_mm: rata, jumlah_hari: n});
});
var tabel = ee.FeatureCollection(fitur);
print('Jumlah baris (harus 50):', tabel.size());
print('jumlah_hari per minggu (7 sampai 2026-10-19, 6 pada 2026-10-26, lalu 0):',
      tabel.aggregate_array('minggu_mulai').zip(tabel.aggregate_array('jumlah_hari')));
Export.table.toDrive({
  collection: tabel, description: 'Hujan_Kalbar_Uji_2026',
  fileNamePrefix: 'hujan_mingguan_uji_2026', fileFormat: 'CSV',
  selectors: ['minggu_mulai', 'hujan_mm', 'jumlah_hari']
});
