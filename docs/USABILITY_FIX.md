# Revisi usability

Branch fix/usability. Tidak reset/mengubah data utama; checksum baris users, periode_seleksi, versi_konfigurasi, kriteria, bobot_periode, skala_penilaian sebelum/sesudah sama. Akun utama1, periode1, versi1, kriteria5,bobot5,skala25 dipertahankan. Tidak commit/push.

Admin /admin/users: tombol Tambah Pengguna kananatas, create /admin/users/new, edit /admin/users/ID/edit, reset /admin/users/ID/reset-password. Nama/email/role/status/passwordconfirm, visible toggle, hash,CSRF,duplicate checks. Lock activeadmins melindungi adminterakhir; selfdemotion/deactivation ditolak. Service caller commit. Race email DBIntegrityError ditangani tanpa mengekspos SQL. Resetpassword belum mencabut sesiaktif lain karena skema belum memiliki credential/session version; development limitation.

Formatter app/presentation/formatters.py: percent untuk percentagepoints (20->20%), metric untuk fraksi(.85->85%), num desimalID maksimal2, rupiah pemisahribuan. Hanya Jinja text; DB/JSONgrafik/perhitungan tidak diubah. Skala/namaC1..C5 dipresentasikan lengkap tanpa memodifikasi alias input/DB immutable. Konfigurasi ringkasan+accordion, totalbobot dinormalisasi tetap bukan mengubah metodeWP. Cakupan utama bobot/kuota/mets diperbaiki; raw jawaban asli dan JSON metadata tetap sumber apaadanya.

Ikon rootcause sprite nestedSVG tidak tertutup. Sprite23symbols dipulihkan validXML; iconmacro memakai trusted local inlinegeometry viewBox24x24,currentColor,size20. Tidak butuh CDN/initializer. Filter icon polygon benar validgeometri (bukan path). Menu/toggle/logout labelsaccessible/title tetap.

Verifikasi otomatis: regresi terakhir173passed37.56s sebelum final race-handler minor; finalhasil perintah dicatat chat. Browserfixture database testrollback: AddUser Penilai berhasil submit melalui UI, success toast+emailbaru terlihat; config20% bukan20.0000,5accordioncollapsed. Empatrole desktop1440/mobile390 dipantau, tidak overflow. Ikonsidebar/toggle/logout geometri+CSSterlihat diperiksa DOM, menu polygonfilter diperiksa terpisah. Screenshot belum terverifikasi. Browser sessionfixture tidak membuat akunmain.

User-facing limitations: auditusability bukan jaminan setiapkombinasi tindakan tanpa bug. Concurrent race multiconnection belum diuji. Passwordreset staff melalui saluran privat, sessionrevocation diperlukan sebelumproduction. RootDB tanpa password hanya localhost.
