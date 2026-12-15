"""Aplikasi web: perkiraan titik panas mingguan Kalimantan Barat.   streamlit run web/app.py

Hanya membaca hasil/web/aplikasi.db (dibuat src/09_siapkan_data_web.py). Tidak melatih atau menjalankan model.
"""
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from math import floor
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

DB = Path(os.environ.get("KARHUTLA_DB") or Path(__file__).resolve().parents[1] / "hasil/web/aplikasi.db")
SARIMAX, LGBM, NAIF = "SARIMAX", "LightGBM conformal", "Sama dengan minggu ini"
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
TANDA = {"Rendah": "🟢", "Sedang": "🟡", "Tinggi": "🔴"}
NAMA_MODEL = {"utama": "Utama (dengan cuaca)", "cadangan": "Cadangan (tanpa cuaca)"}
CUACA_BELAKANGAN = ("Ujinya memakai data yang diunduh belakangan. Pada pemakaian nyata sebagian data cuaca bisa belum terbit, "
                    "jadi hasilnya bisa lebih buruk.")
ASLI, PERKIRAAN = "Angka asli", "Perkiraan, rentang 80%"
PARAH = "Minggu parah"
# Warna tetap per seri (tidak bergantung pada pilihan pembanding). Biru, oranye, aqua lolos pemeriksaan buta warna
# di mode terang dan gelap; "sama dengan minggu ini" abu-abu putus-putus karena hanya pembanding sederhana.
WARNA = {False: {ASLI: "#2a78d6", SARIMAX: "#eb6834", LGBM: "#00b894", NAIF: "#8a94a3", "teks": "#191919"},
         True: {ASLI: "#3987e5", SARIMAX: "#d95926", LGBM: "#00a888", NAIF: "#9c9c9c", "teks": "#efefef"}}
CATATAN_CSV = ("Untuk Excel berbahasa Indonesia: buka lewat **Data > From Text/CSV**, lalu pilih pemisah **koma (Comma)**. "
               "Angka desimal memakai titik.")


# ---------- data dan format ----------
@st.cache_data
def muat(path, waktu_ubah):
    c = sqlite3.connect(f"{Path(path).as_uri()}?mode=ro", uri=True)
    try:
        ada = set(pd.read_sql("SELECT name FROM sqlite_master WHERE type = 'table'", c).name)
        t = {n: pd.read_sql(f"SELECT * FROM {n}", c) for n in ("minggu", "perkiraan", "metrik", "info")}
        for n in ("pantau_cakupan", "ukuran_berhasil"):        # terisi setelah uji 2026 (T3)
            t[n] = pd.read_sql(f"SELECT * FROM {n}", c) if n in ada else pd.DataFrame()
    finally:
        c.close()
    return (t["minggu"], t["perkiraan"], t["metrik"], dict(zip(t["info"].kunci, t["info"].nilai)),
            t["pantau_cakupan"], t["ukuran_berhasil"])


def tanggal(unix, hari=0):
    """Unix timestamp (UTC) menjadi tanggal biasa. Selalu UTC, supaya tidak bergeser karena zona waktu server."""
    t = datetime.fromtimestamp(int(unix), timezone.utc) + timedelta(days=hari)
    return f"{t.day} {BULAN[t.month - 1]} {t.year}"


def rentang_minggu(unix):
    return f"{tanggal(unix)} – {tanggal(unix, 6)}"


def angka(v, desimal=0):
    return f"{v:,.{desimal}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def persen(v):
    return f"{angka(100 * v, 1)}%"


def siaga(tingkat):
    return f"{TANDA[tingkat]} {tingkat}"


def tanggal_iso(unix, hari=0):
    return (datetime.fromtimestamp(int(unix), timezone.utc) + timedelta(days=hari)).strftime("%Y-%m-%d")


def tabel_csv(d):
    """Baris perkiraan dalam bentuk panjang (satu baris per minggu per model), untuk diunduh. Hanya dari aplikasi.db."""
    m = minggu.set_index("minggu_mulai")
    d = d.assign(urut=d.model.map({SARIMAX: 0, LGBM: 1, NAIF: 2})).sort_values(["minggu_target", "urut"])
    t = pd.DataFrame({
        "minggu_mulai": d.minggu_target.map(tanggal_iso), "minggu_selesai": d.minggu_target.map(lambda u: tanggal_iso(u, 6)),
        "periode": d.jenis, "model": d.model, "model_dipakai": d.model_dipakai, "perkiraan": d.perkiraan,
        "batas_bawah": d.batas_bawah, "batas_atas": d.batas_atas, "nilai_asli": d.nilai_asli,
        "siaga_perkiraan": d.siaga_perkiraan, "siaga_batas_atas": d.siaga_batas_atas, "siaga_aktual": d.siaga_aktual,
        "minggu_parah": d.minggu_parah.astype("Int64"),
        "hari_kosong": d.minggu_target.map(m.hari_kosong).astype("Int64"),
        "tanpa_type": d.minggu_target.map(m.tanpa_type).astype("Int64")})
    return t.to_csv(index=False, float_format="%.2f", lineterminator="\n").encode("utf-8-sig")


def tombol_unduh(d, nama_berkas, label, keterangan=""):
    st.download_button(label, tabel_csv(d), file_name=nama_berkas, mime="text/csv", on_click="ignore", icon=":material/download:")
    st.caption((keterangan + " " if keterangan else "") + CATATAN_CSV)


def kotak_angka(isi):
    """Deret kotak angka yang turun baris sendiri di layar sempit, sehingga angkanya tidak terpotong."""
    with st.container(horizontal=True):
        for label, nilai in isi:
            st.metric(label, nilai, border=True, width="content")


# ---------- grafik ----------
def grafik(asli, perkiraan, dipilih=None, pembanding=(), parah=None, nama=PERKIRAAN):
    """asli: minggu, nilai. perkiraan: minggu, perkiraan, batas_bawah, batas_atas. Kolom minggu = Unix timestamp.
    dipilih: minggu yang ditandai garis tegak. pembanding: daftar (nama model, tabel seperti perkiraan), digambar sebagai
    garis perkiraan saja, tanpa pita. parah: minggu, nilai; ditandai segitiga di atas titik angka asli."""
    w = WARNA[st.context.theme.type == "dark"]
    warna = alt.Scale(domain=[ASLI, nama, *(m for m, _ in pembanding)], range=[w[ASLI], w[SARIMAX], *(w[m] for m, _ in pembanding)])
    nama_bulan = f"{BULAN}[utcmonth(datum.value)] + (utcmonth(datum.value) == 0 ? ' ' + utcyear(datum.value) : '')"

    def siapkan(d, seri):
        return d.assign(t=pd.to_datetime(d.minggu, unit="s", utc=True), Minggu=d.minggu.map(rentang_minggu), seri=seri)

    a, p = siapkan(asli, ASLI), siapkan(perkiraan, nama)
    p["Perkiraan"], p["Rentang 80%"] = p.perkiraan.map(angka), [f"{angka(l)} sampai {angka(h)}" for l, h in zip(p.batas_bawah, p.batas_atas)]
    a["Titik panas"] = a.nilai.map(angka)
    x = alt.X("t:T", title=None, scale=alt.Scale(type="utc"), axis=alt.Axis(labelExpr=nama_bulan, tickCount="month", grid=False))
    y = alt.Y("nilai:Q", title="Titik panas per minggu", axis=alt.Axis(labelExpr="replace(format(datum.value, ',.0f'), /,/g, '.')", tickCount=5))
    c = alt.Color("seri:N", scale=warna, legend=alt.Legend(title=None, orient="top", labelLimit=0, symbolOpacity=1, symbolType="circle",
                                                         columns=1 if pembanding else 0))
    petunjuk_p = ["Minggu", "Perkiraan", "Rentang 80%"]

    dp = alt.Chart(p).encode(x=x, color=c, tooltip=petunjuk_p)
    da = alt.Chart(a).encode(x=x, y=y, color=c, tooltip=["Minggu", "Titik panas"])
    if len(p) > 1:
        lapis = [dp.mark_area(opacity=0.22).encode(y=alt.Y("batas_bawah:Q", title="Titik panas per minggu"), y2="batas_atas:Q"),
                 dp.mark_line(strokeWidth=2).encode(y="perkiraan:Q"), da.mark_line(strokeWidth=2),
                 dp.mark_point(size=120, opacity=0).encode(y="perkiraan:Q"), da.mark_point(size=120, opacity=0)]
    else:
        lapis = [da.mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60)),
                 dp.mark_rule(strokeWidth=4, opacity=0.5).encode(y="batas_bawah:Q", y2="batas_atas:Q"),
                 dp.mark_point(size=110, filled=True, opacity=1).encode(y="perkiraan:Q")]
    for m, b in pembanding:
        b = siapkan(b, m)
        b["Perkiraan"] = b.perkiraan.map(angka)
        b["Rentang 80%"] = [f"{angka(l)} sampai {angka(h)}" if pd.notna(l) else "tanpa rentang" for l, h in zip(b.batas_bawah, b.batas_atas)]
        db = alt.Chart(b).encode(x=x, y=alt.Y("perkiraan:Q"), color=c, tooltip=["Minggu", alt.Tooltip("seri:N", title="Model"), *petunjuk_p[1:]])
        lapis += [db.mark_line(strokeWidth=2, strokeDash=[6, 4] if m == NAIF else [1, 0]), db.mark_point(size=120, opacity=0)]
    if parah is not None and len(parah):
        q = siapkan(parah, PARAH).assign(**{"Titik panas": lambda v: v.nilai.map(angka)})
        bentuk = alt.Shape("seri:N", scale=alt.Scale(domain=[PARAH], range=["triangle-down"]),
                           legend=alt.Legend(title=None, orient="bottom", labelLimit=0, symbolFillColor=w["teks"], symbolStrokeColor=w["teks"]))
        lapis.append(alt.Chart(q).mark_point(filled=True, size=70, yOffset=-11, color=w["teks"], opacity=1)
                     .encode(x=x, y=alt.Y("nilai:Q"), shape=bentuk, tooltip=["Minggu", "Titik panas"]))
    if dipilih is not None:
        tanda = pd.DataFrame({"t": pd.to_datetime([dipilih], unit="s", utc=True)})
        lapis.insert(0, alt.Chart(tanda).mark_rule(strokeDash=[4, 4], color="#8a94a3").encode(x=x))
    st.altair_chart(alt.layer(*lapis).properties(height=400 if pembanding else 320), width="stretch")


# ---------- halaman ----------
def minggu_depan():
    d = perkiraan[perkiraan.jenis == "minggu_depan"].iloc[0]
    sekarang = datetime.now(timezone.utc).timestamp()
    lewat = sekarang >= d.minggu_target + 7 * 86400
    st.title("Perkiraan minggu setelah data terakhir" if lewat else "Perkiraan minggu depan")
    st.subheader(rentang_minggu(d.minggu_target))
    st.write(f"Titik panas di Kalimantan Barat. Data terakhir sampai **{tanggal(info['minggu_data_terakhir'], 6)}**.")
    if lewat:
        st.warning("Minggu ini **sudah lewat**. Yang ditampilkan adalah minggu setelah data terakhir, bukan minggu depan "
                   "menurut kalender hari ini.", icon="⚠️")
    elif sekarang >= d.minggu_target:
        st.info("Minggu ini sedang berjalan.", icon="ℹ️")

    kotak_angka([("Tingkat siaga", siaga(d.siaga_perkiraan)), ("Perkiraan titik panas", angka(d.perkiraan)),
                 ("Rentang 80%", f"{angka(d.batas_bawah)} sampai {angka(d.batas_atas)}")])
    if d.siaga_batas_atas == d.siaga_perkiraan:
        st.write(f"Pada batas atas rentang, tingkatnya tetap **{siaga(d.siaga_batas_atas)}**.")
    else:
        st.write(f"Pada batas atas rentang, tingkatnya bisa mencapai **{siaga(d.siaga_batas_atas)}**.")
    if d.model_dipakai == "cadangan":
        st.info(f"**Model yang dipakai: {NAMA_MODEL['cadangan']}.** Data {info['cuaca_kosong']} belum lengkap, "
                "jadi perkiraan dibuat tanpa data cuaca.", icon="ℹ️")
    else:
        st.info(f"**Model yang dipakai: {NAMA_MODEL['utama']}.** Data hujan, Niño 3.4, dan IOD lengkap.", icon="ℹ️")

    batas_penggunaan(d)

    st.subheader("12 minggu terakhir dan perkiraannya")
    akhir = minggu.sort_values("minggu_mulai").tail(12)
    grafik(akhir.rename(columns={"minggu_mulai": "minggu", "titik_panas": "nilai"}),
           pd.DataFrame([d]).rename(columns={"minggu_target": "minggu"}).infer_objects())
    with st.expander("Lihat sebagai tabel"):
        st.dataframe(pd.DataFrame({"Minggu": akhir.minggu_mulai.map(rentang_minggu), "Titik panas": akhir.titik_panas.map(angka),
                                   "Hujan (mm)": akhir.hujan_mm.map(lambda v: angka(v, 1) if pd.notna(v) else "belum ada")}), hide_index=True)
    st.caption(f"Tingkat siaga: Rendah sampai {angka(floor(p75))} titik per minggu, Sedang sampai {angka(floor(p90))}, Tinggi di atasnya. "
               "Ambang ini dibuat kelompok dari data 2019-2025. Wilayahnya kotak kasar, bukan batas provinsi.")
    tombol_unduh(pd.DataFrame([d]).infer_objects(), f"titik_panas_kalbar_perkiraan_{tanggal_iso(d.minggu_target)}.csv", "Unduh perkiraan (CSV)")


def batas_penggunaan(d):
    """Batas penggunaan. Semua angka dihitung dari metrik dan perkiraan di aplikasi.db."""
    ada_2026 = (metrik.periode == "uji_2026").any()
    periode = "uji_2026" if ((metrik.periode == "uji_2026") & (metrik.bagian == "minggu_parah")).any() else "uji_2022_2025"
    nama_periode = "2026" if periode == "uji_2026" else "2022-2025"
    p = metrik[(metrik.periode == periode) & (metrik.bagian == "minggu_parah")].set_index("model")
    q = perkiraan[(perkiraan.jenis == periode) & (perkiraan.model == SARIMAX) & (perkiraan.minggu_parah == 1)]
    sx, nv, n = p.mae[SARIMAX], p.mae[NAIF], len(q)
    rendah, atas = (q.perkiraan < q.nilai_asli).sum(), (q.nilai_asli > q.batas_atas).sum()
    baris = [
        "- **Bukan peringatan resmi.** Ambang dan perkiraan ini dibuat kelompok untuk tugas kuliah. Keputusan di lapangan tetap "
        "mengikuti peringatan instansi yang berwenang (misalnya BMKG dan BPBD).",
        f"- **{'Lemah pada minggu parah' if sx > nv else 'Minggu parah'}.** "
        + ("Uji 2026 tidak punya minggu parah, jadi angka ini dari 2022-2025. " if ada_2026 and periode != "uji_2026" else "")
        + f"Pada {n} minggu parah {nama_periode}, rata-rata meleset {angka(sx)} titik, "
        f"{'lebih buruk' if sx > nv else 'lebih baik'} daripada sekadar menganggap minggu depan sama dengan minggu ini ({angka(nv)}). "
        f"Perkiraan titiknya terlalu rendah pada {rendah} dari {n} minggu; angka asli melewati batas atas rentang pada {atas} "
        f"di antaranya, dan masuk rentang pada {int(p.minggu_masuk_rentang[SARIMAX])}."]
    c = metrik[(metrik.periode == "uji_2026") & (metrik.bagian == "cadangan") & (metrik.model == SARIMAX)]
    bukti = f"pada uji 2026 baru dipakai {int(c.n.iloc[0])} minggu" if len(c) else "belum pernah dipakai pada uji dengan model beku"
    cadangan = ("Model cadangan (tanpa cuaca) dipakai bila data cuaca belum terbit. Dalam uji yang ada ia tidak terlihat jelas lebih buruk "
                f"daripada model utama, tetapi buktinya terbatas: {bukti}.")
    if d.model_dipakai == "cadangan":
        baris.append(f"- **Minggu ini memakai model cadangan.** {cadangan}")
    else:
        baris.append(f"- {cadangan}")
    if len(ukuran):
        gagal = int((ukuran.terpenuhi == 0).sum())
        lulus = ukuran[(ukuran.terpenuhi == 1) & (ukuran.jenis_ukuran == "mae")]      # hanya ukuran MAE yang punya CI
        ragu = (lulus.ci95_bawah <= 0) & (lulus.ci95_atas >= 0)
        if gagal:
            teks = f"- Pada uji 2026, {gagal} dari {len(ukuran)} ukuran berhasil tidak terpenuhi"
        else:
            teks = f"- Pada uji 2026, semua {len(ukuran)} ukuran berhasil terpenuhi"
        if len(lulus) and ragu.all():
            teks += ", dan yang terpenuhi pun tidak pasti (CI selisihnya memuat nol)."
        elif ragu.any():
            teks += ", dan sebagian yang terpenuhi tidak pasti (CI selisihnya memuat nol)."
        else:
            teks += "."
        baris.append(teks)
    with st.container(border=True):
        st.markdown("**⚠️ Batas penggunaan**\n\n" + "\n".join(baris))
        if len(ukuran):
            st.page_link(HALAMAN_EVALUASI, label="Lihat Evaluasi 2026", icon="📊")


def riwayat():
    st.title("Riwayat perkiraan")
    semua = perkiraan[perkiraan.jenis != "minggu_depan"].copy()
    tahun = semua.minggu_target.map(lambda u: datetime.fromtimestamp(u, timezone.utc).year)
    semua["kelompok"] = tahun.astype(str).where(semua.jenis == "uji_2022_2025", "Uji 2026")
    naif = semua[semua.model == NAIF].set_index(["jenis", "minggu_target"]).perkiraan
    d = semua[semua.model == SARIMAX].sort_values("minggu_target")

    k = st.columns([1, 2])
    pilihan = list(dict.fromkeys(d.kelompok))
    kelompok = k[0].selectbox("Tahun", pilihan[::-1])
    g = d[d.kelompok == kelompok]
    pilih = k[1].selectbox("Minggu", list(g.minggu_target)[::-1], format_func=rentang_minggu)
    b = g[g.minggu_target == pilih].iloc[0]
    banding = st.pills("Bandingkan dengan", [LGBM, NAIF], selection_mode="multi", key="banding")
    if b.jenis == "uji_2022_2025":
        st.caption("Uji mundur, periode pengembangan: untuk tiap tahun, model dilatih dengan data sebelum tahun itu. "
                   "Hasil periode ini sudah dipakai mengambil keputusan tentang model. " + CUACA_BELAKANGAN)
    else:
        st.caption("Uji mundur dengan model yang sudah dibekukan. " + CUACA_BELAKANGAN)

    masuk = b.batas_bawah <= b.nilai_asli <= b.batas_atas
    kotak_angka([("Angka asli", angka(b.nilai_asli)), ("Perkiraan", angka(b.perkiraan)),
                 ("Rentang 80%", f"{angka(b.batas_bawah)} sampai {angka(b.batas_atas)}")])
    arah = "di atas batas atas" if b.nilai_asli > b.batas_atas else "di bawah batas bawah"
    baris = [f"- {'✅ Angka asli **masuk rentang**' if masuk else f'❌ Angka asli **di luar rentang**, {arah}'}.",
             f"- Tingkat siaga: perkiraan **{siaga(b.siaga_perkiraan)}**, batas atas **{siaga(b.siaga_batas_atas)}**, "
             f"kenyataannya **{siaga(b.siaga_aktual)}**.",
             f"- Model yang dipakai: **{NAMA_MODEL[b.model_dipakai]}**.",
             f"- Pembanding \"sama dengan minggu ini\": {angka(naif[(b.jenis, pilih)])}."]
    if LGBM in banding:
        l = semua[(semua.model == LGBM) & (semua.jenis == b.jenis) & (semua.minggu_target == pilih)].iloc[0]
        kena_l = l.batas_bawah <= l.nilai_asli <= l.batas_atas
        baris.append(f"- LightGBM conformal: {angka(l.perkiraan)}, rentang {angka(l.batas_bawah)} sampai {angka(l.batas_atas)}, "
                     f"angka asli {'masuk rentang' if kena_l else 'di luar rentang'}.")
    m = minggu[minggu.minggu_mulai == pilih]
    if len(m) and m.hari_kosong.iloc[0] > 0:
        baris.append(f"- ⚠️ {m.hari_kosong.iloc[0]} hari tanpa data satelit, jadi angka aslinya bisa terlalu rendah.")
    if len(m) and (m.tanpa_type.iloc[0] or 0) > 0:      # kosong untuk minggu sebelum uji 2026
        baris.append(f"- ⚠️ {angka(m.tanpa_type.iloc[0])} titik tanpa keterangan jenis ikut dihitung.")
    st.markdown("\n".join(baris))

    kena = ((g.nilai_asli >= g.batas_bawah) & (g.nilai_asli <= g.batas_atas)).sum()
    gs = semua[semua.kelompok == kelompok]
    st.subheader(kelompok if kelompok.startswith("Uji") else f"Tahun {kelompok}")
    st.write(f"Angka asli masuk rentang SARIMAX pada **{kena} dari {len(g)} minggu**. Garis tegak putus-putus menandai minggu yang dipilih.")
    h = g.rename(columns={"minggu_target": "minggu", "nilai_asli": "nilai"})
    kolom = ["minggu", "perkiraan", "batas_bawah", "batas_atas"]
    pemb = [(m, gs[gs.model == m].sort_values("minggu_target").rename(columns={"minggu_target": "minggu"})[kolom])
            for m in (LGBM, NAIF) if m in banding]
    grafik(h[["minggu", "nilai"]], h[kolom], dipilih=pilih, pembanding=pemb, parah=h[h.minggu_parah == 1][["minggu", "nilai"]],
           nama=f"{SARIMAX}, rentang 80%" if pemb else PERKIRAAN)
    k_parah = int((g.minggu_parah == 1).sum())
    if b.jenis == "uji_2022_2025":
        definisi = (f"Segitiga = minggu parah: 10% minggu dengan angka asli tertinggi dari seluruh uji 2022-2025 "
                    f"({(d.jenis == 'uji_2022_2025').sum()} minggu). "
                    f"Karena dihitung dari empat tahun sekaligus, tahun ini punya {k_parah}.")
    else:
        definisi = (f"Segitiga = minggu parah: angka asli di atas ambang Tinggi (lebih dari {angka(floor(p90))} titik). "
                    f"Periode ini punya {k_parah}.")
    if NAIF in banding:
        definisi += " \"Sama dengan minggu ini\" adalah angka asli minggu sebelumnya, jadi garisnya tampak seperti garis angka asli yang digeser satu minggu."
    st.caption(definisi)
    ringkasan_tahun(gs, kelompok)
    if kelompok == "Uji 2026" and len(pantau):
        pantauan_cakupan()
    with st.expander("Lihat sebagai tabel"):
        st.dataframe(pd.DataFrame({
            "Minggu": g.minggu_target.map(rentang_minggu), "Angka asli": g.nilai_asli.map(angka), "Perkiraan": g.perkiraan.map(angka),
            "Rentang 80%": [f"{angka(l)} sampai {angka(u)}" for l, u in zip(g.batas_bawah, g.batas_atas)],
            "Siaga perkiraan": g.siaga_perkiraan, "Siaga batas atas": g.siaga_batas_atas, "Siaga sebenarnya": g.siaga_aktual,
            "Model": g.model_dipakai, "Minggu parah": g.minggu_parah.map({1: "ya", 0: ""}),
            **kolom_pembanding(gs, g.minggu_target, banding)}), hide_index=True)
    nama = "uji_2026" if kelompok == "Uji 2026" else kelompok
    asal = ("Periode 2022-2025 adalah uji mundur masa pengembangan, bukan perkiraan yang dibuat saat itu."
            if b.jenis == "uji_2022_2025" else "Uji mundur dengan model beku.")
    tombol_unduh(gs, f"titik_panas_kalbar_riwayat_{nama}.csv", f"Unduh riwayat {kelompok} (CSV)", asal + " Berisi ketiga model.")


def kolom_pembanding(gs, urutan, banding):
    k = {}
    for m in (LGBM, NAIF):
        if m in banding:
            x = gs[gs.model == m].set_index("minggu_target").reindex(urutan)
            k[m] = x.perkiraan.map(angka).values
            if m == LGBM:
                k[f"Rentang {m}"] = [f"{angka(l)} sampai {angka(u)}" for l, u in zip(x.batas_bawah, x.batas_atas)]
    return k


def ringkasan_tahun(gs, kelompok):
    """MAE dan masuk rentang ketiga model untuk satu tahun, dihitung dari baris perkiraan tahun itu."""
    baris = []
    for m in (SARIMAX, LGBM, NAIF):
        x = gs[gs.model == m]
        mae = (x.perkiraan - x.nilai_asli).abs().mean()
        if x.batas_bawah.notna().all():
            k = int(((x.nilai_asli >= x.batas_bawah) & (x.nilai_asli <= x.batas_atas)).sum())
            masuk = f"{k} dari {len(x)} ({persen(k / len(x))})"
        else:
            masuk = "–"
        baris.append({"Cara": m, "Rata-rata meleset (MAE)": angka(mae), "Masuk rentang": masuk})
    n = len(gs[gs.model == SARIMAX])
    st.markdown(f"**Angka {'periode ini' if kelompok.startswith('Uji') else 'tahun ini'} saja ({n} minggu)**")
    st.table(pd.DataFrame(baris).set_index("Cara"))
    if not kelompok.startswith("Uji"):
        st.caption("Hanya satu tahun. Ringkasan seluruh 2022-2025 ada di halaman Cara kerja.")


def pantauan_cakupan():
    """Cakupan bergulir 8 minggu dari tabel pantau_cakupan. Hanya dipantau, model tidak dikalibrasi ulang."""
    st.subheader("Pantauan cakupan, 8 minggu terakhir")
    p = pantau.sort_values("minggu_target")
    akhir, kuartal = p.iloc[-1], p.tail(13)
    st.write(f"Pada 8 minggu terakhir, angka asli masuk rentang pada **{int(akhir.masuk_8_terakhir)} dari 8 minggu**; "
             f"pada 13 minggu terakhir **{kuartal.masuk.sum()} dari 13** ({kuartal.meleset_atas.sum()} di atas batas atas, "
             f"{kuartal.meleset_bawah.sum()} di bawah batas bawah). Targetnya sekitar 80%, garis putus-putus.")
    d = p[p.masuk_8_terakhir.notna()].assign(t=lambda x: pd.to_datetime(x.minggu_target, unit="s", utc=True),
                                             Minggu=lambda x: x.minggu_target.map(rentang_minggu),
                                             Model=lambda x: x.model_dipakai.map(NAMA_MODEL),
                                             Masuk=lambda x: x.masuk_8_terakhir.astype(int).astype(str) + " dari 8")
    nama_bulan = f"{BULAN}[utcmonth(datum.value)]"
    x = alt.X("t:T", title=None, scale=alt.Scale(type="utc"), axis=alt.Axis(labelExpr=nama_bulan, tickCount="month", grid=False))
    y = alt.Y("masuk_8_terakhir:Q", title="Masuk rentang dari 8 minggu", scale=alt.Scale(domain=[0, 8]), axis=alt.Axis(tickCount=4))
    garis = alt.Chart(d).mark_line(strokeWidth=2, color="#8a94a3").encode(x=x, y=y)
    titik = alt.Chart(d).mark_point(size=60, filled=True).encode(
        x=x, y=y, color=alt.Color("Model:N", scale=alt.Scale(domain=list(NAMA_MODEL.values()), range=["#2a78d6", "#eb6834"]),
                                  legend=alt.Legend(title=None, orient="top")), tooltip=["Minggu", "Masuk", "Model"])
    target = alt.Chart(pd.DataFrame({"y": [6.4]})).mark_rule(strokeDash=[4, 4], color="#8a94a3").encode(y="y:Q")
    st.altair_chart(alt.layer(target, garis, titik).properties(height=220), width="stretch")
    st.caption("Hanya dipantau. Model tidak dikalibrasi ulang walaupun cakupannya turun. Tujuh minggu pertama tidak punya 8 minggu sebelumnya.")


ALUR = """digraph {
  rankdir=TB; bgcolor="transparent"; nodesep=0.25; ranksep=0.35;
  node [shape=box, style="rounded,filled", fillcolor="#f3f5f8", color="#8a94a3", fontcolor="#191919", fontname="sans-serif", fontsize=13, margin="0.16,0.09"];
  edge [color="#8a94a3"];
  a [label="NASA FIRMS\\ntitik panas harian"]; b [label="CHIRPS v3\\nhujan harian"]; c [label="NOAA\\nNiño 3.4 dan IOD"];
  d [label="1. Olah per minggu\\nSenin sampai Minggu, kotak Kalimantan Barat"];
  e [label="2. Susun masukan model\\nriwayat titik panas, musim,\\nhujan minggu ini dan rata-rata 4 dan 8 minggu,\\nNiño dan IOD 8 minggu sebelumnya"];
  f [label="3. Latih sekali, lalu bekukan\\ndata sampai 28 Des 2025"];
  g [label="4. Perkirakan satu minggu ke depan\\nangka, rentang 80%, tingkat siaga"];
  h [label="5. Evaluasi\\nbandingkan dengan angka asli"];
  {a b c} -> d -> e -> f -> g -> h;
}"""


def cara_kerja():
    st.title("Cara kerja")
    st.subheader("Dari data sampai evaluasi")
    st.graphviz_chart(ALUR, width="stretch")

    st.subheader("Model")
    st.markdown(
        "- **Utama:** SARIMAX, memakai riwayat titik panas, musim, hujan, Niño 3.4, dan IOD.\n"
        "- **Cadangan:** SARIMAX tanpa hujan, Niño 3.4, dan IOD. Dipakai bila satu saja data cuaca itu belum tersedia. "
        "Data yang kosong tidak diisi dengan tebakan.\n"
        "- Modelnya sudah dibekukan. Aplikasi ini hanya menampilkan hasil, tidak melatih ulang.\n"
        f"- **Tingkat siaga** ditentukan dari perkiraan: Rendah sampai {angka(floor(p75))} titik per minggu, Sedang sampai {angka(floor(p90))}, "
        "Tinggi di atasnya. Batasnya persentil 75 dan 90 dari data 2019-2025, dibuat kelompok, bukan ambang resmi.")

    t = metrik[metrik.periode == "uji_2022_2025"]
    evaluasi("Evaluasi 2022-2025", t, perkiraan[(perkiraan.jenis == "uji_2022_2025") & (perkiraan.model == SARIMAX)], "uji_2022_2025")
    if (metrik.periode == "uji_2026").any():
        st.page_link(HALAMAN_EVALUASI, label="Hasil uji 2026 dengan model beku ada di halaman Evaluasi 2026", icon="📊")

    st.subheader("Keterbatasan lain")
    st.markdown(
        "- Wilayahnya kotak kasar (lintang -3,1 sampai 2,1; bujur 108,6 sampai 114,2), bukan batas provinsi.\n"
        "- Dalam data 2019-2025, musim kebakaran yang parah hanya 2019 dan 2023. Yang masuk evaluasi 2022-2025 hanya 2023.\n"
        "- Data hujan dan IOD bisa terlambat terbit. Bila itu terjadi, yang dipakai model cadangan.\n"
        "- Titik panas adalah deteksi satelit, bukan jumlah kebakaran yang sudah diperiksa di lapangan.")
    tahun = minggu.minggu_mulai.map(lambda u: datetime.fromtimestamp(u, timezone.utc).year)
    lama, baru = minggu.titik_panas[tahun <= 2025], minggu.titik_panas[tahun >= 2026]
    if len(baru) and baru.max() > lama.max():
        st.markdown(f"- Minggu terparah 2026 ({angka(baru.max())} titik) melebihi minggu terparah data latih ({angka(lama.max())}). "
                    "Model belum pernah melihat kebakaran sebesar itu.")
    st.subheader("Sumber data")
    st.markdown("NASA FIRMS (VIIRS NOAA-20), CHIRPS v3 (UCSB Climate Hazards Center), Niño 3.4 dan Dipole Mode Index (NOAA PSL). "
                "Kode: [github.com/sihitam/karhutla-kalbar](https://github.com/sihitam/karhutla-kalbar).")


def evaluasi_2026():
    st.title("Evaluasi 2026")
    t = metrik[metrik.periode == "uji_2026"]
    if not len(t):
        st.info("Uji 2026 belum dijalankan. Halaman ini terisi setelah data 2026 diuji dengan model beku.", icon="ℹ️")
        return
    d = perkiraan[(perkiraan.jenis == "uji_2026") & (perkiraan.model == SARIMAX)]
    st.write(f"Model beku diuji pada {len(d)} minggu, {tanggal(d.minggu_target.min())} sampai {tanggal(d.minggu_target.max(), 6)}, "
             "tanpa dilatih ulang. Ukuran berhasil ditetapkan sebelum uji.")
    if len(ukuran):
        tabel_ukuran()
    evaluasi("Ringkasan per model", t, d, "uji_2026")


def tabel_ukuran():
    st.subheader("Ukuran berhasil")
    baris = []
    for r in ukuran.itertuples():
        if r.jenis_ukuran == "cakupan":
            kriteria = f"Cakupan mendekati {persen(r.nilai_pembanding)} (uji Kupiec p ≥ 0,05)"
            model = f"{int(r.minggu_masuk)} dari {int(r.n)} ({persen(r.nilai_model)})"
            banding = f"target {persen(r.nilai_pembanding)}; p Kupiec = {angka(r.p_kupiec, 3)}"
            selisih = ci = "–"
        else:
            kriteria = r.ukuran
            model, banding = angka(r.nilai_model), angka(r.nilai_pembanding)
            selisih = ("+" if r.selisih > 0 else "") + angka(r.selisih)
            ci = f"{angka(r.ci95_bawah)} sampai {angka(r.ci95_atas)}"
            if r.ci95_bawah <= 0 <= r.ci95_atas:
                ci += ", memuat nol: tidak pasti"
        baris.append({"Kriteria": kriteria, "Status": "✅ Lulus" if r.terpenuhi else "❌ Gagal", SARIMAX: model,
                      "Pembanding atau target": banding, "Selisih MAE": selisih, "CI 95% selisih": ci})
    st.table(pd.DataFrame(baris).set_index("Kriteria"))
    catatan = ["Selisih = MAE SARIMAX dikurangi MAE pembanding; positif berarti SARIMAX lebih buruk. "
               "CI 95% dari bootstrap blok. Bila CI memuat nol, menang atau kalahnya tidak pasti.",
               "Cakupan dinilai dengan uji Kupiec yang ditetapkan sebelum uji, jadi CI cakupan tidak dihitung."]
    c = ukuran[ukuran.jenis_ukuran == "cakupan"]
    if len(c):
        n = int(c.n.iloc[0])
        # rentang lolos 35-45 dihitung untuk n = 50 (diperiksa peninjau T3/T4); untuk n lain hanya kalimat umum
        catatan.append(f"Uji Kupiec dengan {n} minggu daya ujinya lemah"
                       + (": 35 sampai 45 minggu masuk rentang semuanya lolos" if n == 50 else "")
                       + ", jadi lolos pun tidak membuktikan cakupannya 80%.")
    if len(c) and not c.terpenuhi.iloc[0] and 0.01 <= c.p_kupiec.iloc[0] < 0.05:
        catatan.append(f"p = {angka(c.p_kupiec.iloc[0], 3)} hanya tipis di bawah 0,05: kegagalannya tipis, tetapi statusnya tetap Gagal "
                       "karena kriterianya ditetapkan sebelum uji.")
    st.caption(" ".join(catatan))


def tabel_metrik(t):
    t = t.sort_values("mae")
    st.table(pd.DataFrame({
        "Cara": t.model, "Rata-rata meleset (MAE)": t.mae.map(angka),
        "Masuk rentang": [f"{int(r.minggu_masuk_rentang)} dari {r.n} ({persen(r.cakupan)})" if pd.notna(r.cakupan) else "–" for r in t.itertuples()],
        "Lebar rentang": [angka(v) if pd.notna(v) else "–" for v in t.lebar_rata2]}).set_index("Cara"))


def evaluasi(judul, t, d, periode):
    st.subheader(judul)
    s = t[t.bagian == "semua"].set_index("model")
    st.write(f"Diuji pada {s.n[SARIMAX]} minggu. Targetnya, angka asli masuk rentang pada sekitar 80% minggu.")
    tabel_metrik(t[t.bagian == "semua"])
    if periode == "uji_2022_2025":
        st.caption("Untuk tiap tahun, model dilatih ulang dengan data sebelum tahun itu, sebelum model dibekukan. "
                   "Periode ini sudah dipakai mengambil keputusan tentang model, jadi bukan uji yang sepenuhnya baru. " + CUACA_BELAKANGAN)
    else:
        st.caption("Uji mundur dengan model yang sudah dibekukan; minggu yang data cuacanya kosong memakai model cadangan. " + CUACA_BELAKANGAN)

    if periode == "uji_2026":
        rincian_2026(t)
    q = d[d.minggu_parah == 1]
    if len(q):
        minggu_parah(t, q, periode)
    else:
        st.write("Tidak ada minggu parah pada periode ini.")
    ketepatan_siaga(d, periode)


def rincian_2026(t):
    for bagian, judul in [("model_utama", "Minggu dengan model utama (cuaca lengkap)"),
                          ("cadangan", "Minggu dengan model cadangan (data cuaca belum terbit)"),
                          ("tanpa_minggu_bertanda_type", "Tanpa minggu yang memuat titik tanpa keterangan jenis")]:
        b = t[t.bagian == bagian]
        if len(b):
            st.markdown(f"**{judul}**")
            tabel_metrik(b)
    st.caption("Baris minggu model utama dan minggu model cadangan berasal dari minggu yang berbeda, jadi MAE-nya tidak bisa "
               "dibandingkan langsung untuk menilai model cadangan. "
               "Pada minggu cadangan, LightGBM conformal pembanding juga memakai versi tanpa cuaca. Titik FIRMS sejak 1 September 2026 "
               "(minggu mulai 31 Agustus) adalah data cepat (near real time) tanpa keterangan jenis, jadi semuanya dihitung. "
               "Data latih hanya menghitung titik yang diduga kebakaran vegetasi.")


def minggu_parah(t, q, periode):
    p = t[t.bagian == "minggu_parah"].set_index("model")
    sx, nv = p.mae[SARIMAX], p.mae[NAIF]
    atas, bawah = (q.nilai_asli > q.batas_atas).sum(), (q.nilai_asli < q.batas_bawah).sum()
    tahun = q.minggu_target.map(lambda u: datetime.fromtimestamp(u, timezone.utc).year).value_counts().sort_index()
    per_tahun = ", ".join(f"{n} dari {th}" for th, n in tahun.items())
    asal = "10% minggu dengan titik panas terbanyak" if periode == "uji_2022_2025" else "minggu di atas ambang Tinggi"
    st.markdown(f"#### Kelemahan: minggu parah ({len(q)} minggu, {asal})")
    st.warning(f"Pada minggu parah, perkiraan model ini **{'lebih buruk' if sx > nv else 'lebih baik'}** daripada sekadar menganggap "
               f"minggu depan sama dengan minggu ini: rata-rata meleset {angka(sx)} titik, dibanding {angka(nv)}.", icon="⚠️")
    tabel_metrik(t[t.bagian == "minggu_parah"])
    st.markdown(
        f"- Asal minggunya: {per_tahun}.\n"
        f"- Perkiraan **terlalu rendah pada {(q.perkiraan < q.nilai_asli).sum()} dari {len(q)} minggu**.\n"
        f"- Angka asli di luar rentang pada {atas + bawah} minggu: {atas} di atas batas atas, {bawah} di bawah batas bawah.")


def ketepatan_siaga(d, periode):
    st.markdown("**Seberapa sering tingkat siaganya tepat?**")
    tingkat = list(TANDA)
    for kolom, nama in [("siaga_perkiraan", "Tingkat dari perkiraan"), ("siaga_batas_atas", "Tingkat dari batas atas rentang")]:
        x = pd.crosstab(d.siaga_aktual, d[kolom]).reindex(index=tingkat, columns=tingkat, fill_value=0)
        x.index, x.columns = [f"Sebenarnya {i}" for i in tingkat], [f"Disebut {i}" for i in tingkat]
        st.caption(f"{nama} (jumlah minggu)")
        st.table(x)
    if periode == "uji_2022_2025":
        st.caption("Ambang siaganya dihitung dari data 2019-2025, jadi sudah memuat periode ini. Tabel ini gambaran, bukan uji yang bersih.")
    tinggi = d[d.siaga_aktual == "Tinggi"]
    if not len(tinggi):
        return
    benar, benar_atas = (tinggi.siaga_perkiraan == "Tinggi").sum(), (tinggi.siaga_batas_atas == "Tinggi").sum()
    keliru = ((d.siaga_batas_atas == "Tinggi") & (d.siaga_aktual != "Tinggi")).sum()
    st.write(f"Dari {len(tinggi)} minggu yang sebenarnya Tinggi, {benar} yang disebut Tinggi oleh perkiraan. Batas atas rentang menangkap "
             f"{benar_atas}, tetapi juga menyebut Tinggi pada {keliru} minggu yang ternyata tidak. Karena itu keduanya ditampilkan bersama.")


# ---------- jalankan ----------
st.set_page_config(page_title="Titik Panas Kalimantan Barat", page_icon="🔥", layout="centered")
if not DB.exists():
    st.error("Data aplikasi belum ada. Jalankan `python src/09_siapkan_data_web.py` lebih dulu.")
    st.stop()
minggu, perkiraan, metrik, info, pantau, ukuran = muat(str(DB), DB.stat().st_mtime)
# titik panas selalu bilangan bulat: ambang 241,75 ditulis "sampai 241", karena 242 sudah tingkat berikutnya
p75, p90 = float(info["ambang_p75"]), float(info["ambang_p90"])
HALAMAN_EVALUASI = st.Page(evaluasi_2026, title="Evaluasi 2026", icon="📊", url_path="evaluasi-2026")
st.navigation([st.Page(minggu_depan, title="Minggu depan", icon="📅", default=True),
               st.Page(riwayat, title="Riwayat", icon="📈", url_path="riwayat"),
               HALAMAN_EVALUASI,
               st.Page(cara_kerja, title="Cara kerja", icon="🔎", url_path="cara-kerja")], position="top").run()
