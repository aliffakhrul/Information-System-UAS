from sqlalchemy import select,func
from flask_login import current_user
from app.extensions import db
from app.models import User, PeriodeSeleksi, Alternatif, ProsesWP


def dashboard_stats():
    role=current_user.role
    def count(model,*conditions):
        return db.session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0
    if role=='admin':
        return [
            ('Pengguna', count(User)),
            ('Periode aktif', count(PeriodeSeleksi, PeriodeSeleksi.status == 'aktif')),
            ('Alternatif', count(Alternatif)),
            ('Proses WP', count(ProsesWP)),
        ]
    return [('Pendaftaran saya',count(Alternatif,Alternatif.id_user==current_user.id_user)),('Perlu perbaikan',count(Alternatif,Alternatif.id_user==current_user.id_user,Alternatif.status_administrasi=='perlu_perbaikan'))]
