from sqlalchemy import select,func
from flask_login import current_user
from app.extensions import db
from app.models import User,PeriodeSeleksi,VersiKonfigurasi,Alternatif,ProsesWP,EksperimenML,ValidasiNarasumber,HasilWP


def dashboard_context():
    role=current_user.role
    periods=db.session.scalars(select(PeriodeSeleksi).order_by(PeriodeSeleksi.id_periode.desc()).limit(6)).all()
    latest=db.session.scalar(select(VersiKonfigurasi).order_by(VersiKonfigurasi.id_versi.desc()))
    processes=db.session.scalars(select(ProsesWP).order_by(ProsesWP.id_proses.desc()).limit(5)).all() if role!='mahasiswa' else []
    accounts=[(r,db.session.scalar(select(func.count()).select_from(User).where(User.role==r))) for r in ['admin','penilai','pimpinan','mahasiswa']] if role=='admin' else []
    steps=[]
    if role=='penilai':
        counts={
            'alternatif':db.session.scalar(select(func.count()).select_from(Alternatif)),
            'lolos':db.session.scalar(select(func.count()).select_from(Alternatif).where(Alternatif.status_administrasi=='lolos')),
            'wp':db.session.scalar(select(func.count()).select_from(ProsesWP)),
            'ml':db.session.scalar(select(func.count()).select_from(EksperimenML)),
        }
        steps=[('Siapkan data alternatif','/penilai/alternatif/',counts['alternatif']),('Verifikasi administrasi','/pendaftaran/verifikasi',counts['lolos']),('Periksa matriks dan jalankan WP','/penilai/wp/',counts['wp']),('Evaluasi model prediksi','/ml/',counts['ml'])]
    applications=db.session.scalars(select(Alternatif).where(Alternatif.id_user==current_user.id_user).order_by(Alternatif.id_alternatif.desc()).limit(5)).all() if role=='mahasiswa' else []
    return {'periods':periods,'latest_config':latest,'recent_processes':processes,'account_roles':accounts,'selection_steps':steps,'applications':applications}
