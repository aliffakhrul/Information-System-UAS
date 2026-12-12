"""Create only an editable draft; caller owns commit/rollback.

Eligibility defaults follow the draft poster: Saintek 2.75, Soshum 3.00.
These remain subject to research approval.
No applicants, accounts, documents, results, or fixed quota are synthesized.
"""
from decimal import Decimal

from sqlalchemy import select

from app.extensions import db
from app.models import BobotPeriode, Kriteria, PeriodeSeleksi, SkalaPenilaian, VersiKonfigurasi


# Bounds are lower-inclusive and upper-exclusive unless the final flag is True.
INITIAL_CRITERIA = (
    ("C1", "IPK", "benefit", 20, (
        ("IPK < 2.75", None, "2.75", False),
        ("2.75 <= IPK < 3", "2.75", "3", False),
        ("3 <= IPK < 3.25", "3", "3.25", False),
        ("3.25 <= IPK < 3.5", "3.25", "3.5", False),
        ("3.5 <= IPK <= 4", "3.5", "4", True),
    )),
    ("C2", "Penghasilan Orang Tua", "cost", 30, (
        ("Penghasilan < 1000000", None, "1000000", False),
        ("1000000 <= penghasilan < 2000000", "1000000", "2000000", False),
        ("2000000 <= penghasilan < 3000000", "2000000", "3000000", False),
        ("3000000 <= penghasilan < 4000000", "3000000", "4000000", False),
        ("Penghasilan >= 4000000", "4000000", None, False),
    )),
    ("C3", "Jumlah Tanggungan", "benefit", 20, (
        ("1 atau kurang", None, "1", True),
        ("2", "2", "2", True), ("3", "3", "3", True),
        ("4", "4", "4", True), ("5 atau lebih", "5", None, False),
    )),
    ("C4", "Prestasi", "benefit", 15, tuple(
        (label, None, None, False)
        for label in ("Tidak ada", "Fakultas", "Universitas", "Regional", "Nasional")
    )),
    ("C5", "Organisasi", "benefit", 15, tuple(
        (label, None, None, False)
        for label in ("Tidak ada", "Pasif", "Aktif", "Divisi", "Inti")
    )),
)


def create_initial_configuration(period, *, ipk_saintek=Decimal("2.75"), ipk_soshum=Decimal("3.00")):
    """Return an existing draft, otherwise create the initial version and scales.

    A non-draft period or any pre-existing approved version is rejected rather
    than silently creating a replacement. Existing criterion semantics must
    match, so a globally reused criterion cannot be reinterpreted by seeding.
    A period row lock serializes concurrent seed requests on MariaDB.
    """
    if not isinstance(period, PeriodeSeleksi):
        raise TypeError("period must be a PeriodeSeleksi")
    if period.status not in (None, "draft"):
        raise ValueError("Initial configuration requires a draft period")
    thresholds = tuple(Decimal(str(value)) for value in (ipk_saintek, ipk_soshum))
    if any(not value.is_finite() or not Decimal(0) <= value <= Decimal(4) for value in thresholds):
        raise ValueError("IPK thresholds must be finite values between 0 and 4")
    db.session.add(period)
    db.session.flush()
    locked_period = db.session.execute(
        select(PeriodeSeleksi).where(PeriodeSeleksi.id_periode == period.id_periode)
        .with_for_update().execution_options(populate_existing=True)
    ).scalar_one()
    if locked_period.status != "draft":
        raise ValueError("Initial configuration requires a draft period")
    versions = db.session.execute(
        select(VersiKonfigurasi).where(VersiKonfigurasi.id_periode == period.id_periode)
        .order_by(VersiKonfigurasi.nomor_versi)
    ).scalars().all()
    if versions:
        if len(versions) == 1 and versions[0].status == "draft":
            return versions[0]
        raise ValueError("Period already has a non-initial configuration")
    version = VersiKonfigurasi(
        periode=period, nomor_versi=1, kuota=None,
        ipk_saintek=thresholds[0], ipk_soshum=thresholds[1], status="draft",
        persentase_kuota=Decimal("40.00"),
        kebijakan_seri="penghasilan ASC, tanggungan DESC, kode_alternatif ASC",
    )
    db.session.add(version)
    for code, name, kind, weight, scales in INITIAL_CRITERIA:
        criterion = db.session.execute(select(Kriteria).where(Kriteria.kode == code)).scalar_one_or_none()
        if criterion is None:
            criterion = Kriteria(kode=code, nama=name, jenis=kind)
            db.session.add(criterion)
        elif criterion.nama != name or criterion.jenis != kind:
            raise ValueError(f"Existing criterion {code} conflicts with initial semantics")
        bobot = BobotPeriode(versi=version, kriteria=criterion, bobot=Decimal(weight))
        db.session.add(bobot)
        for score, (description, low, high, inclusive) in enumerate(scales, 1):
            db.session.add(SkalaPenilaian(
                bobot=bobot, deskripsi=description, skor=score,
                batas_bawah=None if low is None else Decimal(low),
                batas_atas=None if high is None else Decimal(high),
                batas_atas_inklusif=inclusive,
            ))
    db.session.flush()
    return version
