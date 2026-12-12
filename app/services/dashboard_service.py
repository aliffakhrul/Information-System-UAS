from sqlalchemy import select,func
from flask_login import current_user
from app.extensions import db
from app.models import User,PeriodeSeleksi,VersiKonfigurasi,Alternatif,DokumenPendaftaran,HasilWP


def dashboard_stats():
    role=current_user.role
    def count(model,*conditions):
        return db.session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0
    if role=='admin':
        return [('Pengguna',count(User)),('Periode',count(PeriodeSeleksi)),('Konfigurasi rancangan',count(VersiKonfigurasi,VersiKonfigurasi.status=='draft'))]
    if role=='penilai':
        return [('Alternatif',count(Alternatif)),('Belum diverifikasi',count(Alternatif,Alternatif.status_administrasi=='belum_diverifikasi')),('Dokumen menunggu',count(DokumenPendaftaran,DokumenPendaftaran.status_verifikasi=='belum_diverifikasi'))]
    if role=='pimpinan':
        return [('Periode aktif',count(PeriodeSeleksi,PeriodeSeleksi.status=='aktif')),('Administrasi lolos',count(Alternatif,Alternatif.status_administrasi=='lolos')),('Hasil WP tersimpan',count(HasilWP))]
    return [('Pendaftaran saya',count(Alternatif,Alternatif.id_user==current_user.id_user)),('Perlu perbaikan',count(Alternatif,Alternatif.id_user==current_user.id_user,Alternatif.status_administrasi=='perlu_perbaikan'))]
