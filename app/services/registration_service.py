import secrets
from sqlalchemy import select
from app.extensions import db
from app.models import Alternatif,PeriodeSeleksi,VersiKonfigurasi,BobotPeriode,SkalaPenilaian,Penilaian


def active_version(period_id):
    return db.session.scalar(select(VersiKonfigurasi).where(VersiKonfigurasi.id_periode==period_id).order_by(VersiKonfigurasi.nomor_versi.desc()))


def save_profile(period,user,form,alternative=None):
    if period.status!='aktif' or period.mode!='selection':
        raise ValueError('Pendaftaran hanya tersedia pada periode aktif.')
    if db.session.scalar(select(VersiKonfigurasi.id_versi).where(VersiKonfigurasi.id_periode==period.id_periode,VersiKonfigurasi.status=='disahkan')):
        raise ValueError('Kohort periode telah dibekukan. Pendaftaran tidak dapat diubah.')
    alternative=alternative or Alternatif(id_periode=period.id_periode,id_user=user.id_user,
        kode_alternatif='A-'+secrets.token_hex(8).upper(),sumber='pendaftaran')
    for field in ['fakultas','prodi','semester','ipk']:
        setattr(alternative,field,getattr(form,field).data.strip() if field in ['fakultas','prodi'] else getattr(form,field).data)
    alternative.rumpun=form.rumpun.data or None
    alternative.aktif={'ya':True,'tidak':False}.get(form.aktif.data)
    alternative.status_beasiswa=form.status_beasiswa.data or None
    alternative.status_administrasi='belum_diverifikasi'
    db.session.add(alternative)
    db.session.commit()
    return alternative


def save_answers(alternative,version,choices,raw_answers,user):
    if alternative.id_periode!=version.id_periode or version.status!='draft' or version.id_versi!=active_version(alternative.id_periode).id_versi:
        raise ValueError('Versi penilaian tidak sesuai atau sudah dikunci.')
    weights=db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi==version.id_versi)).all()
    if not weights or set(choices)!=set(w.id_bobot for w in weights):
        raise ValueError('Jawaban wajib lengkap untuk seluruh kriteria aktif.')
    if db.session.scalar(select(VersiKonfigurasi.id_versi).where(VersiKonfigurasi.id_periode==alternative.id_periode,VersiKonfigurasi.status=='disahkan')):
        raise ValueError('Kohort periode telah dibekukan.')
    selected=[]
    for weight in weights:
        scale=db.session.get(SkalaPenilaian,choices[weight.id_bobot])
        answer=raw_answers.get(weight.id_bobot,'').strip()
        if not scale or scale.id_bobot!=weight.id_bobot or not answer or len(answer)>2000:
            raise ValueError('Pilihan skala atau jawaban tidak valid.')
        selected.append(Penilaian(id_alternatif=alternative.id_alternatif,id_skala=scale.id_skala,
            id_user=user.id_user,jawaban_asli=answer))
    db.session.add_all(selected)
    alternative.status_administrasi='belum_diverifikasi'
    db.session.commit()
