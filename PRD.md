# Product Requirements Document (PRD)

# Aplikasi Kasir Desktop (Point of Sale)

**Versi:** 1.0\
**Status:** Draft untuk implementasi\
**Bahasa aplikasi:** Bahasa Indonesia\
**Target platform:** Windows 10 dan Windows 11\
**Mode operasi:** Offline, satu komputer, satu cabang\
**Stack utama:** Python, PySide6, SQLite

------------------------------------------------------------------------

## 1. Ringkasan Produk

Aplikasi Kasir Desktop adalah aplikasi Point of Sale (POS) untuk
membantu usaha umum mengelola transaksi penjualan, produk, persediaan,
pembelian dari pemasok, pengeluaran operasional, kasir, dan laporan
usaha.

Aplikasi ditujukan untuk berbagai jenis usaha skala kecil hingga
menengah. Sistem tidak dibuat khusus untuk satu industri. Pemilik dapat
mengatur kategori, produk, satuan, harga, pajak, dan identitas toko
sesuai kebutuhan usahanya.

Aplikasi berjalan secara lokal pada satu komputer Windows dan tetap
dapat digunakan tanpa koneksi internet. Seluruh data utama disimpan
dalam database SQLite lokal.

### 1.1 Tujuan Produk

-   Mempercepat dan mempermudah proses transaksi penjualan.
-   Menyediakan pencatatan produk dan persediaan yang konsisten.
-   Mencatat pembelian barang dari pemasok.
-   Mengelola kas masuk dan kas keluar yang relevan dengan operasional.
-   Menyediakan laporan penjualan, persediaan, dan keuntungan.
-   Menyediakan kontrol akses berdasarkan peran pengguna.
-   Mengurangi risiko kehilangan atau perubahan data transaksi tanpa
    jejak.

### 1.2 Sasaran Pengguna

-   **Owner:** pemilik usaha yang mengawasi seluruh kegiatan.
-   **Admin:** petugas yang mengelola operasional, produk, persediaan,
    dan laporan.
-   **Kasir:** petugas yang menjalankan transaksi penjualan dan shift
    kasir.

### 1.3 Batasan Produk

Versi awal memiliki batasan berikut:

-   Satu toko atau cabang.
-   Satu komputer untuk seluruh aktivitas.
-   Tidak mendukung sinkronisasi antarperangkat.
-   Tidak membutuhkan koneksi internet untuk fitur inti.
-   Pembayaran penjualan hanya tunai.
-   Pembayaran pembelian pemasok hanya tunai.
-   Tidak ada modul pelanggan atau CRM.
-   Tidak ada variasi produk seperti ukuran atau warna.
-   Tidak ada integrasi perangkat pemindai barcode.
-   Tidak ada integrasi cash drawer.
-   Tidak ada mekanisme pembaruan otomatis.
-   Tidak ada layanan cloud atau multi-tenant.

------------------------------------------------------------------------

## 2. Platform dan Teknologi

  Area                 Keputusan
  -------------------- ------------------------------------
  Bahasa pemrograman   Python
  Framework desktop    PySide6
  Database             SQLite
  ORM/data access      SQLAlchemy
  Validasi data        Pydantic
  Pembuatan PDF        ReportLab
  Ekspor Excel         openpyxl
  Sistem operasi       Windows 10 dan Windows 11
  Cara menjalankan     Melalui Python interpreter
  Distribusi           Source code dan environment Python
  Koneksi internet     Tidak diperlukan untuk fitur inti

### 2.1 Cara Menjalankan Aplikasi

Aplikasi dijalankan melalui Python interpreter, bukan executable atau
installer `.exe`.

Contoh alur pengembangan dan menjalankan aplikasi:

``` bash
python -m venv .venv

# Windows
.venv\Scripts\activate

pip install -r requirements.txt

python -m app.main
```

File `requirements.txt` harus memuat seluruh dependency yang diperlukan.
Dokumentasi proyek harus menjelaskan versi Python yang didukung,
instalasi dependency, konfigurasi database, dan cara menjalankan
aplikasi.

### 2.2 Rekomendasi Arsitektur

Gunakan pemisahan tanggung jawab agar antarmuka, aturan bisnis, dan
database tidak saling bergantung secara langsung.

``` text
pos-desktop/
├── app/
│   ├── main.py
│   ├── ui/
│   │   ├── windows/
│   │   ├── dialogs/
│   │   └── widgets/
│   ├── modules/
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── sales/
│   │   ├── products/
│   │   ├── inventory/
│   │   ├── purchases/
│   │   ├── suppliers/
│   │   ├── expenses/
│   │   ├── shifts/
│   │   ├── reports/
│   │   └── settings/
│   ├── services/
│   ├── models/
│   ├── repositories/
│   ├── database/
│   └── utils/
├── assets/
├── tests/
├── requirements.txt
├── config.py
├── README.md
└── .gitignore
```

Struktur tersebut merupakan rekomendasi awal dan dapat disesuaikan
selama implementasi tanpa mengubah kebutuhan produk.

------------------------------------------------------------------------

## 3. Pengguna dan Hak Akses

Sistem memiliki tiga peran: Owner, Admin, dan Kasir.

  Fitur                           Owner   Admin           Kasir
  ------------------------------ ------- ------- ------------------------
  Dashboard                         ✓       ✓              ---
  Transaksi penjualan               ✓       ✓               ✓
  Riwayat transaksi                 ✓       ✓     Sesuai shift/hak akses
  Kelola produk                     ✓       ✓              ---
  Kelola kategori                   ✓       ✓              ---
  Kelola persediaan                 ✓       ✓              ---
  Kelola pemasok                    ✓       ✓              ---
  Catat pembelian                   ✓       ✓              ---
  Catat pengeluaran                 ✓       ✓              ---
  Laporan                           ✓       ✓              ---
  Kelola pengguna                   ✓      ---             ---
  Pengaturan toko                   ✓      ---             ---
  Backup dan restore                ✓      ---             ---
  Melihat audit log                 ✓       ✓              ---
  Menyetujui pembatalan/refund      ✓       ✓              ---
  Mengelola shift kasir             ✓       ✓       ✓ (shift sendiri)

Hak akses harus diperiksa pada lapisan aplikasi, bukan hanya dengan
menyembunyikan tombol pada antarmuka.

### 3.1 Autentikasi

-   Login menggunakan username dan password.
-   Kasir juga memiliki PIN untuk autentikasi atau konfirmasi tindakan
    kasir.
-   Pengguna harus memiliki akun aktif.
-   Sistem menyediakan mekanisme logout.
-   Sistem tidak boleh menyimpan password atau PIN dalam bentuk
    plaintext.
-   Password harus disimpan menggunakan algoritma hashing password yang
    sesuai, seperti Argon2id atau bcrypt.
-   PIN harus disimpan secara aman menggunakan mekanisme hashing dan
    perlindungan percobaan berulang.
-   Pesan kesalahan login tidak boleh membocorkan apakah username atau
    password yang salah.

------------------------------------------------------------------------

## 4. Desain Antarmuka

### 4.1 Arah Desain

-   Gaya: Enterprise Dashboard.
-   Tema: Light Mode saja.
-   Bahasa: Bahasa Indonesia.
-   Resolusi minimum: 1366 × 768 piksel.
-   Framework UI: PySide6.
-   Navigasi utama menggunakan sidebar.
-   Tampilan konsisten untuk tabel, formulir, dialog, tombol, dan
    notifikasi.
-   Prioritaskan keterbacaan dan efisiensi penggunaan dengan mouse serta
    keyboard.

### 4.2 Halaman Utama

1.  Login.
2.  Dashboard.
3.  Kasir / Penjualan.
4.  Riwayat transaksi.
5.  Produk.
6.  Kategori produk.
7.  Persediaan.
8.  Pemasok.
9.  Pembelian.
10. Pengeluaran.
11. Shift kasir.
12. Laporan.
13. Pengguna.
14. Pengaturan toko.
15. Audit log.
16. Backup dan restore.

### 4.3 Dashboard

Dashboard menampilkan ringkasan operasional, antara lain:

-   Total penjualan hari ini.
-   Jumlah transaksi hari ini.
-   Ringkasan laba sesuai data yang tersedia.
-   Produk dengan penjualan tertinggi.
-   Produk dengan stok rendah.
-   Ringkasan transaksi terbaru.

Dashboard hanya dapat diakses Owner dan Admin. Nilai yang ditampilkan
harus berasal dari database dan mengikuti rentang tanggal yang jelas.

------------------------------------------------------------------------

## 5. Modul Produk dan Kategori

### 5.1 Data Produk

Setiap produk memiliki data berikut:

  Field               Keterangan
  ------------------- ----------------------------------------------------------
  ID                  Identitas internal unik
  Nama produk         Wajib
  SKU / kode produk   Kode unik produk
  Harga jual          Wajib, rupiah
  Harga modal         Biaya perolehan untuk perhitungan HPP
  Kategori            Relasi ke kategori
  Stok                Jumlah persediaan
  Satuan              Contoh: pcs, kg, gram, liter, meter, atau satuan kustom
  Barcode             Opsional, disimpan sebagai data dan dapat diketik manual
  Foto produk         Opsional
  Status aktif        Menentukan apakah produk dapat dijual

### 5.2 Kebutuhan Fungsional

-   Menambah, melihat, mengubah, dan menonaktifkan produk.
-   Mencari produk berdasarkan nama, SKU, atau barcode yang tersimpan.
-   Memfilter produk berdasarkan kategori dan status.
-   Mengunggah atau memilih foto produk.
-   Mengatur satuan produk.
-   Mencegah SKU duplikat.
-   Produk yang sudah memiliki riwayat transaksi tidak boleh dihapus
    permanen.
-   Produk yang tidak lagi digunakan dapat dinonaktifkan.

### 5.3 Kategori Produk

-   Menambah, mengubah, dan menonaktifkan kategori.
-   Satu produk memiliki satu kategori utama.
-   Kategori yang masih digunakan produk tidak boleh dihapus permanen.
-   Kategori dapat digunakan untuk filter dan laporan.

------------------------------------------------------------------------

## 6. Modul Penjualan / POS

### 6.1 Antarmuka Kasir

Gunakan tampilan POS modern dengan area pencarian produk dan keranjang
belanja.

Komponen utama:

-   Pencarian produk.
-   Daftar produk.
-   Informasi harga dan stok.
-   Keranjang transaksi.
-   Pengaturan kuantitas.
-   Diskon produk.
-   Diskon transaksi.
-   Ringkasan subtotal, pajak, dan total.
-   Input uang diterima.
-   Perhitungan uang kembalian.
-   Tombol proses pembayaran.

### 6.2 Alur Transaksi

1.  Kasir membuka halaman POS.
2.  Kasir mencari dan memilih produk.
3.  Produk masuk ke keranjang.
4.  Kasir mengubah kuantitas jika diperlukan.
5.  Sistem memvalidasi ketersediaan stok.
6.  Kasir dapat menerapkan diskon pada produk atau transaksi.
7.  Sistem menghitung subtotal, pajak, dan total akhir.
8.  Kasir memasukkan nominal uang yang diterima.
9.  Sistem menghitung uang kembalian.
10. Kasir mengonfirmasi pembayaran.
11. Sistem menyimpan transaksi dan detailnya.
12. Sistem mengurangi stok secara otomatis.
13. Sistem menampilkan struk yang dapat disimpan sebagai PDF atau
    dicetak.

### 6.3 Ketentuan Transaksi

-   Metode pembayaran hanya tunai.
-   Nominal pembayaran harus sama dengan atau lebih besar dari total
    transaksi.
-   Sistem menghitung uang kembalian secara otomatis.
-   Transaksi harus memiliki nomor unik.
-   Transaksi menyimpan waktu, pengguna, item, kuantitas, harga, diskon,
    pajak, total, uang diterima, dan kembalian.
-   Harga dan nama produk pada detail transaksi harus menjadi snapshot
    saat transaksi terjadi. Perubahan data produk di kemudian hari tidak
    boleh mengubah riwayat transaksi.
-   Transaksi yang berhasil tidak boleh dihapus permanen.
-   Stok tidak boleh menjadi negatif.
-   Sistem harus mencegah transaksi ganda akibat klik berulang atau
    gangguan antarmuka.

### 6.4 Diskon

Sistem mendukung:

-   Diskon persentase.
-   Diskon nominal rupiah.
-   Diskon per produk.
-   Diskon seluruh transaksi.

Validasi diskon:

-   Diskon tidak boleh menghasilkan nilai negatif.
-   Diskon tidak boleh melebihi nilai yang menjadi dasar perhitungannya.
-   Nilai diskon dan pengguna yang menerapkannya harus tersimpan.
-   Perhitungan harus menggunakan aturan pembulatan yang konsisten.

### 6.5 Urutan Perhitungan

Urutan perhitungan transaksi:

1.  Hitung harga setiap item berdasarkan kuantitas.
2.  Terapkan diskon per item.
3.  Jumlahkan nilai item setelah diskon.
4.  Terapkan diskon transaksi.
5.  Hitung pajak atas nilai setelah seluruh diskon.
6.  Hitung total akhir.
7.  Hitung kembalian dari uang yang diterima.

Rumus konseptual:

``` text
Subtotal = jumlah nilai item sebelum diskon
Nilai setelah diskon item = subtotal - total diskon item
Dasar transaksi = nilai setelah diskon item - diskon transaksi
Pajak = dasar transaksi × tarif pajak
Total = dasar transaksi + pajak
Kembalian = uang diterima - total
```

Sistem harus mencegah dasar transaksi menjadi negatif.

------------------------------------------------------------------------

## 7. Modul Pajak dan Pengaturan Toko

### 7.1 Pengaturan Pajak

-   Pajak dapat diaktifkan atau dinonaktifkan oleh Owner.
-   Tarif pajak dapat diatur oleh Owner.
-   Tarif tidak boleh di-hardcode sebagai angka tetap.
-   Pajak dihitung setelah diskon.
-   Perubahan tarif hanya berlaku untuk transaksi berikutnya.
-   Transaksi lama mempertahankan tarif dan nilai pajak saat transaksi
    dilakukan.

### 7.2 Identitas Toko

Owner dapat mengatur:

-   Nama toko.
-   Logo toko.
-   Alamat.
-   Nomor telepon.
-   Mata uang: Rupiah (IDR).
-   Pengaturan pajak.
-   Format struk.
-   Format penomoran transaksi.

### 7.3 Nomor Transaksi

-   Nomor transaksi harus unik.
-   Format nomor dapat dibuat berdasarkan tanggal dan nomor urut.
-   Nomor transaksi yang telah digunakan tidak boleh digunakan kembali.
-   Nomor transaksi harus tetap unik meskipun aplikasi ditutup dan
    dibuka kembali.

------------------------------------------------------------------------

## 8. Struk Penjualan

Sistem menyediakan struk digital dan cetak.

### 8.1 Struk Digital

-   Menampilkan preview struk.
-   Dapat disimpan sebagai PDF.
-   Memuat identitas toko.
-   Memuat nomor dan waktu transaksi.
-   Memuat daftar produk, kuantitas, harga, dan diskon.
-   Memuat subtotal, pajak, total, uang diterima, dan kembalian.
-   Memuat nama kasir.

### 8.2 Struk Cetak

-   Mendukung pencetakan melalui printer A4 yang tersedia di Windows.
-   Menggunakan mekanisme pencetakan sistem operasi.
-   Tidak mensyaratkan printer thermal.
-   Menyediakan preview sebelum dicetak.
-   Kegagalan printer tidak boleh menghapus atau membatalkan transaksi
    yang sudah tersimpan.

------------------------------------------------------------------------

## 9. Modul Persediaan

### 9.1 Fitur Persediaan

-   Stok awal.
-   Stok masuk.
-   Stok keluar.
-   Penyesuaian stok.
-   Pengurangan otomatis setelah penjualan berhasil.
-   Pengembalian stok setelah refund disetujui dan barang dinyatakan
    layak dijual.
-   Riwayat pergerakan stok.

### 9.2 Aturan Stok

-   Stok tidak boleh negatif.
-   Penjualan ditolak jika stok tidak mencukupi.
-   Setiap perubahan stok harus memiliki catatan pergerakan.
-   Catatan pergerakan menyimpan jenis aktivitas, kuantitas, waktu,
    pengguna, dan alasan jika relevan.
-   Penyesuaian stok harus memerlukan alasan.
-   Perubahan stok tidak boleh dilakukan dengan mengubah angka stok
    secara diam-diam tanpa riwayat.

### 9.3 Pengembalian Barang

-   Barang hasil refund dapat dikembalikan ke stok jika layak dijual.
-   Barang rusak atau tidak layak jual tidak menambah stok tersedia.
-   Barang tidak layak jual dicatat sebagai stok keluar atau penyesuaian
    dengan alasan yang sesuai.
-   Status kelayakan barang harus dicatat pada proses refund.

### 9.4 Satuan Produk

Sistem mendukung satuan umum seperti:

-   pcs
-   kg
-   gram
-   liter
-   meter
-   Satuan kustom yang dapat dikelola Owner atau Admin

Sistem harus menyimpan kuantitas dengan presisi yang sesuai untuk satuan
pecahan. Jangan menggunakan tipe integer untuk semua kuantitas.

------------------------------------------------------------------------

## 10. Modul Pemasok dan Pembelian

### 10.1 Data Pemasok

Data pemasok minimal:

-   Nama pemasok.
-   Nomor telepon.
-   Alamat.
-   Catatan.
-   Status aktif.

### 10.2 Pencatatan Pembelian

-   Membuat transaksi pembelian dari pemasok.
-   Memilih pemasok.
-   Menambahkan produk dan kuantitas.
-   Mencatat harga beli per item.
-   Menghitung total pembelian.
-   Menyimpan tanggal pembelian.
-   Menyimpan pengguna yang mencatat pembelian.
-   Memperbarui stok setelah pembelian diterima dan dikonfirmasi.
-   Menyimpan riwayat pembelian.

### 10.3 Pembayaran Pembelian

-   Pembayaran pemasok hanya tunai.
-   Pembelian dicatat sebagai sudah dibayar.
-   Tidak ada fitur utang pemasok atau pembayaran cicilan pada versi
    awal.
-   Pembelian yang sudah dikonfirmasi tidak boleh dihapus permanen.
-   Koreksi pembelian harus memiliki jejak perubahan atau pembatalan
    yang tercatat.

------------------------------------------------------------------------

## 11. Metode HPP: Moving Average

Sistem menggunakan metode biaya rata-rata tertimbang bergerak (Moving
Average) untuk menghitung Harga Pokok Penjualan (HPP).

Setiap penerimaan stok dengan biaya baru memperbarui rata-rata biaya
produk.

Contoh konseptual:

-   Stok tersedia: 10 unit dengan biaya Rp10.000 per unit.
-   Pembelian baru: 10 unit dengan biaya Rp12.000 per unit.
-   Rata-rata biaya baru: Rp11.000 per unit.

Rumus:

``` text
Rata-rata biaya baru =
((stok lama × biaya rata-rata lama) + (stok masuk × biaya masuk))
/ (stok lama + stok masuk)
```

Ketentuan:

-   HPP transaksi penjualan menggunakan biaya rata-rata yang berlaku
    saat penjualan.
-   HPP pada detail transaksi disimpan sebagai snapshot.
-   Perubahan biaya pembelian di kemudian hari tidak boleh mengubah HPP
    transaksi lama.
-   Penyesuaian stok harus memiliki aturan biaya yang konsisten dan
    tercatat.
-   Jika stok menjadi nol, sistem harus menangani saldo biaya rata-rata
    secara konsisten.
-   Perhitungan uang menggunakan tipe data yang aman untuk nilai
    moneter, seperti integer rupiah atau Decimal, bukan floating-point
    biasa.

------------------------------------------------------------------------

## 12. Modul Refund dan Pembatalan

Transaksi yang sudah dibayar tidak boleh dihapus begitu saja. Sistem
membedakan pembatalan (void) dan pengembalian dana (refund).

### 12.1 Refund

-   Refund harus merujuk ke transaksi penjualan asli.
-   Mendukung refund sebagian dan refund penuh.
-   Kuantitas yang direfund tidak boleh melebihi kuantitas yang belum
    pernah direfund.
-   Total refund tidak boleh melebihi nilai yang masih dapat
    dikembalikan.
-   Refund memerlukan alasan.
-   Refund memerlukan persetujuan Owner atau Admin.
-   Refund tunai dicatat sebagai arus kas keluar.
-   Sistem menyimpan pengguna yang mengajukan dan menyetujui refund.
-   Sistem menyimpan tanggal, item, kuantitas, nilai, dan alasan refund.

### 12.2 Dampak Refund

-   Nilai penjualan bersih dikurangi sesuai nilai refund.
-   Nilai kas berkurang sesuai uang yang dikembalikan.
-   Stok bertambah hanya jika barang dinyatakan layak dijual.
-   HPP dan laba harus disesuaikan secara konsisten dengan item yang
    direfund.
-   Riwayat transaksi asli tetap tersedia.
-   Refund harus memiliki nomor atau identitas unik.

### 12.3 Void

-   Void digunakan untuk membatalkan transaksi berdasarkan kebijakan
    akses.
-   Void memerlukan alasan dan persetujuan Owner atau Admin.
-   Transaksi yang di-void tetap tersimpan dalam riwayat.
-   Dampak void terhadap stok dan laporan harus dicatat sebagai
    pembalikan transaksi, bukan penghapusan data.
-   Sistem harus mencegah transaksi yang sama di-void lebih dari sekali.
-   Implementasi harus membedakan transaksi yang dibatalkan sebelum
    penyelesaian pembayaran dengan refund atas transaksi yang sudah
    selesai.

------------------------------------------------------------------------

## 13. Modul Shift Kasir

Sistem mendukung pencatatan shift kasir.

### 13.1 Buka Shift

-   Kasir membuka shift sebelum melakukan transaksi.
-   Kasir memasukkan modal awal kas.
-   Sistem mencatat pengguna, waktu buka, dan nominal kas awal.
-   Kasir tidak boleh memiliki dua shift aktif secara bersamaan.

### 13.2 Selama Shift

Sistem menghubungkan transaksi dan aktivitas kas dengan shift yang
aktif.

Aktivitas yang memengaruhi kas antara lain:

-   Modal awal.
-   Penjualan tunai.
-   Refund tunai.
-   Pengeluaran kas yang dicatat pada shift, jika diizinkan.
-   Penyesuaian kas yang memiliki alasan dan otorisasi.

### 13.3 Tutup Shift

-   Kasir memasukkan jumlah uang tunai aktual.
-   Sistem menghitung kas yang seharusnya tersedia.
-   Sistem menghitung selisih kas.
-   Sistem menyimpan waktu tutup dan pengguna.
-   Shift yang sudah ditutup tidak dapat dibuka kembali tanpa tindakan
    berotorisasi dan audit log.

Rumus dasar:

``` text
Kas yang diharapkan =
Modal awal
+ penerimaan penjualan tunai
- refund tunai
- pengeluaran kas yang tercatat

Selisih kas = kas aktual - kas yang diharapkan
```

Laporan shift harus menampilkan rincian perhitungan, bukan hanya angka
selisih.

------------------------------------------------------------------------

## 14. Modul Pengeluaran Operasional

Sistem menyediakan pencatatan pengeluaran operasional, misalnya listrik,
transportasi, dan kebutuhan toko.

Data pengeluaran minimal:

-   Nomor pengeluaran.
-   Tanggal.
-   Kategori pengeluaran.
-   Deskripsi.
-   Nominal.
-   Metode pembayaran (tunai).
-   Pengguna pencatat.
-   Catatan tambahan.

Ketentuan:

-   Pengeluaran memengaruhi perhitungan laba bersih.
-   Pengeluaran harus tercatat dan tidak boleh dihapus permanen setelah
    dikonfirmasi.
-   Koreksi harus meninggalkan jejak.
-   Sistem harus membedakan pengeluaran operasional dari pembelian
    persediaan agar HPP tidak tercampur dengan biaya operasional.
-   Perlakuan pengeluaran terhadap kas shift harus konsisten dan
    tercatat.

------------------------------------------------------------------------

## 15. Modul Laporan

Laporan dapat difilter berdasarkan rentang tanggal yang relevan.

### 15.1 Jenis Laporan

1.  Laporan penjualan harian.
2.  Laporan penjualan bulanan.
3.  Riwayat transaksi.
4.  Laporan laba.
5.  Produk terlaris.
6.  Laporan stok.
7.  Riwayat pergerakan stok.
8.  Riwayat pembelian.
9.  Laporan pengeluaran.
10. Laporan shift kasir dan selisih kas.
11. Laporan refund dan void.

### 15.2 Laba Kotor dan Laba Bersih

Sistem menampilkan dua metrik yang berbeda.

``` text
Penjualan bersih = penjualan selesai - refund
Laba kotor = penjualan bersih - HPP bersih
Laba bersih = laba kotor - pengeluaran operasional
```

Perhitungan harus memperhitungkan diskon, pajak, refund, dan void secara
konsisten. Pajak yang dipungut untuk disetorkan tidak boleh otomatis
dianggap sebagai pendapatan usaha. Definisi laporan harus dijelaskan di
antarmuka atau dokumentasi.

### 15.3 Ekspor

-   Ekspor PDF.
-   Ekspor Excel (`.xlsx`).
-   File ekspor harus memuat judul laporan, periode, waktu pembuatan,
    dan ringkasan yang relevan.
-   Data ekspor harus sesuai dengan filter yang sedang dipilih.

------------------------------------------------------------------------

## 16. Backup, Restore, dan Audit Log

### 16.1 Backup

-   Backup database dilakukan secara manual oleh Owner.
-   Owner dapat memilih lokasi penyimpanan backup.
-   Nama file backup menyertakan tanggal dan waktu.
-   Sistem memberikan konfirmasi ketika backup berhasil atau gagal.
-   Backup harus dibuat dengan cara yang menjaga konsistensi database.

### 16.2 Restore

-   Hanya Owner yang dapat melakukan restore.
-   Sistem meminta konfirmasi sebelum mengganti database aktif.
-   Sistem harus memvalidasi file backup sebelum digunakan.
-   Sistem sebaiknya membuat backup database aktif sebelum proses
    restore.
-   Jika restore gagal, database aktif tidak boleh ditinggalkan dalam
    kondisi rusak atau setengah terganti.

### 16.3 Audit Log

Audit log mencatat aktivitas penting, termasuk:

-   Login dan logout.
-   Pembuatan atau perubahan produk.
-   Perubahan harga dan biaya.
-   Penyesuaian stok.
-   Pembelian.
-   Penjualan.
-   Void dan refund.
-   Perubahan pengaturan pajak.
-   Perubahan pengguna dan hak akses.
-   Backup dan restore.
-   Pembukaan dan penutupan shift.

Audit log hanya dapat dilihat Owner dan Admin. Catatan audit tidak boleh
dapat diubah atau dihapus melalui fitur operasional biasa.

------------------------------------------------------------------------

## 17. Kebutuhan Nonfungsional

### 17.1 Offline dan Keandalan

-   Fitur inti harus berjalan tanpa internet.
-   Database lokal menjadi sumber data utama.
-   Transaksi penjualan dan perubahan stok harus dilakukan secara atomik
    menggunakan transaksi database.
-   Jika satu langkah penyimpanan gagal, seluruh perubahan terkait harus
    dibatalkan.
-   Aplikasi harus menangani penutupan tidak normal dengan aman sejauh
    kemampuan SQLite.
-   Gunakan foreign key dan constraint database yang sesuai.

### 17.2 Kinerja

Target awal:

-   Membuka halaman utama tanpa jeda yang mengganggu pada komputer
    Windows yang memenuhi spesifikasi wajar.
-   Pencarian produk tetap responsif untuk skala satu toko.
-   Penyimpanan transaksi harus selesai dalam waktu singkat pada
    penggunaan normal.
-   Operasi laporan harus tetap dapat digunakan tanpa membuat antarmuka
    tidak responsif.

Target numerik kinerja dapat ditetapkan setelah pengujian pada perangkat
target.

### 17.3 Keamanan

-   Password dan PIN tidak disimpan dalam bentuk plaintext.
-   Terapkan pembatasan percobaan PIN/login.
-   Terapkan otorisasi untuk setiap operasi sensitif.
-   Validasi input di sisi aplikasi dan database.
-   Gunakan parameterized query atau ORM untuk mencegah SQL injection.
-   Jangan menyimpan kredensial atau rahasia di source code.
-   Audit aktivitas penting.
-   Batasi akses file database dan backup sesuai kemampuan sistem
    operasi.
-   Jangan mengandalkan tampilan UI sebagai satu-satunya mekanisme
    keamanan.

### 17.4 Integritas Data

-   Gunakan ID unik untuk setiap entitas penting.
-   Gunakan constraint untuk data wajib dan relasi.
-   Gunakan snapshot harga, nama produk, diskon, pajak, dan HPP pada
    transaksi.
-   Hindari penghapusan permanen terhadap data finansial yang telah
    dikonfirmasi.
-   Gunakan mekanisme rollback untuk operasi multi-tabel.
-   Pastikan backup dan restore dapat diuji.

### 17.5 Usability dan Aksesibilitas

-   Bahasa antarmuka konsisten dalam Bahasa Indonesia.
-   Format mata uang menggunakan Rupiah.
-   Pesan kesalahan harus menjelaskan masalah dan tindakan yang dapat
    dilakukan.
-   Formulir memiliki validasi yang jelas.
-   Konfirmasi diperlukan untuk tindakan penting.
-   Tabel mendukung pencarian dan penyaringan bila relevan.

------------------------------------------------------------------------

## 18. Kebutuhan Data Utama

Entitas database yang disarankan:

  Entitas               Fungsi
  --------------------- ---------------------------------
  users                 Akun pengguna, role, dan status
  store_settings        Identitas dan konfigurasi toko
  categories            Kategori produk
  units                 Satuan produk
  products              Data produk dan stok ringkas
  inventory_movements   Riwayat pergerakan stok
  suppliers             Data pemasok
  purchases             Header pembelian
  purchase_items        Detail item pembelian
  sales                 Header transaksi penjualan
  sale_items            Detail item penjualan
  refunds               Header refund
  refund_items          Detail refund
  voids                 Catatan pembatalan
  shifts                Data shift kasir
  cash_movements        Pergerakan kas
  expenses              Pengeluaran operasional
  audit_logs            Riwayat aktivitas penting

Nama tabel dan pemisahan entitas dapat disesuaikan saat desain database.
Namun, relasi dan kebutuhan audit harus tetap dipertahankan.

------------------------------------------------------------------------

## 19. Aturan Bisnis Penting

1.  Semua nominal uang disimpan dan dihitung dengan representasi
    presisi, bukan float biasa.
2.  Semua transaksi penjualan memiliki nomor unik.
3.  Penjualan hanya dapat dilakukan jika stok mencukupi.
4.  Stok berkurang hanya setelah transaksi berhasil disimpan.
5.  Perubahan stok selalu menghasilkan inventory movement.
6.  Pembelian menambah stok setelah barang diterima dan pembelian
    dikonfirmasi.
7.  HPP menggunakan Moving Average.
8.  Harga, diskon, pajak, dan HPP transaksi disimpan sebagai snapshot.
9.  Pajak dihitung setelah diskon dan tarifnya dapat dikonfigurasi
    Owner.
10. Pembayaran penjualan dan pembelian hanya tunai.
11. Refund wajib merujuk transaksi asli dan tidak boleh melebihi sisa
    kuantitas atau nilai yang dapat direfund.
12. Refund tunai dicatat sebagai arus kas keluar.
13. Barang refund hanya kembali ke stok tersedia jika layak dijual.
14. Void dan refund tidak menghapus transaksi asli.
15. Kasir harus memiliki shift aktif untuk melakukan penjualan.
16. Selisih kas dihitung ketika shift ditutup.
17. Pengeluaran operasional memengaruhi laba bersih, bukan HPP
    persediaan.
18. Backup dan restore hanya dapat dilakukan Owner.
19. Audit log hanya dapat dilihat Owner dan Admin.
20. Aplikasi harus tetap dapat menjalankan fitur inti tanpa internet.

------------------------------------------------------------------------

## 20. Acceptance Criteria

Produk dianggap memenuhi kebutuhan awal jika skenario berikut berhasil
diuji:

### Autentikasi dan Hak Akses

-   Pengguna dapat login sesuai kredensial.
-   Pengguna tidak dapat membuka fitur di luar hak aksesnya.
-   Password dan PIN tidak tersimpan sebagai plaintext.
-   Kasir tidak dapat membuka menu pengaturan pengguna.

### Produk dan Persediaan

-   Admin dapat menambah dan mengubah produk.
-   Sistem menolak SKU duplikat.
-   Sistem mencatat stok awal dan perubahan stok.
-   Sistem menolak transaksi yang melebihi stok tersedia.
-   Pembelian yang diterima menambah stok.
-   Pergerakan stok dapat ditelusuri.

### Penjualan

-   Kasir dapat menambahkan produk ke keranjang.
-   Sistem menghitung kuantitas, diskon, pajak, total, dan kembalian
    dengan benar.
-   Sistem menolak pembayaran yang kurang.
-   Transaksi tersimpan dan stok berkurang satu kali.
-   Transaksi tetap tersedia setelah aplikasi ditutup dan dibuka
    kembali.
-   Struk dapat dipreview, disimpan PDF, dan dicetak melalui printer A4.

### Refund dan Void

-   Refund sebagian dan penuh dapat dilakukan dengan otorisasi.
-   Sistem menolak refund melebihi sisa kuantitas atau nilai.
-   Refund tunai mengurangi kas dan memengaruhi laporan.
-   Barang layak jual kembali ke stok; barang tidak layak jual tidak
    menambah stok tersedia.
-   Void dan refund meninggalkan catatan yang dapat ditelusuri.

### Shift dan Kas

-   Kasir dapat membuka shift dengan modal awal.
-   Penjualan dan refund tercatat pada shift.
-   Sistem menghitung kas yang diharapkan.
-   Sistem menghitung selisih kas ketika shift ditutup.

### Laporan

-   Laporan harian dan bulanan sesuai transaksi tersimpan.
-   Laporan laba menampilkan laba kotor dan laba bersih.
-   Laporan memperhitungkan diskon, refund, HPP, dan pengeluaran.
-   Ekspor PDF dan Excel menghasilkan data yang sesuai filter.

### Backup dan Restore

-   Owner dapat membuat backup.
-   Owner dapat melakukan restore dari backup valid.
-   Sistem menolak file backup yang tidak valid.
-   Proses restore tidak meninggalkan database dalam kondisi parsial.

------------------------------------------------------------------------

## 21. Rencana Implementasi Bertahap

Untuk menjaga pengembangan tetap terarah, implementasi disarankan dalam
fase berikut.

### Fase 1 --- Fondasi Aplikasi

-   Inisialisasi proyek Python dan PySide6.
-   Struktur modul.
-   Koneksi SQLite dan SQLAlchemy.
-   Migrasi atau inisialisasi skema database.
-   Login, role, dan otorisasi.
-   Kerangka dashboard dan navigasi.

### Fase 2 --- Master Data

-   Kategori.
-   Satuan.
-   Produk.
-   Pemasok.
-   Pengaturan toko.

### Fase 3 --- Persediaan dan Pembelian

-   Stok awal.
-   Pergerakan stok.
-   Pembelian.
-   Moving Average.
-   Validasi stok.

### Fase 4 --- POS dan Shift

-   Antarmuka keranjang.
-   Diskon.
-   Pajak.
-   Pembayaran tunai.
-   Struk PDF dan cetak A4.
-   Shift kasir dan rekonsiliasi kas.

### Fase 5 --- Refund, Void, dan Pengeluaran

-   Refund sebagian/penuh.
-   Void.
-   Pengembalian stok berdasarkan kondisi barang.
-   Pengeluaran operasional.
-   Audit log.

### Fase 6 --- Laporan dan Pemulihan Data

-   Laporan penjualan.
-   Laporan laba.
-   Laporan stok.
-   Ekspor PDF dan Excel.
-   Backup dan restore.

### Fase 7 --- Pengujian dan Dokumentasi

-   Unit test aturan bisnis.
-   Integration test transaksi dan stok.
-   Pengujian hak akses.
-   Pengujian backup dan restore.
-   Pengujian skenario kegagalan.
-   Dokumentasi instalasi dependency dan penggunaan aplikasi.

------------------------------------------------------------------------

## 22. Di Luar Cakupan (Out of Scope)

Fitur berikut tidak termasuk versi awal:

-   Aplikasi Android atau iOS.
-   Aplikasi web atau dashboard cloud.
-   Sinkronisasi beberapa komputer atau cabang.
-   Pembayaran QRIS, transfer bank, kartu, atau e-wallet.
-   Integrasi marketplace.
-   Integrasi akuntansi eksternal.
-   Manajemen pelanggan dan program loyalitas.
-   Manajemen karyawan dan penggajian.
-   Integrasi barcode scanner.
-   Integrasi cash drawer.
-   Printer thermal khusus.
-   Variasi produk.
-   Pembelian kredit atau utang pemasok.
-   Pembaruan otomatis aplikasi.

------------------------------------------------------------------------

## 23. Asumsi dan Hal yang Perlu Divalidasi

PRD ini menggunakan keputusan dan rekomendasi berikut sebagai baseline
implementasi:

-   Satuan produk mendukung pcs, kg, gram, liter, meter, dan satuan
    kustom.
-   Tarif pajak dapat diatur Owner dan secara default dapat
    dinonaktifkan sampai toko mengaturnya.
-   Struk dapat dipreview, disimpan sebagai PDF, dan dicetak pada kertas
    A4.
-   Refund tunai dicatat sebagai arus kas keluar.
-   Moving Average digunakan untuk HPP.
-   Laporan menampilkan laba kotor dan laba bersih.
-   Refund yang barangnya tidak layak jual tidak menambah stok tersedia.
-   Pembatalan dan refund memerlukan alasan serta otorisasi.

Sebelum penggunaan operasional nyata, aturan pajak, perlakuan akuntansi,
dan kebijakan refund perlu disesuaikan dengan kebutuhan usaha dan
ketentuan yang berlaku. PRD ini adalah spesifikasi produk perangkat
lunak, bukan nasihat akuntansi atau perpajakan.

------------------------------------------------------------------------

## 24. Definisi Keberhasilan

Versi awal berhasil apabila pengguna dapat menjalankan alur operasional
toko dari awal hingga akhir pada satu komputer Windows tanpa koneksi
internet:

1.  Login sebagai pengguna yang sesuai.
2.  Mengatur toko dan produk.
3.  Memasukkan stok awal.
4.  Mencatat pembelian dan penerimaan stok.
5.  Membuka shift kasir.
6.  Melakukan penjualan tunai.
7.  Mencetak atau menyimpan struk.
8.  Menangani refund atau void dengan kontrol akses.
9.  Mencatat pengeluaran.
10. Menutup shift dan memeriksa selisih kas.
11. Melihat laporan penjualan, stok, dan keuntungan.
12. Membuat serta memulihkan backup database.

**Akhir dokumen.**
