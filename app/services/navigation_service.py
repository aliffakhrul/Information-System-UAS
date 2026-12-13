from flask_login import current_user


def navigation():
    if not current_user.is_authenticated:return []
    role=current_user.role
    maps={
      'admin':[('Dashboard','/admin/','layout-dashboard'),('Pengguna','/admin/users','users'),('Periode seleksi','/admin/periode','calendar'),('Kriteria & konfigurasi','/admin/config/','sliders-horizontal')],
      'penilai':[('Dashboard','/penilai/','layout-dashboard'),('Data alternatif','/penilai/alternatif/','users'),('Import dataset','/penilai/preprocessing/','upload'),('Data cleaning','/penilai/preprocessing/','filter'),('Matriks keputusan','/penilai/wp/#matriks','table-2'),('Weighted Product','/penilai/wp/','calculator'),('Ranking & pelabelan','/penilai/wp/#riwayat','list-ordered'),('Machine Learning','/ml/','brain-circuit'),('Validasi narasumber','/laporan/validasi','clipboard-check'),('Ekspor laporan','/laporan/','download')],
      'pimpinan':[('Dashboard','/pimpinan/','layout-dashboard'),('Ranking & laporan','/laporan/','list-ordered'),('Evaluasi ML','/ml/','chart-column'),('Validasi narasumber','/laporan/validasi','clipboard-check')],
      'mahasiswa':[('Dashboard','/mahasiswa/','layout-dashboard'),('Pendaftaran & berkas','/pendaftaran/','file-text'),('Riwayat pendaftaran','/pendaftaran/#riwayat','history'),('Prediksi kelayakan','/ml/prediksi','sparkles')],
    }
    return maps.get(role,[])
