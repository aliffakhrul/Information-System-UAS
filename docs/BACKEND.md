# Backend tahap 2

Izin kode telah dikonfirmasi pengguna. Implementasi dibantu AI; tidak membuat atribusi kontribusi atau jurnal anggota. Branch feature/backend, tidak commit/push otomatis.

## Development lokal
.env dibuat lokal dengan SECRET_KEY acak tanpa dicetak. Root MariaDB tanpa password digunakan HANYA atas permintaan pengguna untuk XAMPP lokal, bukan production. Jangan expose server/DB ke jaringan. Production memerlukan akun terbatas, password, HTTPS, secret persisten, serta throttling terpusat. Throttle login saat ini process-local, maksimal 5 percobaan per IP selama 5 menit.

Database utama beaselect_db; pengujian beaselect_test_db. Migration f7c879e436c5 menciptakan 16 entitas dan 21 FK RESTRICT; alembic_version adalah tabel metadata tambahan, bukan entitas penelitian. Migration diuji pada database terpisah sebelum upgrade utama. Tidak ada downgrade/drop dijalankan. Jangan downgrade utama tanpa persetujuan dan backup.

## Menjalankan
.venv\Scripts\python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5000
.venv\Scripts\python.exe -m flask --app wsgi create-admin

CLI create-admin meminta email, nama, password dengan input tersembunyi dan konfirmasi. Tidak ada akun/password bawaan. Registrasi publik selalu mahasiswa; role injection ditolak. Admin mengelola role/status melalui /admin/users/<id>/edit. Admin tidak dapat menonaktifkan/menurunkan role dirinya sendiri. Logout POST dengan CSRF; user nonaktif tidak dapat memulihkan session.

Periode melalui /admin/periode, edit /admin/periode/<id>/edit. Tidak ada penghapusan periode. Status ditutup tidak dibuka kembali. Riwayat berarti baris periode lama dipertahankan, BUKAN audit setiap perubahan field (butuh desain audit tambahan).

Konfigurasi awal melalui halaman /admin/periode/<id>/konfigurasi atau CLI:
.venv\Scripts\python.exe -m flask --app wsgi seed-config --periode-id ID

Seed idempotent untuk draft awal: C1–C5, 20/30/20/15/15, 25 skala, 40%, kuota NULL sampai kohort sah dibekukan, IPK poster Saintek2.75/Soshum3.00. Tidak otomatis dijalankan pada DB utama. Tidak membuat responden. Pengesahan tetap belum dilakukan. Form draft mengubah persen kuota/batas IPK; CRUD bobot/skala dan clone versi lanjutan belum tersedia. Guards melindungi konfigurasi disahkan/dipakai dan penilaian terpakai pada ORM; bukan perlindungan terhadap raw SQL/root.

## Amendment ERD disetujui
users.is_active; versi_konfigurasi.persentase_kuota dan kebijakan_seri; alternatif.aktif/rumpun nullable untuk unknown; batas_bawah/batas_atas/batas_atas_inklusif skala. kuota nullable saat draft, wajib saat disahkan. Identitas PK/FK BIGINT, SQLite Integer variant hanya untuk pengujian metadata. Beberapa field kategori/source jawaban belum diketahui boleh NULL sesuai kebijakan unknown. Tambahkan ke kamus data akhir.

## Pengujian
.venv\Scripts\python.exe -m scripts.verify_backend
.venv\Scripts\python.exe -m pytest -q

Script memverifikasi target test name sebelum migration. tests/test_mariadb.py memakai transaksi luar dan savepoint sehingga commit aplikasi tidak menyimpan fixture setelah test; tidak menjalankan DROP/TRUNCATE dan tidak memakai database utama. Akun/alternatif test bertanda test.invalid hanya fixture rollback, bukan responden penelitian. Test memerlukan DB test sudah dimigrasi dan kosong dari data pengguna. Jangan jadikan database test tempat data nyata.

## Batas fitur
Tidak ada import dataset, WP, training, hasil palsu. Tabel hasil tersedia kosong untuk integrasi berikutnya. Endpoint mahasiswa memfilter kepemilikan alternatif; akses dokumen pihak lain ditolak, download/upload sendiri belum tersedia. Penilai/pimpinan dashboard memakai status sebenarnya, belum CRUD alternatif/verifikasi dokumen/penilaian. Integritas lintas periode/versi perlu dipastikan service tahap penilaian sebelum jalur penulisan tersebut dibuka. Tidak ada keputusan administratif diisi dari asumsi.
