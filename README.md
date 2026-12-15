# BeaSelect

Sistem Pendukung Keputusan dan Prediksi Seleksi Penerima Beasiswa Internal Fakultas menggunakan Weighted Product dan Machine Learning.

## Anggota Kelompok

| Nama | NIM | Tanggung Jawab |
|---|---|---|
| Faril Isra Albiansyah | 240605110087 | Project Leader & Weighted Product |
| Muhammad Alif Mujaddid | 240605110082 | Backend & Database |
| Alif Fakhrul Hakim | 240605110086 | Frontend & UI/UX |
| Muhamad Kevin Dwi Arisandi | 240605110252 | Machine Learning |

## Teknologi

- Python dan Flask
- MySQL
- SQLAlchemy
- HTML, CSS, JavaScript
- Bootstrap
- Scikit-learn
- Pandas dan NumPy
- Chart.js

## Fitur Utama

- Manajemen pengguna dan hak akses.
- Manajemen kriteria, bobot, dan skala penilaian.
- Import dan preprocessing dataset.
- Perhitungan Weighted Product.
- Ranking dan pelabelan alternatif.
- Backpropagation dan Decision Tree.
- Evaluasi Machine Learning.
- Prediksi kelayakan beasiswa.
- Ekspor laporan hasil seleksi.

## Jalankan secara lokal di Windows

Gunakan PowerShell dari folder proyek. SQLite menyediakan basis data lokal untuk demo. Dengan konfigurasi bawaan tanpa `BEASELECT_DB=sqlite`, aplikasi menggunakan pengaturan MySQL/MariaDB dari `.env`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:BEASELECT_DB = 'sqlite'
.\.venv\Scripts\python.exe -m flask --app wsgi db upgrade
.\.venv\Scripts\python.exe -m flask --app wsgi create-admin
.\.venv\Scripts\python.exe -m flask --app wsgi run
```

Buka [BeaSelect](http://127.0.0.1:5000/). Perintah `create-admin` meminta nama, email, dan kata sandi. Jalankan sekali untuk menyiapkan akun Admin. Jika sudah punya akun Admin, langsung masuk dengan akun tersebut.

## Peran dan alur

- **Admin** mengelola akun, periode, kriteria, bobot, dan data. Dari dashboard, Admin dapat memverifikasi berkas, memberi penilaian, menjalankan WP, melatih model, serta membuka validasi narasumber dan laporan.
- **User** mendaftar sendiri, mengunggah berkas, melihat status pengajuannya, dan menggunakan prediksi kelayakan. Simulasi publik juga tersedia dari beranda.

Untuk basis data versi lama, hentikan server, cadangkan basis data, lalu jalankan `flask db upgrade` dengan konfigurasi basis data yang biasa dipakai. Akun Mahasiswa menjadi User. Akun Penilai dan Pimpinan menjadi User nonaktif untuk ditinjau Admin. Akun, kepemilikan pengajuan, dan identitas penulis penilaian tetap tersimpan. Akun lama dapat diaktifkan kembali dari menu **Pengguna** setelah ditinjau.

## Simulasi dengan dataset kelompok

- Simpan workbook asli di `data/raw/dataset_beasiswa.xlsx`. Jalur simulasi membaca lembar `Jawaban Formulir 1`. File di folder tersebut diabaikan oleh Git.
- Buka **Simulasi** untuk melihat ringkasan penyaringan, empat skenario evaluasi dan formulir prediksi yang dapat dipakai tanpa akun. Label prediksi memakai MLP 70:30 dengan seed 82. Ambang label uji berasal dari bagian latih.
- Masuk sebagai Admin untuk membuka **Peringkat simulasi** dan mengunduh CSV. Modul membaca sumber dan menghitung ulang ketika isi workbook berubah.
- Peringkat simulasi memakai kuota 40%. Dataset masih memerlukan verifikasi status aktif dan rumpun. Keterangan metode dan hasil dicatat pada `Laporan_BeaSelect_Final.docx`.

## Uji simulasi

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_survey_lab.py -v
```

Suite portal lama mencakup pengujian yang memerlukan MariaDB. Lihat `docs/BACKEND.md` untuk konfigurasinya.

Project UAS Sistem Informasi — Teknik Informatika, UIN Maulana Malik Ibrahim Malang, 2026.
