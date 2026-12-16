"""Aggregate operational insights for one scholarship period."""
from sqlalchemy import func, select

from app.extensions import db
from app.models import (
    Alternatif,
    DokumenPendaftaran,
    HasilWP,
    PeriodeSeleksi,
    Persyaratan,
    ProsesWP,
    VersiKonfigurasi,
)


ADMIN_STATUS_LABELS = {
    'belum_diverifikasi': 'Menunggu verifikasi',
    'perlu_perbaikan': 'Perlu perbaikan',
    'lolos': 'Lolos administrasi',
    'tidak_lolos': 'Tidak lolos administrasi',
}
DOCUMENT_STATUS_LABELS = {
    'belum_diverifikasi': 'Menunggu pemeriksaan',
    'valid': 'Valid',
    'tidak_valid': 'Perlu perbaikan',
}


def period_insights(period):
    """Return counts and distributions without loading applicant records."""
    period_id = period.id_periode
    alternatives = select(Alternatif).where(Alternatif.id_periode == period_id)

    def count(statement):
        return db.session.scalar(statement) or 0

    total = count(select(func.count()).select_from(alternatives.subquery()))
    status_rows = db.session.execute(
        select(Alternatif.status_administrasi, func.count())
        .where(Alternatif.id_periode == period_id)
        .group_by(Alternatif.status_administrasi)
    ).all()
    statuses = {key: value for key, value in status_rows}

    document_rows = db.session.execute(
        select(DokumenPendaftaran.status_verifikasi, func.count())
        .join(Alternatif, Alternatif.id_alternatif == DokumenPendaftaran.id_alternatif)
        .where(Alternatif.id_periode == period_id)
        .group_by(DokumenPendaftaran.status_verifikasi)
    ).all()
    documents = {key: value for key, value in document_rows}

    faculties = db.session.execute(
        select(Alternatif.fakultas, func.count())
        .where(Alternatif.id_periode == period_id)
        .group_by(Alternatif.fakultas)
        .order_by(func.count().desc(), Alternatif.fakultas.asc())
        .limit(8)
    ).all()

    missing_fields = {
        'Status aktif belum diketahui': count(
            select(func.count()).select_from(Alternatif).where(
                Alternatif.id_periode == period_id, Alternatif.aktif.is_(None)
            )
        ),
        'Rumpun ilmu belum diketahui': count(
            select(func.count()).select_from(Alternatif).where(
                Alternatif.id_periode == period_id, Alternatif.rumpun.is_(None)
            )
        ),
        'Status beasiswa belum diketahui': count(
            select(func.count()).select_from(Alternatif).where(
                Alternatif.id_periode == period_id,
                Alternatif.status_beasiswa.is_(None),
            )
        ),
    }

    required_count = count(
        select(func.count()).select_from(Persyaratan).where(
            Persyaratan.id_periode == period_id, Persyaratan.wajib.is_(True)
        )
    )
    missing_required_documents = 0
    if required_count:
        required_submissions = (
            select(func.count(func.distinct(DokumenPendaftaran.id_syarat)))
            .join(Persyaratan, Persyaratan.id_syarat == DokumenPendaftaran.id_syarat)
            .where(
                DokumenPendaftaran.id_alternatif == Alternatif.id_alternatif,
                Persyaratan.wajib.is_(True),
            )
            .correlate(Alternatif)
            .scalar_subquery()
        )
        missing_required_documents = count(
            select(func.count()).select_from(Alternatif).where(
                Alternatif.id_periode == period_id,
                required_submissions < required_count,
            )
        )

    process_count = count(
        select(func.count()).select_from(ProsesWP)
        .join(VersiKonfigurasi, VersiKonfigurasi.id_versi == ProsesWP.id_versi)
        .where(VersiKonfigurasi.id_periode == period_id)
    )
    ranked_count = count(
        select(func.count()).select_from(HasilWP)
        .join(ProsesWP, ProsesWP.id_proses == HasilWP.id_proses)
        .join(VersiKonfigurasi, VersiKonfigurasi.id_versi == ProsesWP.id_versi)
        .where(VersiKonfigurasi.id_periode == period_id)
    )

    return {
        'total': total,
        'statuses': [
            (ADMIN_STATUS_LABELS.get(key, key.replace('_', ' ').capitalize()), value)
            for key, value in sorted(statuses.items())
        ],
        'documents': [
            (DOCUMENT_STATUS_LABELS.get(key, key.replace('_', ' ').capitalize()), value)
            for key, value in sorted(documents.items())
        ],
        'faculties': [(name or 'Belum diisi', value) for name, value in faculties],
        'missing_fields': list(missing_fields.items()),
        'missing_required_documents': missing_required_documents,
        'required_count': required_count,
        'process_count': process_count,
        'ranked_count': ranked_count,
    }
