"""Jalankan seluruh alur: model -> basis data -> dasbor.   python src/run_all.py
Tambahkan --pengujian untuk menjalankan juga pengujian lanjutan (sekitar 1 menit)."""
import importlib.util, sys
from pathlib import Path
S = Path(__file__).parent


def muat(nama):
    sp = importlib.util.spec_from_file_location(nama, S / f"{nama}.py"); m = importlib.util.module_from_spec(sp)
    sys.path.insert(0, str(S)); sp.loader.exec_module(m); return m


if __name__ == "__main__":
    muat("02_jalankan_model").main()
    muat("03_simpan_basis_data").main()
    muat("04_buat_dasbor").main()
    if "--pengujian" in sys.argv:
        muat("05_pengujian").main()
