from sqlalchemy import select
from app.extensions import db
from app.models import PeriodeSeleksi


def save_period(name, status, period=None, mode='selection'):
    if status not in {'draft','aktif','ditutup'}:
        raise ValueError('Status periode tidak valid.')
    if period and period.status == 'ditutup' and status != 'ditutup':
        raise ValueError('Periode ditutup tidak dapat dibuka kembali; buat periode baru.')
    if status == 'aktif':
        query = select(PeriodeSeleksi).where(PeriodeSeleksi.status == 'aktif')
        if period:
            query = query.where(PeriodeSeleksi.id_periode != period.id_periode)
        if db.session.scalar(query):
            raise ValueError('Tutup periode aktif lain terlebih dahulu.')
    if mode not in {'selection','research'}:raise ValueError('Mode tidak valid.')
    period = period or PeriodeSeleksi(mode=mode)
    period.nama_periode, period.status = name.strip(), status
    db.session.add(period)
    db.session.commit()
    return period
