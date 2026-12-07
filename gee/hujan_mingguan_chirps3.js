// Hujan mingguan Kalimantan Barat, CHIRPS v3 (rnl), 2019-2025.
// Tempel di https://code.earthengine.google.com lalu Run, kemudian jalankan tugas di tab Tasks.
// Kotak sama dengan data titik panas: lon 108.6-114.2, lat -3.1-2.1
var wilayah = ee.Geometry.Rectangle([108.6, -3.1, 114.2, 2.1]);
var hujan = ee.ImageCollection('UCSB-CHC/CHIRPS/V3/DAILY_RNL');
print('Nama band:', hujan.first().bandNames());
var BAND = 'precipitation';
var awal = ee.Date('2019-01-07');   // Senin pertama, sama dengan tabel titik panas
var JUMLAH_MINGGU = 365;

var fitur = ee.List.sequence(0, JUMLAH_MINGGU - 1).map(function (i) {
  var mulai = awal.advance(ee.Number(i).multiply(7), 'day');
  var akhir = mulai.advance(7, 'day');
  var minggu = hujan.filterDate(mulai, akhir).select(BAND);
  var rata = minggu.sum().reduceRegion({
    reducer: ee.Reducer.mean(), geometry: wilayah, scale: 5566,
    maxPixels: 1e9, bestEffort: true
  }).get(BAND);
  return ee.Feature(null, {
    minggu_mulai: mulai.format('YYYY-MM-dd'), hujan_mm: rata, jumlah_hari: minggu.size()
  });
});
var tabel = ee.FeatureCollection(fitur);
print('Jumlah baris (harus 365):', tabel.size());
Export.table.toDrive({
  collection: tabel, description: 'Hujan_Kalbar_Mingguan_CHIRPS3',
  fileNamePrefix: 'Hujan_Kalbar_Mingguan_CHIRPS3', fileFormat: 'CSV',
  selectors: ['minggu_mulai', 'hujan_mm', 'jumlah_hari']
});
