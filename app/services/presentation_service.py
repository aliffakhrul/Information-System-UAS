from flask import url_for
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Alternatif, PeriodeSeleksi, ProsesWP, VersiKonfigurasi


def dashboard_context():
    periods = select(PeriodeSeleksi).order_by(PeriodeSeleksi.id_periode.desc()).limit(6)
    if current_user.role == 'admin':
        steps = [
            ('Kelola periode dan bobot', 'configuration.index'),
            ('Impor data survei', 'preprocessing.index'),
            ('Periksa alternatif dan tetapkan penilaian', 'evaluation.index'),
            ('Hitung Weighted Product', 'wp.index'),
            ('Latih dan evaluasi model', 'ml.index'),
            ('Buka hasil dan validasi', 'reports.index'),
        ]
        return {
            'periods': db.session.scalars(periods).all(),
            'latest_config': db.session.scalar(select(VersiKonfigurasi).order_by(VersiKonfigurasi.id_versi.desc())),
            'recent_processes': db.session.scalars(select(ProsesWP).order_by(ProsesWP.id_proses.desc()).limit(5)).all(),
            'selection_steps': [(label, url_for(endpoint)) for label, endpoint in steps],
        }
    applications = (select(Alternatif).where(Alternatif.id_user == current_user.id_user)
                    .order_by(Alternatif.id_alternatif.desc()).limit(5))
    return {
        'periods': db.session.scalars(periods.where(PeriodeSeleksi.status == 'aktif',
                                                 PeriodeSeleksi.mode == 'selection')).all(),
        'applications': db.session.scalars(applications).all(),
    }
