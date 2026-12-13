"""Version lifecycle; caller owns transaction. No ranking or eligibility inference."""
from decimal import Decimal, ROUND_FLOOR
from sqlalchemy import select, func
from app.extensions import db
from app.models import (PeriodeSeleksi, VersiKonfigurasi, BobotPeriode,
                        SkalaPenilaian, Alternatif, ProsesWP)


def require_draft(version):
    if version.status != 'draft' or db.session.scalar(select(ProsesWP.id_proses).where(
            ProsesWP.id_versi == version.id_versi).limit(1)):
        raise ValueError('Konfigurasi telah disahkan/digunakan; klon untuk mengubah.')
    return version


def lock_version(version_id):
    version = db.session.scalar(select(VersiKonfigurasi).where(
        VersiKonfigurasi.id_versi == version_id).with_for_update()
        .execution_options(populate_existing=True))
    if version is None:
        raise LookupError('Versi tidak ditemukan')
    return version


def clone_version(source):
    """Serialize numbering on the period; copy values, not shared mutable rows."""
    db.session.execute(select(PeriodeSeleksi).where(
        PeriodeSeleksi.id_periode == source.id_periode).with_for_update()).scalar_one()
    number = db.session.scalar(select(func.max(VersiKonfigurasi.nomor_versi)).where(
        VersiKonfigurasi.id_periode == source.id_periode)) + 1
    clone = VersiKonfigurasi(id_periode=source.id_periode, nomor_versi=number,
        kuota=None, status='draft', ipk_saintek=source.ipk_saintek,
        ipk_soshum=source.ipk_soshum, persentase_kuota=source.persentase_kuota,
        kebijakan_seri=source.kebijakan_seri)
    db.session.add(clone)
    db.session.flush()
    for weight in db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi == source.id_versi)):
        copy = BobotPeriode(id_versi=clone.id_versi, id_kriteria=weight.id_kriteria, bobot=weight.bobot)
        db.session.add(copy)
        db.session.flush()
        for scale in db.session.scalars(select(SkalaPenilaian).where(SkalaPenilaian.id_bobot == weight.id_bobot)):
            db.session.add(SkalaPenilaian(bobot=copy, skor=scale.skor, deskripsi=scale.deskripsi,
                batas_bawah=scale.batas_bawah, batas_atas=scale.batas_atas,
                batas_atas_inklusif=scale.batas_atas_inklusif))
    db.session.flush()
    return clone


def validate_scales(scales):
    scales = sorted(scales, key=lambda row: row.skor)
    if [s.skor for s in scales] != [1, 2, 3, 4, 5]:
        raise ValueError('Setiap kriteria membutuhkan skor 1 sampai 5.')
    numeric = any(s.batas_bawah is not None or s.batas_atas is not None for s in scales)
    if not numeric:
        return
    previous = None
    for index, scale in enumerate(scales):
        low, high = scale.batas_bawah, scale.batas_atas
        if low is None and index != 0 or high is None and index != 4:
            raise ValueError('Batas terbuka hanya di ujung rentang numerik.')
        if low is not None and high is not None and (
                low > high or low == high and not scale.batas_atas_inklusif):
            raise ValueError('Rentang numerik kosong atau terbalik.')
        if previous is not None:
            if low < previous.batas_atas or low == previous.batas_atas and previous.batas_atas_inklusif:
                raise ValueError('Rentang numerik harus berurutan dan tidak tumpang tindih.')
        previous = scale


def approve_version(version):
    require_draft(version)
    weights = db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi == version.id_versi)).all()
    if not weights:
        raise ValueError('Konfigurasi tidak memiliki kriteria.')
    for weight in weights:
        if weight.bobot is None or not weight.bobot.is_finite() or weight.bobot <= 0:
            raise ValueError('Bobot harus positif.')
        validate_scales(db.session.scalars(select(SkalaPenilaian).where(
            SkalaPenilaian.id_bobot == weight.id_bobot)).all())
    # Research approval uses independent membership, never administrative lolos.
    if version.periode.mode=='research':
        from app.services.research_protocol_service import approved
        if not approved(version):raise ValueError('Sahkan protokol inklusi penelitian terlebih dahulu.')
        eligible=db.session.scalars(select(Alternatif.id_alternatif).where(Alternatif.id_periode==version.id_periode,Alternatif.research_verified_by.is_not(None),Alternatif.research_verified_at.is_not(None)).with_for_update()).all()
        if not eligible:raise ValueError('Belum ada kandidat penelitian terverifikasi.')
        from app.services.research_protocol_service import membership_valid
        if any(not membership_valid(db.session.get(Alternatif,identity),version) for identity in eligible):
            raise ValueError('Verifikasi penelitian harus sesuai protokol dan penilaian versi ini.')
        version.kuota=int((Decimal(len(eligible))*version.persentase_kuota/100).to_integral_value(rounding=ROUND_FLOOR))
        version.status='disahkan';db.session.flush();return version
    # Lock existing cohort rows; never guess administrative eligibility.
    eligible = db.session.scalars(select(Alternatif.id_alternatif).where(
        Alternatif.id_periode == version.id_periode,
        Alternatif.status_administrasi == 'lolos').with_for_update()).all()
    if not eligible:
        raise ValueError('Tidak dapat mengesahkan tanpa peserta lolos administrasi.')
    version.kuota = int((Decimal(len(eligible)) * version.persentase_kuota / Decimal(100)).to_integral_value(rounding=ROUND_FLOOR))
    version.status = 'disahkan'
    db.session.flush()
    return version
