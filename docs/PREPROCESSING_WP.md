# Tahap3 preprocessing dan WP

Tidak ada perubahan skema16 entitas, training ML, commit/push atau konfirmasi import penelitian otomatis. Semua hasil perhitungan dalam tests adalah fixture teknis rollback, bukan hasil penelitian.

## Alur website
Penilai membuka /penilai/preprocessing/, upload XLSX/CSV, pilih worksheet/barisheader, petakan kolom dan versi draft, periksa preview. Source8MB, ZIP50MB expanded,10000rows128cols250000cells. Source/manifests privat instance/imports; owner enforced. Konfirmasi eksplisit hanya memasukkan kandidat lengkap yang tidak diketahui gagal administrasi sebagai alternatif belum_diverifikasi, tanpa akun mahasiswa atau Penilaian final. Raw, skor usulan, alasan dan baris sumber tetap dalam manifest. Import ulang sumber/worksheet/periode sama idempotent; konfigurasi berubah menolak manifest lama. File lock tertinggal/kondisi filesystemDB tidak sinkron perlu rekonsiliasi admin, bukan menghapus riwayat secara buta. Dataset ditolak persetujuannya tidak masuk analisis; raw file tetap akses terbatas.

Skor memakai skala DB; adapter kategori survei C1–C5 eksplisit. Kriteria tambahan dinamis didukung mesinWP, tetapi import survei lima kolom tidak otomatis bisa memetakan kriteria baru tanpa adapter yang disahkan. Unknown tidak diimputasi. Jawaban serupa ditandai, bukan dihapus.

/penilai/wp/ menyediakan simulasi draft atau penyimpanan versi disahkan. Matriks per versi mempunyai pencarian/filter/pagination. Penilaian final dipilih dari revisi role penilai, bukan mahasiswa. Lolos administrasi harus lengkap atribut dan dokumen. Konfigurasi disahkan yang kohortnya tidak lengkap penilaian ditolak, bukan diam-diam mengecilkan kuota. Normalisasi bobot, signed exponent, logS, S/V, ranking presisi penuh dan floor quota dilakukan mesin murni dinamis. Kebijakan seri whitelist income_dependents_code atau code; teks tidak dieksekusi. Tie exact floating logS, bukan kesamaan angka tampilan. Cost tidak dibalik dua kali.

Riwayat /penilai/wp/proses/ID memakai konfigurasi immutable dan detail_proses_wp referensi id_nilai terpilih. Metadata privat instance/wp_snapshots/ID.json menyimpan algorithm wp-log-v1, kriteria, kohort/input, pengecualian, kuota/policy dan SHA256. DB commit dan file bukan transaksi terdistribusi; backup wajib menyertakan keduanya. Pembacaan menolak checksum/reference mismatch atau file hilang. Akses root/rawSQL tetap dapat melewati ORMguards.

Ekspor Excel dari halaman detail berisi Metadata, Dataset_ML, Ranking. DatasetML kolom kode + skor dinamis + label; fitur hanya skor, bukan kode/S/V/ranking/label. Tidak ada training.

Validasi /penilai/wp/hasil/ID/validasi menampilkan input tanpa S/V/ranking/label; keputusan nyata wajib diisi manual. Narasumber sama tidak ditimpa. Ringkasan/ekspor di /penilai/wp/proses/ID/validasi menampilkan kesesuaian dan warning jika <10 alternatif unik. Modeblind adalah pemisahan tampilan, bukan jaminan evaluator belum pernah melihat hasil pada halaman lain; narasumber harus menilai sebelum diperlihatkan ranking.

## Hasil dataset lokal
62 total,60consent,2rejected;58complete criterion candidates;21known administratively excluded (semester outlier overlaps scholarship active);39needsverification termasuk2incomeunknown;37complete import candidates;0verified.1duplicate indication not exclusion. Target60valid belum terpenuhi. Tidak ada labelWP penelitian atau datasetML aktual sebelum verifikasi/pengesahan. Angka ini pemeriksaan nyata source lokal, bukan konstanta runtime.

## Verifikasi
python proyek .venv/Scripts/python.exe; pytest menggunakan transaksi beaselect_test_db dan scratch private manifests. Jalankan python -m pytest -q --basetemp=C:/Users/Acer/AppData/Local/hermes/cache/scratch/beaselect-stage3-tests. Jangan menjalankan tests terhadap DButama.

Batas UI: distribusi memakai angka aktual dan HTMLmeter, belum Chart.js interaktif. Preview lengkap dibaca penilai; belum auto header mapping semantik. Antarmuka terautentikasi diuji HTTPclient; pemeriksaan browser hanya akses anonim dan login mobile. Bukan UATlengkap.
