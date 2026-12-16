"""BeaSelect persistence model; bulk SQL bypasses ORM audit guards.

Historical configuration and scoring rows are protected at ORM flush time.
Database permissions must prohibit direct/bulk mutation of historical records.
"""
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import event, inspect, select
from sqlalchemy.orm import Session

from app.extensions import db

USER_ROLES = ("admin", "user", "penilai", "pimpinan")


def pk():
    return db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True)


def fk(target, nullable=False):
    return db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"),
                     db.ForeignKey(target, ondelete="RESTRICT"), nullable=nullable)


def domain(name, *values):
    return db.Enum(*values, name=name, native_enum=True, create_constraint=True,
                   validate_strings=True)


def relation(target, reverse):
    return db.relationship(target, backref=db.backref(reverse, passive_deletes="all"))


def now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id_user = pk()
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    nama = db.Column(db.String(120), nullable=False)
    role = db.Column(domain("user_role", *USER_ROLES), nullable=False)
    is_active = db.Column(db.Boolean(create_constraint=True), nullable=False, default=True)
    nim = db.Column(db.String(12), nullable=True, unique=True)

    def get_id(self):
        return str(self.id_user)


class PeriodeSeleksi(db.Model):
    __tablename__ = "periode_seleksi"
    id_periode = pk()
    nama_periode = db.Column(db.String(100), nullable=False)
    mode = db.Column(domain("periode_mode", "selection", "research"), nullable=False, default="selection", server_default="selection")
    status = db.Column(domain("periode_status", "draft", "aktif", "ditutup"), nullable=False, default="draft")


class VersiKonfigurasi(db.Model):
    __tablename__ = "versi_konfigurasi"
    __table_args__ = (
        db.UniqueConstraint("id_periode", "nomor_versi"),
        db.CheckConstraint("nomor_versi > 0", name="ck_versi_nomor"),
        db.CheckConstraint("kuota IS NULL OR kuota >= 0", name="ck_versi_kuota"),
        db.CheckConstraint("status != 'disahkan' OR kuota IS NOT NULL", name="ck_versi_frozen_kuota"),
        db.CheckConstraint("ipk_saintek BETWEEN 0 AND 4 AND ipk_soshum BETWEEN 0 AND 4", name="ck_versi_ipk"),
        db.CheckConstraint("persentase_kuota BETWEEN 0 AND 100", name="ck_versi_persentase"),
    )
    id_versi = pk()
    id_periode = fk("periode_seleksi.id_periode")
    nomor_versi = db.Column(db.Integer, nullable=False)
    kuota = db.Column(db.Integer, nullable=True)
    ipk_saintek = db.Column(db.Numeric(3, 2), nullable=False)
    ipk_soshum = db.Column(db.Numeric(3, 2), nullable=False)
    status = db.Column(domain("versi_status", "draft", "disahkan"), nullable=False, default="draft")
    persentase_kuota = db.Column(db.Numeric(5, 2), nullable=False, default=40)
    kebijakan_seri = db.Column(db.String(255), nullable=False, default="penghasilan ASC, tanggungan DESC, kode_alternatif ASC")
    inclusion_policy = db.Column(db.JSON, nullable=True)
    protocol_reference = db.Column(db.String(255), nullable=True)
    protocol_approved_by = fk("users.id_user", nullable=True)
    protocol_approved_at = db.Column(db.DateTime, nullable=True)
    protocol_approver = relation("User", "approved_protocols")
    periode = relation("PeriodeSeleksi", "versi_konfigurasi")


class Kriteria(db.Model):
    __tablename__ = "kriteria"
    id_kriteria = pk()
    kode = db.Column(db.String(20), nullable=False, unique=True)
    nama = db.Column(db.String(120), nullable=False)
    jenis = db.Column(domain("kriteria_jenis", "benefit", "cost"), nullable=False)


class BobotPeriode(db.Model):
    __tablename__ = "bobot_periode"
    __table_args__ = (db.UniqueConstraint("id_versi", "id_kriteria"),
                      db.CheckConstraint("bobot > 0", name="ck_bobot_positif"))
    id_bobot = pk()
    id_versi = fk("versi_konfigurasi.id_versi")
    id_kriteria = fk("kriteria.id_kriteria")
    bobot = db.Column(db.Numeric(8, 4), nullable=False)
    versi = relation("VersiKonfigurasi", "bobot_periode")
    kriteria = relation("Kriteria", "bobot_periode")


class SkalaPenilaian(db.Model):
    __tablename__ = "skala_penilaian"
    __table_args__ = (db.UniqueConstraint("id_bobot", "skor"),
                      db.CheckConstraint("skor BETWEEN 1 AND 5", name="ck_skala_skor"),
                      db.CheckConstraint("batas_bawah IS NULL OR batas_atas IS NULL OR batas_bawah <= batas_atas", name="ck_skala_batas"))
    id_skala = pk()
    id_bobot = fk("bobot_periode.id_bobot")
    deskripsi = db.Column(db.String(255), nullable=False)
    skor = db.Column(db.Integer, nullable=False)
    batas_bawah = db.Column(db.Numeric(18, 2), nullable=True)
    batas_atas = db.Column(db.Numeric(18, 2), nullable=True)
    batas_atas_inklusif = db.Column(db.Boolean(create_constraint=True), nullable=False, default=False)
    bobot = relation("BobotPeriode", "skala_penilaian")


class Alternatif(db.Model):
    __tablename__ = "alternatif"
    __table_args__ = (db.UniqueConstraint("id_periode", "kode_alternatif"),
                      db.UniqueConstraint("id_periode", "id_user"),
                      db.UniqueConstraint("id_periode", "research_source_key"),
                      db.CheckConstraint("ipk BETWEEN 0 AND 4", name="ck_alternatif_ipk"),
                      db.CheckConstraint("semester > 0", name="ck_alternatif_semester"))
    id_alternatif = pk()
    id_periode = fk("periode_seleksi.id_periode")
    id_user = fk("users.id_user", nullable=True)
    kode_alternatif = db.Column(db.String(30), nullable=False)
    sumber = db.Column(domain("alternatif_sumber", "survei", "pendaftaran"), nullable=False)
    fakultas = db.Column(db.String(100), nullable=False)
    prodi = db.Column(db.String(100), nullable=False)
    rumpun = db.Column(domain("alternatif_rumpun", "saintek", "soshum"), nullable=True)
    semester = db.Column(db.Integer, nullable=False)
    aktif = db.Column(db.Boolean(create_constraint=True), nullable=True)
    ipk = db.Column(db.Numeric(3, 2), nullable=False)
    status_beasiswa = db.Column(domain("alternatif_beasiswa", "belum", "pernah", "sedang"), nullable=True)
    status_administrasi = db.Column(domain("alternatif_administrasi", "belum_diverifikasi", "perlu_perbaikan", "lolos", "tidak_lolos"), nullable=False, default="belum_diverifikasi")
    research_source_key = db.Column(db.String(64), nullable=True)
    research_response_hash = db.Column(db.String(64), nullable=True)
    research_verified_by = fk("users.id_user", nullable=True)
    research_verified_at = db.Column(db.DateTime, nullable=True)
    research_verified_version = fk("versi_konfigurasi.id_versi", nullable=True)
    research_verifier = db.relationship("User", foreign_keys=[research_verified_by])
    periode = relation("PeriodeSeleksi", "alternatif")
    user = db.relationship("User", foreign_keys=[id_user], backref=db.backref("alternatif", passive_deletes="all"))


class Persyaratan(db.Model):
    __tablename__ = "persyaratan"
    id_syarat = pk()
    id_periode = fk("periode_seleksi.id_periode")
    nama_syarat = db.Column(db.String(150), nullable=False)
    wajib = db.Column(db.Boolean(create_constraint=True), nullable=False, default=True)
    periode = relation("PeriodeSeleksi", "persyaratan")


class DokumenPendaftaran(db.Model):
    __tablename__ = "dokumen_pendaftaran"
    id_dokumen = pk()
    id_alternatif = fk("alternatif.id_alternatif")
    id_syarat = fk("persyaratan.id_syarat")
    lokasi_privat = db.Column(db.String(255), nullable=False)
    status_verifikasi = db.Column(domain("dokumen_status", "belum_diverifikasi", "valid", "tidak_valid"), nullable=False, default="belum_diverifikasi")
    catatan = db.Column(db.Text, nullable=True)
    alternatif = relation("Alternatif", "dokumen_pendaftaran")
    syarat = relation("Persyaratan", "dokumen_pendaftaran")


class Penilaian(db.Model):
    __tablename__ = "penilaian"
    id_nilai = pk()
    id_alternatif = fk("alternatif.id_alternatif")
    id_skala = fk("skala_penilaian.id_skala")
    id_user = fk("users.id_user")
    jawaban_asli = db.Column(db.Text, nullable=False)
    is_staff_review = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    waktu_penilaian = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    alternatif = relation("Alternatif", "penilaian")
    skala = relation("SkalaPenilaian", "penilaian")
    user = relation("User", "penilaian")


class ProsesWP(db.Model):
    __tablename__ = "proses_wp"
    id_proses = pk()
    id_versi = fk("versi_konfigurasi.id_versi")
    id_user = fk("users.id_user")
    waktu_proses = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    versi = relation("VersiKonfigurasi", "proses_wp")
    user = relation("User", "proses_wp")


class DetailProsesWP(db.Model):
    __tablename__ = "detail_proses_wp"
    __table_args__ = (db.UniqueConstraint("id_proses", "id_nilai"),)
    id_detail = pk()
    id_proses = fk("proses_wp.id_proses")
    id_nilai = fk("penilaian.id_nilai")
    proses = relation("ProsesWP", "detail_proses_wp")
    penilaian = relation("Penilaian", "detail_proses_wp")


class HasilWP(db.Model):
    __tablename__ = "hasil_wp"
    __table_args__ = (db.UniqueConstraint("id_proses", "id_alternatif"),
                      db.UniqueConstraint("id_proses", "ranking"),
                      db.CheckConstraint("ranking > 0", name="ck_hasil_ranking"),
                      db.CheckConstraint("label IN (0, 1)", name="ck_hasil_label"))
    id_hasil = pk()
    id_proses = fk("proses_wp.id_proses")
    id_alternatif = fk("alternatif.id_alternatif")
    vektor_s = db.Column(db.Double, nullable=False)
    vektor_v = db.Column(db.Double, nullable=False)
    ranking = db.Column(db.Integer, nullable=False)
    label = db.Column(db.Integer, nullable=False)
    proses = relation("ProsesWP", "hasil_wp")
    alternatif = relation("Alternatif", "hasil_wp")


class EksperimenML(db.Model):
    __tablename__ = "eksperimen_ml"
    id_eksperimen = pk()
    id_proses = fk("proses_wp.id_proses")
    algoritma = db.Column(domain("eksperimen_algoritma", "mlp", "decision_tree"), nullable=False)
    split = db.Column(domain("eksperimen_split", "70:30", "80:20"), nullable=False)
    random_state = db.Column(db.Integer, nullable=False)
    metrik = db.Column(db.JSON, nullable=False)
    manifest_split = db.Column(db.JSON, nullable=False)
    proses = relation("ProsesWP", "eksperimen_ml")


class EksperimenIndividual(db.Model):
    __tablename__ = "eksperimen_individual"
    id_eksperimen = pk()
    id_user = fk("users.id_user")
    nim = db.Column(db.String(12), nullable=False)
    parameter = db.Column(db.JSON, nullable=False)
    hasil = db.Column(db.JSON, nullable=False)
    dataset_sha256 = db.Column(db.String(64), nullable=False)
    waktu_eksperimen = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    user = relation("User", "eksperimen_individual")


class ModelML(db.Model):
    __tablename__ = "model_ml"
    id_model = pk()
    id_eksperimen = fk("eksperimen_ml.id_eksperimen")
    lokasi_model = db.Column(db.String(255), nullable=False)
    status = db.Column(domain("model_status", "aktif", "nonaktif"), nullable=False, default="nonaktif")
    eksperimen = relation("EksperimenML", "model_ml")


class ValidasiNarasumber(db.Model):
    __tablename__ = "validasi_narasumber"
    __table_args__ = (db.CheckConstraint("keputusan IN (0, 1)", name="ck_validasi_keputusan"),)
    id_validasi = pk()
    id_hasil = fk("hasil_wp.id_hasil")
    kode_narasumber = db.Column(db.String(30), nullable=False)
    keputusan = db.Column(db.Integer, nullable=False)
    alasan = db.Column(db.Text, nullable=False)
    waktu_penilaian = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    hasil = relation("HasilWP", "validasi_narasumber")


def _exists(session, statement):
    return session.execute(statement.limit(1)).first() is not None


def _frozen_version(session, version_id):
    if version_id is None:
        return False
    version = session.get(VersiKonfigurasi, version_id)
    state = inspect(version) if version is not None else None
    old_status = state.attrs.status.history.deleted if state is not None else ()
    persisted_status = session.execute(select(VersiKonfigurasi.status).where(
        VersiKonfigurasi.id_versi == version_id
    )).scalar_one_or_none()
    return (version is not None and (version.status == "disahkan" or "disahkan" in old_status or persisted_status == "disahkan")
            or _exists(session, select(ProsesWP.id_proses).where(ProsesWP.id_versi == version_id)))


def _protected(session, obj):
    if isinstance(obj, VersiKonfigurasi):
        return _frozen_version(session, obj.id_versi)
    if isinstance(obj, BobotPeriode):
        ids = [obj.id_versi, *inspect(obj).attrs.id_versi.history.deleted]
        if obj.versi is not None:
            ids.append(obj.versi.id_versi)
        return any(_frozen_version(session, value) for value in ids)
    if isinstance(obj, SkalaPenilaian):
        ids = [obj.id_bobot, *inspect(obj).attrs.id_bobot.history.deleted]
        weights = [session.get(BobotPeriode, value) for value in ids if value is not None]
        if obj.bobot is not None:
            weights.append(obj.bobot)
        return any(_protected(session, weight) for weight in weights if weight is not None)
    if isinstance(obj, Kriteria):
        return _exists(session, select(BobotPeriode.id_bobot).where(BobotPeriode.id_kriteria == obj.id_kriteria))
    if isinstance(obj, Penilaian):
        return _exists(session, select(DetailProsesWP.id_detail).where(DetailProsesWP.id_nilai == obj.id_nilai))
    return False


@event.listens_for(Session, "before_flush")
def protect_historical_rows(session, flush_context, instances):
    """Guard normal ORM updates/deletes; not bulk SQL or external DB clients.

    Draft -> disahkan is permitted once; subsequent column edits are denied.
    Kriteria becomes immutable as soon as a persisted weight references it.
    """
    with session.no_autoflush:
        for obj in set(session.dirty) | set(session.deleted) | set(session.new):
            if not isinstance(obj, (VersiKonfigurasi, BobotPeriode, SkalaPenilaian, Kriteria, Penilaian)):
                continue
            state = inspect(obj)
            if obj in session.new:
                if isinstance(obj, (BobotPeriode, SkalaPenilaian)) and _protected(session, obj):
                    raise ValueError("Cannot extend an immutable configuration")
                continue
            changed = obj in session.deleted or any(
                state.attrs[column.key].history.has_changes() for column in state.mapper.column_attrs
            ) or any(state.attrs[rel.key].history.has_changes() for rel in state.mapper.relationships if rel.direction.name == "MANYTOONE")
            if not changed:
                continue
            if isinstance(obj, VersiKonfigurasi):
                old_status = session.execute(select(VersiKonfigurasi.status).where(
                    VersiKonfigurasi.id_versi == obj.id_versi
                )).scalar_one()
                if obj not in session.deleted and old_status == "draft" and obj.status == "disahkan":
                    if not _exists(session, select(ProsesWP.id_proses).where(ProsesWP.id_versi == obj.id_versi)):
                        continue
            if _protected(session, obj):
                raise ValueError(f"{type(obj).__name__} is immutable once used or approved")
