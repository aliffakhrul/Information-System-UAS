from datetime import datetime,timezone
from sqlalchemy import select
from app.extensions import db
from app.models import VersiKonfigurasi,Alternatif,Penilaian,User


def approved(version):
    return bool(version.periode.mode=='research' and version.protocol_approved_by and version.protocol_approved_at and version.protocol_reference and isinstance(version.inclusion_policy,dict))


def approve_protocol(version,actor,reference,semester=False,scholarship=False):
    if actor.role!='admin' or not actor.is_active:raise ValueError('Hanya Admin aktif dapat mengesahkan protokol.')
    if version.periode.mode!='research' or version.status!='draft' or approved(version):raise ValueError('Protokol harus pada rancangan penelitian yang belum disahkan.')
    if not reference.strip() or len(reference)>255:raise ValueError('Referensi persetujuan wajib diisi, maksimal 255 karakter.')
    version.inclusion_policy={'consent':True,'complete_criteria':True,'duplicate_review':True,'semester':bool(semester),'scholarship':bool(scholarship)}
    version.protocol_reference=reference.strip();version.protocol_approved_by=actor.id_user;version.protocol_approved_at=datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.flush()


def membership_valid(alternative,version):
    # Each new protocol approval requires a later explicit review and same-version scores.
    stamp=alternative.research_verified_at
    if alternative.research_verified_version!=version.id_versi:return False
    if not approved(version) or not stamp or not alternative.research_verified_by or not alternative.research_source_key:return False
    approval=version.protocol_approved_at
    if stamp.replace(tzinfo=None)<approval.replace(tzinfo=None):return False
    policy=version.inclusion_policy
    if policy.get('semester') and not 3<=alternative.semester<=7:return False
    if policy.get('scholarship') and alternative.status_beasiswa not in {'belum','pernah'}:return False
    from app.services.wp_service import configuration
    weights,_=configuration(version)
    rows=db.session.scalars(select(Penilaian).where(Penilaian.id_alternatif==alternative.id_alternatif)).all()
    return bool(weights) and {n.skala.id_bobot for n in rows if n.user.role=='penilai' and n.skala.bobot.id_versi==version.id_versi}=={w.id_bobot for w in weights}


def verify_research(alternative,version,evaluator):
    if evaluator.role!='penilai' or not evaluator.is_active or not approved(version):raise ValueError('Penilai dan protokol penelitian sah diperlukan.')
    if alternative.id_periode!=version.id_periode or version.status!='draft' or not alternative.research_source_key:raise ValueError('Alternatif penelitian tidak sesuai atau telah dibekukan.')
    from app.services.assessment_service import current_version
    if current_version(alternative).id_versi!=version.id_versi:raise ValueError('Verifikasi harus memakai versi terkini.')
    from app.services.wp_service import configuration
    weights,_=configuration(version)
    rows=db.session.scalars(select(Penilaian).where(Penilaian.id_alternatif==alternative.id_alternatif).order_by(Penilaian.id_nilai)).all()
    got={n.skala.id_bobot for n in rows if n.user.role=='penilai' and n.skala.bobot.id_versi==version.id_versi}
    if got!={w.id_bobot for w in weights}:raise ValueError('Lengkapi penilaian final penilai pada versi ini.')
    policy=version.inclusion_policy
    if policy.get('semester') and not 3<=alternative.semester<=7:raise ValueError('Semester tidak memenuhi protokol.')
    if policy.get('scholarship') and alternative.status_beasiswa not in {'belum','pernah'}:raise ValueError('Status beasiswa tidak memenuhi protokol.')
    alternative.research_verified_version=version.id_versi
    alternative.research_verified_by=evaluator.id_user;alternative.research_verified_at=datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.flush()
