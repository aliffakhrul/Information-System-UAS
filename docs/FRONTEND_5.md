# Frontend dan integrasi tahap5

Branch feature/frontend. Tidak ada commit/push/merge, data penelitian diimpor atau skema diubah. BantuanAI bukan atribusi jurnal/kontribusi manual anggota.

## Design system
Emerald047857, dark064E3B, slate0F172A, backgroundF8FAFC, accentD1FAE5. FontInter dan ikonLucide lokal dengan lisensi. Layoutpublik terpisah, sidebarrole desktopcollapsible/mobileoverlay, topbar/breadcrumb, toast dismissible, dialogkonfirmasi native accessible, tombolloading, formfocus/error, tablewrap/pagination, badge/tabs/tooltipsnative, empty/error. WP/ML grafikChartJS lokal dan tabelpendamping, confusionheatmap CSS.

## Menjalankan
.venv\Scripts\python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5000
Adminawal: .venv\Scripts\python.exe -m flask --app wsgi create-admin
Staf registrasi sebagai mahasiswa lalu admin mengubahrole melalui Pengguna. RootDBtanpapassword hanya developmentlokal; jangan tunnel/publish.

## Alur penelitian
Admin buatperiode draft, seedC1–C5, persyaratan, periksa bobot/skala lalu aktifkanperiode. Penilai importExcel/CSV -> mapping -> preview/cleaning -> konfirmasi kandidatpending. Periksa administratif/jawaban/dokumen dan simpan revisifinalpenilai. Matriks belum lengkap tidak boleh dipaksa siap. Admin sahkan konfigurasi setelah kohortvalid; penilai jalankanWP -> ranking/ekspor -> empat eksperimenML -> validasitraining -> aktivasi kompatibel. Mahasiswa prediksi tanpa bobot. Pimpinan laporan/evaluasi readonly. Keputusannarasumber wajib nyata/blind, tidak diisiAI.

## Verifikasi aktual
Regresiterakhir139passed21.56s. Satu percobaan suite timeout akibat transaksi browserfixture lama; serverfixture dihentikan lalu suite diulang lulus. Browser serverfixture memakai beaselect_test_db outertransactionrollback, tidak main.67pengukuranDOM tanpa overflow: empatdashboard pada1920/1440/1024/768/390;17halamanintegrasi pada1440/390;landing/login/register pada5viewport. GrafikWP3 danMLcomparison4datasets sertaMLsplit/support terkonfirmasi instanceChartJS aktif. Menu mobile/backdrop, modalcancel danfontInter diperiksa. Browserfixture menggunakan signed session khususaplikasipengujian; alurlogin/register diujiHTTPclient, bukan inputpasswordbrowsermanual. Importpreview/formCRUD/export diujiHTTPclient. Ini bukan klaim setiap tindakanCRUD selesaiUATmanual.

Screenshotlanding dicoba tetapi Page.captureScreenshot timeout; tidak ada screenshot terverifikasi. BuktiDOM privat di C:/Users/Acer/AppData/Local/hermes/cache/scratch/beaselect-ui-checks.json. Databaseutama/pengujian16entitas0baris sesudahrollback. Rawhash tetap sama.

## Batas
Datasetpenelitian belum terverifikasi60 dan belummemiliki WP/modelaktual; tampilanberisi emptystate jujur. Tooltip memakai title, bukan plugin. Tidak menambahBootstrap pada tahap ini; sistemCSSkhusus dipertahankan. Inline styling/script tidak digunakan. Perubahanmetode/bobotlabel tidak dilakukan. Pemilihanmodel/metrik sesuai tahap4, bukan optimasi test. UATakhir oleh anggota tetap diperlukan; tidak mengarang jurnal/refleksi/bukti.
