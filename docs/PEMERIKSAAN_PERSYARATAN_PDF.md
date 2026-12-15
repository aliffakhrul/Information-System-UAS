# Pemeriksaan BeaSelect terhadap panduan UAS

Pemeriksaan ini merangkum isi *Project-Sistem Informasi-new.pdf* dan implementasi di repositori. Persyaratan dalam PDF adalah instruksi mata kuliah. Isi PDF tidak diperlakukan sebagai permintaan mengubah data penelitian atau mengarang bukti akademik.

## Kesesuaian yang sudah diimplementasikan

| Persyaratan panduan | Bukti di aplikasi | Status |
| --- | --- | --- |
| Objek pilihan, seleksi penerima beasiswa internal fakultas | Nama produk, skema, dan alur pendaftaran BeaSelect | Sesuai |
| SPK web dengan lima kriteria dan bobot/jenis yang dapat diatur | CRUD kriteria, bobot, versi, dan skala; WP menggunakan jenis benefit/cost | Sesuai |
| Login dan pembatasan peran Admin, Penilai, dan Pimpinan | BeaSelect memakai dua peran. Admin menjalankan konfigurasi, penilaian, WP, evaluasi, dan pelaporan. User mengelola pengajuan sendiri dan dapat mencoba prediksi | Berbeda dari panduan. Penilai dan Pimpinan menjadi fungsi Admin |
| Prediksi dari input kriteria tanpa input bobot | Form prediksi mahasiswa dan prediksi publik simulasi | Sesuai |
| Pelatihan dan perbandingan MLP serta Decision Tree pada split 70:30 dan 80:20 | Mesin ML menghitung empat eksperimen, metrik kelas, dan confusion matrix | Sesuai sebagai fitur |
| Data skala dan data penilaian disimpan terpisah | Model SkalaPenilaian dan Penilaian merupakan tabel terpisah | Sesuai |
| Kebutuhan fungsional dan nonfungsional | Modul akun, periode, kriteria, pendaftaran, penilaian, WP, ML, dan laporan tersedia; keamanan dan kinerja didokumentasikan | Sebagian. Ambang kinerja tugas perlu diuji dan bukti availability/UAT dilengkapi |

## Yang belum memenuhi target atau perlu dilengkapi

| Persyaratan panduan | Kondisi yang ditemukan | Yang perlu diselesaikan |
| --- | --- | --- |
| Minimal 60 data alternatif untuk penelitian | Dari 62 respons, 60 menyetujui, 58 lengkap, dan 37 memenuhi filter awal simulasi. Target 60 belum terpenuhi | Lengkapi data dengan persetujuan dan nilai valid. Jangan membuat respons sintetis |
| Perbandingan dengan keputusan manual narasumber minimal 10 data | Belum ada kumpulan penilaian buta narasumber yang dipasangkan dengan alternatif | Narasumber menilai paling sedikit 10 alternatif anonim sebelum melihat hasil sistem |
| Diagram Konteks, DFD Level 1, ERD 3NF, dan use case | Rancangan dibahas dalam berkas laporan kerja, tetapi diagram final belum menjadi paket gambar laporan | Gambar, cek konsistensi alur dan tabel, lalu masukkan diagram final |
| Laporan akhir 12–15 halaman | Laporan ringkasan saat ini 8 halaman | Tambahkan substansi yang bersumber dari bukti asli dan sesuaikan panjang laporan dengan ketentuan |
| Perhitungan WP manual tiga alternatif nyata | Belum ada lembar hitungan tulisan tangan bertanggal dan cocok dengan keluaran | Anggota menghitung dan menandatangani pekerjaannya sendiri, lalu lampirkan foto/pindaian dan rekonsiliasi |
| Personalisasi setiap anggota dengan empat digit akhir NIM dan parameter individual | Modul personalisasi individual belum tersedia | Implementasikan bobot, split, random state, dan riwayat individual dari aturan tugas secara terpisah per anggota |
| Dua skenario UAT oleh setiap anggota | Belum ada rekaman UAT anggota | Tiap anggota menjalankan dan mencatat dua skenario berbeda beserta hasil nyata |
| Jurnal kerja harian, tiga pertanyaan refleksi, bukti narasumber | Tidak dapat dihasilkan dari aplikasi atau dibuat otomatis | Kelompok mengumpulkan jurnal, refleksi, foto kunjungan, identitas dan kontak dengan izin, serta tanda tangan atau surat asli |
| Riwayat Git minimal 10 commit per anggota sepanjang dua minggu | Riwayat kepengarangan dan rentang waktu belum dibuktikan oleh salinan proyek | Periksa repository bersama kelompok dan lampirkan bukti riwayat asli |

## Catatan metode

- Prediksi kelompok di halaman simulasi membandingkan model dengan label WP, bukan dengan keputusan penerimaan resmi.
- Dataset Excel tidak mempunyai kolom fakultas, rumpun ilmu, atau status mahasiswa aktif yang cukup untuk memvalidasi syarat tersebut secara penuh. Status kosong tidak dianggap lulus administrasi.
- Mode simulasi publik memakai 37 alternatif dan menghasilkan kuota 14. Hasil ini tidak memenuhi target minimum data penelitian dalam panduan.
- Tampilan peringkat simulasi dibedakan dari proses seleksi resmi yang menggunakan konfigurasi tersimpan dan verifikasi petugas.

## Dampak pekerjaan UI/UX

Navigasi ruang kerja berada di sisi kiri pada desktop dan dapat dibuka dari bagian bawah layar pada ponsel. Beranda menampilkan layanan dalam daftar, halaman simulasi menempatkan ringkasan survei di atas formulir, dan autentikasi memakai satu kolom. Persyaratan akademik tercatat pada tabel pemeriksaan di atas.
