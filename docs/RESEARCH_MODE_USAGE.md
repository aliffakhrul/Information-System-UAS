# Integrasi penelitian tersimpan

## Alur pengguna
1. Admin: Periode -> buat periode baru mode Penelitian akademik (research). Jangan ubah periode seleksi lama; mode immutable.
2. Buat konfigurasi awal lima kriteria/bobot20/30/20/15/15 dan kuota40%.
3. Detail konfigurasi -> Periksa/sahkan protokol. Isi referensi persetujuan metodologi yang benar, opsi semester/beasiswa sesuai persetujuan, lalu konfirmasi eksplisit. Aplikasi tidak memperoleh persetujuan akademik untuk Anda. Pengesahan protokol berbeda dari pengesahan konfigurasi/kuota final.
4. Penilai: upload survei -> pilih versi periode research -> pemetaan -> preview mode penelitian. Konfirmasi penelitian muncul sesudah protokol disahkan. Opsi simulasi di URL tidak mengubah aturan konfirmasi; aturan tersimpan yang digunakan.
5. Tinjau respons serupa. Timestamp sumber wajib valid/unik, digunakan sebagai kunci respons stabil perperiode. Kesamaan skor/jawaban bukan bukti orang sama. Centang hanya setelah memeriksa sumber dan membuktikan respons berbeda. Konflik timestamp atau perubahan jawaban dengan timestamp sama diblokir, bukan ditimpa.
6. Simpan kandidat: tanpa membuat akun, nilai final atau verifikasi otomatis. Aktif/rumpun unknown tetap kosong, status administratif belum_diverifikasi. Buka alternatif dan penilaian untuk memeriksa jawaban asli serta memilih skala secara eksplisit. Setelah kelima nilai lengkap, klik Verifikasi kandidat penelitian.
7. Admin sahkan konfigurasi setelah keanggotaan/penilaian ditinjau. Kohort dibekukan, kuota floor40% dari anggota sah. WP pilih versi research, simpan hasil. Jumlah <60 tetap diperbolehkan untuk simulasi akademik dengan peringatan, tidak menyatakan target penelitian terpenuhi.
8. ML pilih proses WP research sah -> empat skenario MLP/DecisionTree split70:30/80:20. Model/eksperimen mengikat mode, protokol, konfigurasi dan checksum dataset. Aktivasi terpisah per-mode. Prediksi mahasiswa pendaftaran hanya memakai modelselection, bukan modelresearch.

## Dataset diperbarui
Sebelum kohort dibekukan, upload file aktual baru ke periode/versi yang sama dengan mapping konsisten. Timestamp sama + jawaban sama dilewati; timestamp sama + jawaban berubah konflik, tidak overwrite. Respons baru ditambahkan setelah review. Timestamp bukan identitas manusia; satuorang mengisi dua timestamp masih membutuhkan pemeriksaan manual. Timestamp ambigu/tidak valid tidak diberi identitas asumtif. Setelah freeze buat kohort/periode penelitian baru untuk revisi penelitian; tidak memperbesar riwayat lama diamdiam. Clone konfigurasi tidak membatalkan freeze periode dan tidak menyalin pengesahan protokol.

## Bukti dan keamanan
Migration additive3f6f5770ebcf, tetap16entitas. Kamus amendment:docs/RESEARCH_MODE_SCHEMA.md. Backup privat sebelum migration:instance/backups/before-research-mode-20261213-165345.json (jangan dipublikasikan; berisi data akun/config).
Data lama sebelum/sesudah migration tidak berubah, periode lama mode selection, approval penelitian utama0, alternatif penelitian utama0. Tidak ada pengesahan/import/training dataset penelitian utama otomatis.
Audit privat konfirmasi:<manifest_id>.research-audit.json menyimpan applying sebelum commit, confirmed sesudah commit; DB/FS tidak atomic bersama. Bila crash, ulangi melalui konfirmasi dengan file/mapping sama; kunci stabil merekonsiliasi respons yang sudah masuk. Tinjau lock stale bersama backupDB+manifest, jangan hapus lock/replay secara buta. Respons berubah harus direkonsiliasi manual, tidak ada fitur overwrite otomatis.

## Verifikasi
Regresi terakhir sebelum security review197passed34.07s; hasil akhir aktual di laporan sesi. Uji end-to-end WP tersimpan ->4eksperimen ML ->aktivasi research ->tidak terpilih pada prediksi selection dilakukan dengan fixture teknis30baris dalam transaksi DBtestrollback, bukan hasil penelitian. Browser test pengesahan Admin dan duplicate review/impor memakai fixture teknis terpisah pada DBtest, berhasil dan mobile390px tidak overflow. Dataset aktual hanya pemeriksaan preview;62respons,60consent,58lengkap,baris15/22C2unknown tetap dipertahankan. Minimal60 belum terpenuhi.
