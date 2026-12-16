"""Penilai workflows. Services flush; callers own transaction boundaries."""
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from app.extensions import db
from app.models import (Alternatif, PeriodeSeleksi, VersiKonfigurasi, BobotPeriode,
    SkalaPenilaian, Penilaian, DokumenPendaftaran, HasilWP, DetailProsesWP)


def integer(value, label):
    try:
        if not str(value).isdigit() or int(value) < 1:
            raise ValueError()
        return int(value)
    except (ValueError, TypeError):
        raise ValueError(f'{label} harus berupa bilangan bulat positif.')


def profile_values(data):
    values={}
    for field,limit in [('kode_alternatif',30),('fakultas',100),('prodi',100)]:
        value=data.get(field,'').strip()
        if not value or len(value)>limit:
            raise ValueError(f'{field} wajib diisi, maksimal {limit} karakter.')
        values[field]=value
    values['semester']=integer(data.get('semester'), 'Semester')
    try:
        ipk=Decimal(data.get('ipk',''))
        if not ipk.is_finite() or not 0<=ipk<=4 or ipk!=ipk.quantize(Decimal('.01')):
            raise InvalidOperation()
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('IPK harus 0 sampai 4 dengan maksimal dua desimal.')
    values['ipk']=ipk
    for field,choices in [('sumber',('survei','pendaftaran')),('rumpun',('','saintek','soshum')),
                          ('aktif',('','1','0')),('status_beasiswa',('','belum','pernah','sedang'))]:
        value=data.get(field,'')
        if value not in choices:
            raise ValueError(f'Pilihan {field} tidak valid.')
        values[field]=({'':None,'1':True,'0':False}[value] if field=='aktif' else value or None)
    return values


def has_process_history(alternative):
    return (db.session.scalar(select(HasilWP.id_hasil).where(HasilWP.id_alternatif==alternative.id_alternatif).limit(1)) is not None
        or db.session.scalar(select(DetailProsesWP.id_detail).join(Penilaian).where(Penilaian.id_alternatif==alternative.id_alternatif).limit(1)) is not None)


def assert_period_mutable(period_id):
    period=db.session.get(PeriodeSeleksi,period_id)
    if not period or period.status=='ditutup' or db.session.scalar(select(VersiKonfigurasi.id_versi).where(
            VersiKonfigurasi.id_periode==period_id,VersiKonfigurasi.status=='disahkan').limit(1)):
        raise ValueError('Periode ditutup atau kohort telah dibekukan; perubahan alternatif tidak diizinkan.')


def save_profile(data, alternative=None):
    if alternative is not None and alternative.research_source_key:
        raise ValueError('Profil survei penelitian terkunci; revisi sumber harus ditinjau sebagai konflik, bukan ditimpa.')
    values=profile_values(data)
    period_id=integer(data.get('id_periode'),'Periode')
    assert_period_mutable(period_id)
    if db.session.get(PeriodeSeleksi,period_id) is None:
        raise ValueError('Periode tidak ditemukan.')
    if alternative is not None:
        if alternative.id_periode!=period_id:
            raise ValueError('Periode alternatif tidak dapat dipindahkan.')
        if has_process_history(alternative):
            raise ValueError('Profil terkunci karena sudah digunakan dalam riwayat proses WP.')
    duplicate=db.session.scalar(select(Alternatif).where(Alternatif.id_periode==period_id,
        Alternatif.kode_alternatif==values['kode_alternatif']))
    if duplicate is not None and duplicate is not alternative:
        raise ValueError('Kode alternatif sudah digunakan dalam periode ini.')
    if alternative is None:
        alternative=Alternatif(id_periode=period_id,status_administrasi='belum_diverifikasi')
        db.session.add(alternative)
    for key,value in values.items():
        setattr(alternative,key,value)
    alternative.status_administrasi='belum_diverifikasi'
    db.session.flush()
    return alternative


def delete_alternative(alternative):
    assert_period_mutable(alternative.id_periode)
    for model,pk in [(Penilaian,Penilaian.id_nilai),(DokumenPendaftaran,DokumenPendaftaran.id_dokumen),(HasilWP,HasilWP.id_hasil)]:
        if db.session.scalar(select(pk).where(model.id_alternatif==alternative.id_alternatif).limit(1)) is not None:
            raise ValueError('Alternatif memiliki riwayat atau dokumen dan tidak dapat dihapus.')
    db.session.delete(alternative)
    db.session.flush()


def current_version(alternative):
    return db.session.scalar(select(VersiKonfigurasi).where(
        VersiKonfigurasi.id_periode==alternative.id_periode).order_by(VersiKonfigurasi.nomor_versi.desc()).limit(1))


def scoring_weights(version):
    if version is None:
        return []
    return db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi==version.id_versi).order_by(BobotPeriode.id_kriteria)).all()


def record_scores(alternative, data, evaluator):
    if evaluator.role not in ('admin', 'penilai') or not evaluator.is_active:
        raise ValueError('Admin atau Penilai aktif diperlukan.')
    assert_period_mutable(alternative.id_periode)
    version=current_version(alternative)
    if version is None or integer(data.get('id_versi'),'Versi')!=version.id_versi:
        raise ValueError('Pilih versi konfigurasi terkini dalam periode alternatif.')
    weights=scoring_weights(version)
    expected={f'skala_{w.id_kriteria}' for w in weights}
    answers={f'jawaban_{w.id_kriteria}' for w in weights}
    actual={key for key in data if key.startswith('skala_') or key.startswith('jawaban_')}
    if not weights or actual!=expected|answers:
        raise ValueError('Setiap kriteria aktif wajib memiliki tepat satu skala dan jawaban asli.')
    rows=[]
    for weight in weights:
        scale_key=f'skala_{weight.id_kriteria}'
        answer_key=f'jawaban_{weight.id_kriteria}'
        if hasattr(data,'getlist') and any(len(data.getlist(key))!=1 for key in [scale_key,answer_key]):
            raise ValueError('Skala atau jawaban ganda tidak diizinkan.')
        scale=db.session.get(SkalaPenilaian,integer(data.get(scale_key),'Skala'))
        answer=data.get(answer_key)
        if scale is None or scale.id_bobot!=weight.id_bobot:
            raise ValueError('Skala tidak sesuai kriteria atau versi terpilih.')
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError('Jawaban asli wajib diisi; tidak boleh dibuat otomatis.')
        rows.append(Penilaian(id_alternatif=alternative.id_alternatif,id_skala=scale.id_skala,
            id_user=evaluator.id_user,jawaban_asli=answer,is_staff_review=True))
    alternative.research_verified_version=None
    alternative.research_verified_by=None;alternative.research_verified_at=None
    db.session.add_all(rows);db.session.flush()
    return rows


def review_administration(alternative,data):
    from app.models import Persyaratan
    assert_period_mutable(alternative.id_periode)
    status=data.get('status_administrasi')
    if status not in ('belum_diverifikasi','perlu_perbaikan','lolos','tidak_lolos'):
        raise ValueError('Pilih keputusan administrasi secara eksplisit.')
    documents=db.session.scalars(select(DokumenPendaftaran).where(DokumenPendaftaran.id_alternatif==alternative.id_alternatif).order_by(DokumenPendaftaran.id_dokumen)).all()
    allowed={f'dokumen_{d.id_dokumen}' for d in documents}|{f'catatan_{d.id_dokumen}' for d in documents}
    if any((key.startswith('dokumen_') or key.startswith('catatan_')) and key not in allowed for key in data):
        raise ValueError('Dokumen bukan milik alternatif ini.')
    updates=[]
    for document in documents:
        key=f'dokumen_{document.id_dokumen}'
        value=data.get(key)
        if value not in ('belum_diverifikasi','valid','tidak_valid'):
            raise ValueError('Setiap dokumen harus ditinjau.')
        if hasattr(data,'getlist') and len(data.getlist(key))!=1:
            raise ValueError('Status dokumen ganda tidak diizinkan.')
        updates.append((document,value,data.get(f'catatan_{document.id_dokumen}','')))
    if any(value=='tidak_valid' and not note.strip() for d,value,note in updates):
        raise ValueError('Catatan perbaikan wajib saat menolak dokumen.')
    if status=='lolos':
        if alternative.aktif is not True or alternative.rumpun is None or alternative.status_beasiswa not in {'belum','pernah'}:
            raise ValueError('Status aktif, rumpun ilmu dan beasiswa harus terverifikasi sebelum lolos.')
        version=current_version(alternative)
        if version is None or not 3<=alternative.semester<=7:
            raise ValueError('Konfigurasi atau semester tidak memenuhi persyaratan rancangan.')
        threshold=version.ipk_saintek if alternative.rumpun=='saintek' else version.ipk_soshum
        if alternative.ipk<threshold:
            raise ValueError('IPK tidak memenuhi persyaratan versi.')
        required=set(db.session.scalars(select(Persyaratan.id_syarat).where(
            Persyaratan.id_periode==alternative.id_periode,Persyaratan.wajib.is_(True))).all())
        latest={d.id_syarat:(value,note) for d,value,note in updates}
        valid={key for key,(value,note) in latest.items() if value=='valid'}
        if not required.issubset(valid) or any(value!='valid' for value,note in latest.values()):
            raise ValueError('Keputusan lolos memerlukan dokumen wajib valid dan tidak ada dokumen belum valid.')
    for document,value,note in updates:
        document.status_verifikasi=value;document.catatan=note
    alternative.status_administrasi=status
    db.session.flush()
