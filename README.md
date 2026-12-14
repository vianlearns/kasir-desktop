# Kasir Desktop

Aplikasi POS desktop offline untuk Windows 10/11. Aplikasi dibuat dengan Python, PySide6, SQLAlchemy, SQLite, Argon2, ReportLab, dan openpyxl.

## Fitur yang tersedia

- Login lokal dengan password Argon2, PIN kasir ber-hash dengan pembatasan percobaan, dan peran Owner, Admin, serta Kasir.
- Dashboard operasional, katalog produk/kategori, persediaan, pergerakan stok, pemasok, pembelian tunai, dan HPP moving average.
- POS dengan kuantitas pecahan, diskon item dan transaksi, pajak yang dapat diatur, pembayaran tunai, kembalian, serta stok atomik.
- Pratinjau struk, simpan struk PDF, dan cetak melalui printer Windows ukuran A4.
- Riwayat transaksi, persetujuan refund sebagian, void dengan pembalikan stok, shift kasir, dan pengeluaran operasional.
- Ringkasan laba, ekspor PDF/Excel, pengelolaan pengguna, audit log, backup SQLite konsisten, dan restore tervalidasi.

## Menjalankan aplikasi

Gunakan Python 3.13 pada Windows 10/11. Gunakan interpreter yang sama saat membuat environment, memasang dependency, dan menjalankan aplikasi. Jangan membuat ulang `.venv` dengan versi Python berbeda setelah dependency terpasang karena extension native tidak lintas versi.

```powershell
# Opsi 1: uv (uv venv tidak menyediakan pip secara default)
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m app.main
```

Atau, jika memakai Python Launcher standar:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.main
```

Saat pertama kali dijalankan, aplikasi meminta pembuatan akun Owner. Gunakan password minimal 8 karakter. Setelah itu masuk melalui layar login dan buat akun Admin/Kasir dari menu Pengguna. Akun Kasir harus memakai PIN 4–6 angka untuk konfirmasi pembayaran.

Database utama dibuat di `%LOCALAPPDATA%\KasirDesktop\kasir.db`. Aplikasi berjalan offline dan tidak mengirim data ke layanan luar. File backup dapat disimpan ke lokasi pilihan Owner melalui menu Audit & backup.

## Catatan penggunaan

1. Owner mengatur nama toko serta pajak pada Pengaturan toko.
2. Tambahkan produk; masukkan stok awal dari menu Persediaan dengan alasan `Stok awal`.
3. Catat penerimaan barang dari menu Pembelian agar stok dan biaya rata-rata diperbarui bersama.
4. Kasir membuka shift sebelum transaksi. Owner/Admin juga dapat menggunakan shift untuk mencatat arus kas secara lengkap.
5. Refund dan void membutuhkan akun Owner/Admin. Data finansial disimpan sebagai catatan dan tidak dihapus.

Nilai uang disimpan sebagai rupiah bulat. Kuantitas persediaan memiliki presisi tiga angka desimal. Pajak dikeluarkan dari perhitungan pendapatan pada laporan laba.

