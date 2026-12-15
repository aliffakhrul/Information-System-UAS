# Machine Learning tahap4

Implementasi dibantu AI sesuai izin pengguna; bukan jurnal/kontribusi manual anggota. Tidak ada training penelitian atau hasil fixture yang disajikan sebagai hasil penelitian. Tidak ada skema/entitas baru.

## Penggunaan
Penilai/Pimpinan /ml/: kesiapan proses WP, distribusi kelas, daftar eksperimen dan grafik lokal Chart.js4.4.9. Penilai memilih proses dan random state lalu menjalankan empat skenario; Pimpinan read-only dan ekspor. Detail /ml/eksperimen/ID: metrics perkelas/macro/weighted/support, confusion matrix urutan0,1, parameter, warning, waktu, manifest anggota. /ml/export mengunduh workbook ringkasan/perkelas/confusion. Penilai mengaktifkan model melalui POSTCSRF pada detail. Mahasiswa /ml/prediksi: nilai asli numerik atau kategori sesuai skala model, tidak memasukkan bobot. Empty state jika model belum siap. Prediksi bukan keputusan resmi dan probabilitas bukan peluang pasti beasiswa.

## Protokol
Input hanya snapshot proses WP disahkan, skor dinamis dengan urutan fitur yang tercatat; target labelWP. Kode hanya identitas pelacakan. prepare_dataset menolak fitur label/ranking/S/V/kode, nonfinite, skor<=0, duplikasi, mismatch dan label nonbiner. Dua kelas wajib. Holdout stratifikasi70:30/80:20 sama antaralgoritma dan seed. Stratifikasi tak memadai ditolak, tidak diganti fallback tersembunyi. Warning target<60 tampil; bukan penetapan bahwa penelitian memenuhi syarat.

MLP: StandardScaler dalam Pipeline, hidden_layer_sizes(8,), activationrelu, solverlbfgs, max_iter1000, random_state pilihan. Learning rate tidak dituning karena lbfgs bukan solver learningrate bertahap. Tree: gini,max_depth4,min_samples_split4,min_samples_leaf2,random_state sama. Parameter tetap sebelum evaluasi test.

Validasi training StratifiedKFold maksimal3fold sesuai dukungan kelas, dilakukan pada training saja dengan pipeline clone. Scaler fit hanya training termasuk setiap fold. Aktivasi dibatasi model macroF1 validasi training tertinggi dalam batch sumber proses (tidak memakai accuracy/F1testing untuk pemilihan). Ini pembandingan prosedur/fixedmodel, bukan hyperparameter tuning test. CV tak memungkinkan => skorNone dan aktivasi diblokir. Artefak tetap model yang dilatih pada partisi training eksperimen, bukan klaim refit seluruh kohort. Pemilihan lintas rasio mempunyai keterbatasan ukuran training/validation berbeda dan tetap harus dilaporkan.

Zero_division=0, confusion labels[0,1], y_true/y_pred disimpan. ConvergenceWarning dicatat dalam metadata, termasuk warningfold; tidak dipalsukan sebagai konvergen. Warning tidak otomatis membuat model aman untuk production.

## Artefak dan kompatibilitas
instance/models nama acak joblib privat; tidak menerima model upload. DB eksperimen_ml/model_ml menyimpan manifest/mets/reference, checksumartifact, versi library, fitur, fingerprintfullconfig+scales+quota+tie dan dataset. Sebelum deserialization verifikasi path/checksum/versi. Clone konfigurasi terbaru membuat model lama tidak kompatibel meskipun approved lama immutable. Dashboard/prediksi menonaktifkan stale active model secara lazy; bukan triggerDB. Aktivasi mematikan model aktif lain. File/rootSQL terpercaya tetap bagian trustedcomputingbase; joblib bukan format aman untuk sumber tidak dipercaya. BackupDB+artefak+snapshotWP bersama.

Training sinkron, local-lock perproses mencegah submit paralel di mesin ini. Bukan distributedjobqueue; datasetbesar membutuhkan worker/job lifecycle. Empat model disimpan setelah semua training berhasil, rollback/cleanup file jika error. Tidak ada audit kerentanan dependency menyeluruh.

## Pengujian
.venv\Scripts\python.exe -m pytest -q --basetemp=C:/Users/Acer/AppData/Local/hermes/cache/scratch/beaselect-ml-tests
.venv\Scripts\python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5000

Training aktual fixture teknis dan WPfixture pada beaselect_test_db rollback; bukan responden/label penelitian. DB utama tidak diisi. Dataset aktual tetap belum siap: tidak ada prosesWP/model penelitian sah; verifikasi responden dan target60 belum terpenuhi. UATbrowserterautentikasi lengkap dan review visualgrafik masih perlu anggota. Chart.js disimpan lokal beserta LICENSE.md.
