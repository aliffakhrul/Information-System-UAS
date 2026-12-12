# Backend tahap 2B — status implementasi

Tidak ada perubahan skema: tetap 16 entitas, migration f7c879e436c5. Tidak ada dataset diimpor, WP dihitung, atau ML dilatih. Seluruh fixture teknis berada pada transaksi beaselect_test_db yang di-rollback; file uji menggunakan direktori scratch terpisah.

## Navigasi
- Admin /admin/: pengguna dan periode. /admin/config/: master kriteria, versi, bobot, skala, clone, pengesahan. Dari periode, siapkan konfigurasi C1–C5 dan persyaratan sebelum mengaktifkan pendaftaran.
- Penilai /penilai/: /penilai/alternatif/ untuk CRUD, pencarian, filter dan pagination, detail, administrasi dan revisi penilaian. /pendaftaran/verifikasi untuk dokumen.
- Mahasiswa /mahasiswa/: /pendaftaran/ untuk periode aktif, profil, data kriteria, berkas dan riwayat. Hanya data miliknya.
- Pimpinan /pimpinan/: statistik agregat aktual; tidak ada kontrol konfigurasi/penilaian dan tidak ada akses dokumen privat.

## Akun
Buat admin melalui .venv\Scripts\python.exe -m flask --app wsgi create-admin (password tersembunyi). Akun calon penilai/pimpinan dapat registrasi dahulu sebagai mahasiswa lalu admin mengubah role pada halaman pengguna; tidak ada role staf pada registrasi publik. Jangan menambahkan akun penelitian palsu.

## Konfigurasi dan integrasi
Definisi kriteria yang telah direferensikan tidak diedit/dihapus. Bobot dan skala hanya mutable saat draft dan belum digunakan. Clone menghasilkan baris versi/bobot/skala terpisah; kuota jumlah penerima kembali NULL. Pengesahan membutuhkan skor1–5, bobot positif, batas numeric terurut tanpa overlap, serta kohort berstatus lolos administrasi yang tidak kosong. Kuota=floor(persen*N). Batas angka diskrit dapat mempunyai celah (misal jumlah tanggungan2 dan3); konversi selanjutnya tidak boleh mengisi nilai yang tidak tercakup secara otomatis. Kebijakan seri tersimpan sebagai deskripsi, bukan kode yang dieksekusi. Saat WP diintegrasikan, parser/enum kebijakan yang diizinkan harus ditetapkan, jangan eval teks tersebut.

Konfigurasi C1–C5 tetap default penelitian. Fitur penambahan kriteria bersifat kemampuan aplikasi, bukan pengesahan perubahan metodologi. Jangan menyebut perubahan riset disetujui hanya karena admin dapat menyimpan master baru.

Pengubahan kohort melalui layanan ditolak setelah ada konfigurasi disahkan. Untuk kebutuhan calon baru/periode berikutnya, gunakan periode baru; clone dalam periode sama tidak membuka ulang kohort lama. Penilaian disimpan append-only. Pengajuan data mahasiswa ditandai oleh id_user role mahasiswa, bukan verifikasi penilai: integrasi WP wajib memilih revisi penilai aktif secara eksplisit, bukan asal mengambil Penilaian terbaru dari semua role.

Lolos administrasi tidak diberikan otomatis setelah upload/validasi file. Penilai memilih status eksplisit; lolos menuntut aktif terverifikasi, rumpun diketahui, status beasiswa diketahui dan bukan sedang, semester/IPK sesuai konfigurasi, serta dokumen wajib valid. Kelengkapan berkas memakai versi upload terbaru per persyaratan; file lama tetap privat dan terlacak.

## Dokumen dan keamanan
PDF/JPG/PNG maksimal5MB; ekstensi + magic signature, nama acak tanpa path asli, filesystem privat instance/uploads, download attachment, no-store dan otorisasi mahasiswa pemilik/penilai. Path traversal ditolak. Signature screening bukan antivirus atau verifikasi isi PDF/gambar lengkap; dokumen tetap diperiksa manusia. Tidak boleh deploy publik sebelum malware scanning/content validation, penguatan cookieHTTPS/akunDB dan throttling terpusat. Root tanpa password hanya development lokal. Request non-loopback ditolak di development dan perintah run memakai --host127.0.0.1; jangan pasang reverse proxy/tunnel.

Status dan catatan dokumen tersedia, tetapi skema16 entitas belum menyimpan event setiap perubahan verifikator beserta waktu/aktor. Tidak dibuat klaim audit forensik lengkap. Root/raw SQL dapat melewati guardORM. Jangan melakukan bulk mutation data historis.

## Menjalankan dan memeriksa
.venv\Scripts\python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5000
.venv\Scripts\python.exe -m pytest -q --basetemp=C:/Users/Acer/AppData/Local/hermes/cache/scratch/beaselect-2b-tests
.venv\Scripts\python.exe -m flask --app wsgi db check

Anggota mengerjakan UAT dan jurnal nyata sendiri; bantuan kodeAI tidak diatribusikan sebagai kontribusi manual anggota. Tidak ada commit/push otomatis.
