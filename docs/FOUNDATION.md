# Fondasi BeaSelect

Status: fondasi berjalan; bukan aplikasi seleksi lengkap. Izin bantuan kode dikonfirmasi pengguna pada sesi ini. Tidak ada atribusi pekerjaan anggota atau jurnal yang dibuat otomatis.

## Komponen
- app/__init__.py: factory, extension, error handler, security headers, CLI koneksi baca-saja.
- app/config.py: konfigurasi development/testing dan DSN MySQL tanpa interpolasi password.
- app/extensions.py: SQLAlchemy, Migrate, LoginManager, CSRF terpisah dari aplikasi.
- app/blueprints: registry route dasar dan batas modul role. Route role belum menyediakan bisnis dan membutuhkan login. Autentikasi belum tersedia dan tidak ada bypass/demo account.
- app/services/foundation_service.py: metadata tampilan fondasi, bukan data penelitian.
- app/domain: ruang fungsi murni scoring, preprocessing, WP dan ML tahap berikutnya.
- app/models: belum ada tabel; 16 entitas tetap mengikuti dokumen penelitian sebelum implementasi backend.
- migrations: scaffold Alembic; tidak ada revision, upgrade, database, seed atau tabel yang dibuat.
- templates/static: desain emerald/slate lokal, tanpa CDN dan data responden.
- tests: factory, HTTP, extension/CSRF, konfigurasi dan batas akses anonim. Bukan pengujian role/ownership backend lengkap.

## Menjalankan (PowerShell atau cmd, dari root proyek)
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5000
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m flask --app wsgi routes
.venv\Scripts\python.exe -m flask --app wsgi check-db

Untuk Git Bash gunakan .venv/Scripts/python.exe.

Salin .env.example menjadi .env secara lokal, generate SECRET_KEY, dan isi akun database yang memang telah disediakan. DB_NAME default beaselect_db. Tanpa SECRET_KEY, development memakai secret acak per instance sehingga sesi tidak stabil setelah restart; jangan gunakan perilaku ini pada deployment. Database tidak diperlukan untuk halaman fondasi. /health hanya memeriksa aplikasi, bukan kesiapan SQL.

check-db hanya SELECT 1. Tidak mencoba root/password kosong dan tidak membuat database. SQL belum siap sampai akun dan database disediakan secara eksplisit. Testing memakai SQLite memory hanya sebagai konfigurasi extension tanpa tabel; integritas skema MySQL tetap memerlukan pengujian MariaDB terpisah di tahap backend.

## Batas keamanan
Belum ada login, akun, role nyata, upload, import, WP/ML, atau prediksi. Login placeholder merespons 503. Setiap role tertutup bagi pengguna anonim. Belum boleh dipublikasikan sebagai sistem produksi. Logging hanya stderr; jangan memasukkan DSN, password, dokumen atau jawaban responden. Error HTTP memakai pesan umum; debug mati secara default. Cookie Secure memerlukan HTTPS pada konfigurasi deployment selanjutnya.

## Dependency
requirements.txt mengunci dependency langsung fondasi; requirements-dev.txt menambah Pytest. requirements-lock.txt merekam dependency transitif hasil instalasi Python 3.12 Windows. WP/ML belum dipasang untuk menjaga tahap tetap kecil. Versi dipilih konservatif dan berhasil di-resolve/diimpor di lingkungan proyek; ini bukan klaim audit kerentanan lengkap.

## Kepemilikan tahap berikut
- Backend: models, migrations, auth, role/ownership, import dan repository. Satu pemilik migration.
- WP: domain/scoring, domain/wp; input/output snapshot disepakati backend.
- Frontend: templates, static, komponen UI; jangan membuka route role tanpa kontrol backend.
- ML: domain/ml; hanya skor kriteria sebagai fitur; model tidak dibuat sebelum hasil WP tersedia.

Tidak ada commit/push/merge pada tahap ini. Jangan menjalankan db migrate/upgrade sebelum skema 16 entitas dan amendment disahkan. Persyaratan, kuota dan tie-break tetap menunggu pengesahan penelitian.
