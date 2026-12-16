# BeaSelect

BeaSelect adalah aplikasi web akademik untuk mempelajari alur seleksi penerima beasiswa. Aplikasi menggabungkan metode **Weighted Product (WP)** untuk pemeringkatan dan model **Machine Learning** untuk membandingkan hasil klasifikasi. Aplikasi dibuat dengan Flask dan memiliki empat peran pengguna: **Admin**, **Penilai**, **Pimpinan**, dan **User** (mahasiswa).

> Aplikasi ini merupakan demonstrasi akademik. Hasil simulasi atau prediksi bukan keputusan penerimaan beasiswa.

## Fitur

- Beranda publik dan simulasi prediksi berdasarkan lima kriteria.
- Pendaftaran akun User dan autentikasi.
- Pengelolaan akun, periode seleksi, kriteria, bobot, dan skala penilaian oleh Admin.
- Analitik operasional per periode untuk status pendaftaran, dokumen wajib, dan hasil WP, dengan ekspor ringkasan CSV.
- Pengelolaan profil dan pendaftaran kandidat, pengisian kriteria, serta unggah berkas.
- Pemeriksaan administrasi dan pencatatan nilai kandidat.
- Perhitungan Weighted Product, peringkat, dan ekspor hasil.
- Eksperimen model Machine Learning serta tampilan evaluasi.
- Eksperimen individual dengan parameter yang diturunkan dari NIM.

## Teknologi

- Python, Flask, Flask-SQLAlchemy, Flask-Migrate, dan Flask-WTF
- SQLite untuk pengembangan lokal; MySQL/MariaDB juga didukung melalui konfigurasi lingkungan
- scikit-learn, NumPy, dan openpyxl
- HTML, CSS, dan JavaScript

## Menjalankan secara lokal di Windows

Jalankan perintah berikut dari PowerShell pada folder proyek. Contoh ini menggunakan SQLite agar tidak perlu memasang server MySQL.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:BEASELECT_DB = 'sqlite'
.\.venv\Scripts\python.exe -m flask --app wsgi db upgrade
.\.venv\Scripts\python.exe -m flask --app wsgi create-admin
.\.venv\Scripts\python.exe -m flask --app wsgi run
```

Buka <http://127.0.0.1:5000/> di browser. Biarkan PowerShell yang menjalankan server tetap terbuka selama aplikasi digunakan. Untuk berhenti, tekan `Ctrl+C`.

Perintah `create-admin` meminta email, nama, dan kata sandi dua kali. Kata sandi harus **10–128 karakter**, nama **2–120 karakter**, dan email harus berformat valid. Saat mengetik kata sandi, karakter tidak ditampilkan di terminal. Buat akun Admin hanya sekali pada database baru. User dapat mendaftar melalui halaman **Daftar akun**.

Jika perintah dijalankan di PowerShell, gunakan format perintah di atas tanpa menambahkan `\` di ujung baris. Tanda `\` bukan pemisah baris PowerShell.

## Dataset simulasi

Beberapa halaman simulasi dan eksperimen individual memerlukan workbook Excel. Demi menjaga privasi, file dataset tidak disertakan di repository. Letakkan file yang telah mendapat izin untuk digunakan pada lokasi berikut:

```text
data/raw/dataset_beasiswa.xlsx
```

Buat folder `data/raw` jika belum ada. Jalur simulasi membaca sheet `Jawaban Formulir 1`. Pastikan nama sheet dan kolomnya sesuai dengan format dataset aplikasi. Berkas `.xlsx` diabaikan oleh Git, jadi jangan menghapus aturan tersebut atau mengunggah data pribadi ke repository publik.

## Alur penggunaan

### Admin

1. Masuk dengan akun Admin yang dibuat lewat perintah `create-admin`.
2. Buat periode seleksi dari menu periode.
3. Siapkan konfigurasi kriteria, bobot, skala penilaian, dan kuota.
4. Kelola data pendaftaran, persyaratan, pemeriksaan berkas, dan penilaian.
5. Jalankan WP atau eksperimen model dari halaman terkait, lalu tinjau hasilnya.

### Penilai

Admin membuat akun Penilai dari menu Pengguna. Penilai dapat mengelola alternatif, memeriksa berkas, mencatat penilaian, menjalankan WP/ML, serta melihat laporan. Pengelolaan akun, konfigurasi dan penghapusan alternatif tetap khusus Admin.

### Pimpinan

Admin membuat akun Pimpinan dari menu Pengguna. Pimpinan dapat melihat analitik, peringkat, laporan, evaluasi model dan ekspor hasil; tidak dapat mengubah data penilaian, menjalankan WP, melatih/mengaktifkan model, atau mengelola akun.

### User

1. Daftar dan masuk sebagai User.
2. Buka menu pendaftaran untuk melengkapi data dan mengirim berkas sesuai persyaratan periode.
3. Buka **Eksperimen individual** untuk menjalankan eksperimen berdasarkan NIM. Dataset simulasi harus sudah tersedia di lokasi yang dijelaskan di atas.
4. Buka riwayat untuk melihat hasil eksperimen yang tersimpan.

Pengguna juga dapat membuka halaman **Simulasi** publik untuk mencoba formulir prediksi tanpa masuk.

## Konfigurasi database

Pengaturan lokal membaca environment variable. Untuk memakai SQLite pada PowerShell:

```powershell
$env:BEASELECT_DB = 'sqlite'
```

Untuk MySQL/MariaDB, kosongkan `BEASELECT_DB`, salin `.env.example` menjadi `.env`, lalu isi `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, dan `SECRET_KEY`. Jangan commit file `.env`, kata sandi, atau kunci rahasia ke GitHub.

Di PowerShell, salin berkas contoh dengan perintah berikut:

```powershell
Copy-Item .env.example .env
```

Buat nilai `SECRET_KEY` dengan `python -c "import secrets; print(secrets.token_hex(32))"`, lalu tempel hasilnya ke `.env`. Gunakan kunci yang sama setiap kali aplikasi dijalankan agar sesi login tidak berubah setelah aplikasi dimulai ulang. Pastikan database dan akun MySQL/MariaDB sudah dibuat sebelum memeriksa koneksi:

```powershell
.\.venv\Scripts\python.exe -m flask --app wsgi check-db
```

Jika koneksi berhasil, jalankan migrasi database menggunakan perintah `db upgrade` di bagian sebelumnya.

Setelah mengubah skema database, backup database terlebih dahulu dan jalankan migrasi dari folder proyek. Migrasi role menambah pilihan Penilai dan Pimpinan tanpa mengubah akun yang sudah ada:

```powershell
.\.venv\Scripts\python.exe -m flask --app wsgi db upgrade
```

## Struktur proyek

```text
app/             Aplikasi Flask, blueprint, service, model, template, dan aset
data/raw/        Dataset lokal yang tidak dilacak Git
migrations/      Riwayat migrasi skema database
scripts/         Skrip pendukung
tests/           Pengujian otomatis
instance/        Database dan berkas lokal aplikasi, tidak dilacak Git
wsgi.py          Entry point Flask
```

## Lisensi dan penggunaan

Proyek ini dibuat untuk tugas akademik Sistem Informasi, Program Studi Teknik Informatika, UIN Maulana Malik Ibrahim Malang. Cantumkan sumber data dan dokumentasi sesuai ketentuan perkuliahan apabila memakai atau mengembangkan proyek ini.
