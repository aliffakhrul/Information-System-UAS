# Pemisahan alur penelitian dan seleksi

Implementasi saat ini preview/simulasi, bukan pengesahan metodologi. Tidak ada migration atau perubahan data utama. Mode seleksi mempertahankan seluruh administrasi/dokumen/penilaianfinal. Mode penelitian menilai persetujuan, kelengkapan dan kategori C1–C5; aturan semester3–7 dan tidak sedang menerima beasiswa dapat ditoggle sebagai simulasi terdokumentasi pada ekspor. Unknown aktif/rumpun tetap NULL dan tidak berarti lolos. Penelitian tidak dapat dikonfirmasi ke tabel seleksi, prosesWP historis, labelML atau modelML; WP penelitian memakai engineyangsama tetapi hanya respons simulasi tanpa persistence.

## Hasil aktual
62total,60consent,2menolak.58criterion-complete. C2unknown barisExcel15,22: Tidak mengetahui/tidak bersedia menjawab; tindakan klarifikasi, jangan imputasi.21sedangbeasiswa;1semesteroutside berada di kelompok21tersebut. Statusaktif/rumpun tidak tersedia pada seluruh60consent.1duplicateindication tidak otomatis dihapus. Simulasi criteria-only58kandidat; simulationsemester+scholarship37.0alternatiffinalterverifikasi; target60 belum terpenuhi.

## UI
Pemetaan labelIndonesia dan rekomendasiheader yang dapat dikoreksi. Preview summarycards, frekuensialasan tumpangtindih, filter/pencarian/pagination20, tabelC1..C5, jawaban/auditexpandable, eksporXLSX. SHA256 dipindahDetailAudit. Mode/rules dipertahankan padafilter/page/export dan ditandai simulasi. Route POSTresearch-simulation tidak membuat ProsesWP.

## Perubahan skema yang harus disetujui sebelum penelitianfinal
Tetap16entitas memungkinkan amendmentkolom: periode_seleksi.mode ('research'/'selection') immutable; versi_konfigurasi inclusion_policy JSON/protocol_version/approval_reference; proses_wp cohort_manifest_hash dan processing_mode yang diverifikasi sama dengan periode; manifestprivat source/mode/protocolfingerprint wajib; eksperimen/model mengikat proses+mode pada fingerprint danUIprediksi menolak crossmode tanpa protokol. Alternatif penelitian tetap status_administrasi belum_diverifikasi, eligibility penelitian dihitung dari policy terpisah, tidak menggunakan lolosadministrasi. Kuota penelitian dibekukan dari researchcohortvalid, bukan seleksicohort. Model penelitian diberi identitas simulasiakademik. Semua perubahan perlu persetujuan ERD/kamusdata dan inclusionmethodology sebelum migration. Tidak menambah entitas secara diamdiam. Belum diterapkan; tidak mengklaim pemisahan persistedresearch sudah selesai.

## Uji
Previewactual menggunakan DBtestrollback+scratchprivate, tidak confirm/importdatautama. Browser mapping/previewdua mode/matriks pada1440/390 lulusHTTP200/nooverflow. Port5060 diblokirbrowser sehingga pemeriksaan diulang5058 (localhost). Fullregression dicatat chat. Dataset tidak berubah. Belum ada UATnarasumber/keputusan/labelpenelitian.
