import pytest
from sqlalchemy import select, func
from test_mariadb import app, user, login, token
from app.extensions import db
from app.models import (Alternatif, PeriodeSeleksi, VersiKonfigurasi, Kriteria,
    BobotPeriode, SkalaPenilaian, Penilaian, DokumenPendaftaran, Persyaratan,
    ProsesWP, HasilWP, DetailProsesWP)

BASE='/penilai/alternatif'

@pytest.fixture
def site(app):
    from app.blueprints.evaluation import bp
    if 'evaluation' not in app.blueprints:
        app.register_blueprint(bp)
    p=PeriodeSeleksi(nama_periode='Evaluasi rollback',status='aktif')
    db.session.add(p); db.session.commit()
    u=user('penilai'); c=app.test_client(); login(c,u)
    return c,p,u


def profile(p, **changes):
    data=dict(id_periode=str(p.id_periode), kode_alternatif='EVAL-TEST', sumber='survei',
              fakultas='Sains',prodi='Informatika',semester='3',ipk='3.25',
              rumpun='',aktif='',status_beasiswa='')
    data.update(changes)
    return data


def create(c,p):
    data=profile(p);data['csrf_token']=token(c,BASE+'/baru')
    response=c.post(BASE+'/baru',data=data)
    assert response.status_code==302,response.text
    return db.session.scalar(select(Alternatif).where(Alternatif.id_periode==p.id_periode))


def test_profile_validation_unknown_and_crud(site):
    c,p,u=site
    csrf=token(c,BASE+'/baru')
    for changes in [dict(ipk='NaN'),dict(ipk='4.01'),dict(semester='0'),dict(aktif='maybe'),dict(rumpun='lain'),dict(kode_alternatif='')]:
        assert c.post(BASE+'/baru',data={**profile(p,**changes),'csrf_token':csrf}).status_code==400
    a=create(c,p)
    assert a.aktif is None and a.rumpun is None
    assert a.status_administrasi=='belum_diverifikasi'
    assert c.get(BASE+'/?q=EVAL-TEST').status_code==200
    path=f'{BASE}/{a.id_alternatif}'
    assert 'EVAL-TEST' in c.get(path).text
    assert c.post(path+'/edit',data={**profile(p,prodi='Baru'),'csrf_token':token(c,path+'/edit')}).status_code==302
    assert a.prodi=='Baru'
    assert c.post(path+'/hapus',data={'csrf_token':token(c,path)}).status_code==302
    assert db.session.get(Alternatif,a.id_alternatif) is None


def configuration(p,number=1):
    v=VersiKonfigurasi(id_periode=p.id_periode,nomor_versi=number,ipk_saintek=2.75,ipk_soshum=3,status='draft')
    db.session.add(v);db.session.flush()
    k=Kriteria(kode=f'EV{v.id_versi}',nama='Kriteria uji',jenis='benefit')
    db.session.add(k);db.session.flush()
    b=BobotPeriode(id_versi=v.id_versi,id_kriteria=k.id_kriteria,bobot=100)
    db.session.add(b);db.session.flush()
    s=SkalaPenilaian(id_bobot=b.id_bobot,deskripsi='Jawaban uji',skor=3)
    db.session.add(s);db.session.commit()
    return v,k,s


def test_scoring_revision_and_reject_mismatch(site):
    c,p,u=site;a=create(c,p)
    old,k0,s0=configuration(p)
    v,k,s=configuration(p,2)
    p2=PeriodeSeleksi(nama_periode='Periode lain',status='draft');db.session.add(p2);db.session.flush()
    v2,k2,s2=configuration(p2)
    path=f'{BASE}/{a.id_alternatif}/penilaian'
    csrf=token(c,path)
    data={'csrf_token':csrf,'id_versi':str(v.id_versi),f'skala_{k.id_kriteria}':str(s.id_skala),f'jawaban_{k.id_kriteria}':'  Jawaban asli <b>survei</b>  '}
    for changes in [{'id_versi':v2.id_versi},{'id_versi':old.id_versi},{f'skala_{k.id_kriteria}':s2.id_skala},{f'skala_{k.id_kriteria}':s0.id_skala},{f'skala_{k.id_kriteria}':''},{f'jawaban_{k.id_kriteria}':''},{f'skala_{k2.id_kriteria}':s2.id_skala}]:
        assert c.post(path,data={**data,**changes}).status_code==400
    assert db.session.scalar(select(func.count()).select_from(Penilaian))==0
    for response in ['  Jawaban asli <b>survei</b>  ','Revisi kedua']:
        data[f'jawaban_{k.id_kriteria}']=response
        assert c.post(path,data=data).status_code==302
    rows=db.session.scalars(select(Penilaian).where(Penilaian.id_alternatif==a.id_alternatif).order_by(Penilaian.id_nilai)).all()
    assert [r.jawaban_asli for r in rows]==['  Jawaban asli <b>survei</b>  ','Revisi kedua']
    assert all(r.id_user==u.id_user and r.id_skala==s.id_skala for r in rows)
    assert c.post(f'{BASE}/{a.id_alternatif}/hapus',data={'csrf_token':csrf}).status_code==302
    assert db.session.get(Alternatif,a.id_alternatif) is not None
    assert '&lt;b&gt;survei&lt;/b&gt;' in c.get(f'{BASE}/{a.id_alternatif}').text
    process=ProsesWP(id_versi=v.id_versi,id_user=u.id_user)
    db.session.add(process);db.session.flush()
    db.session.add(DetailProsesWP(id_proses=process.id_proses,id_nilai=rows[0].id_nilai))
    db.session.commit()
    edit=f'{BASE}/{a.id_alternatif}/edit'
    assert c.post(edit,data={**profile(p,prodi='Ditolak'),'csrf_token':token(c,edit)}).status_code==400
    assert a.prodi=='Informatika'
    second=Alternatif(id_periode=p.id_periode,kode_alternatif='HISTORY-RESULT',sumber='survei',fakultas='Uji',prodi='Uji',semester=3,ipk=3)
    db.session.add(second);db.session.flush()
    db.session.add(HasilWP(id_proses=process.id_proses,id_alternatif=second.id_alternatif,vektor_s=1,vektor_v=1,ranking=1,label=1))
    db.session.commit()
    edit=f'{BASE}/{second.id_alternatif}/edit'
    assert c.post(edit,data={**profile(p,kode_alternatif='HISTORY-RESULT'),'csrf_token':token(c,edit)}).status_code==400
    assert c.post(f'{BASE}/{second.id_alternatif}/hapus',data={'csrf_token':csrf}).status_code==302
    assert db.session.get(Alternatif,second.id_alternatif) is not None


@pytest.mark.parametrize('role',['admin','mahasiswa','pimpinan'])
def test_role_restriction(site,role):
    c,p,u=site;a=create(c,p)
    other=user(role,suffix='role-'+role)
    c=c.application.test_client();login(c,other)
    for suffix in ['/', '/baru',f'/{a.id_alternatif}',f'/{a.id_alternatif}/edit',f'/{a.id_alternatif}/administrasi',f'/{a.id_alternatif}/penilaian']:
        assert c.get(BASE+suffix).status_code==403
    csrf=token(c,'/'+role+'/')
    for suffix in ['/baru',f'/{a.id_alternatif}/edit',f'/{a.id_alternatif}/administrasi',f'/{a.id_alternatif}/penilaian',f'/{a.id_alternatif}/hapus']:
        assert c.post(BASE+suffix,data={'csrf_token':csrf}).status_code==403


def test_csrf_and_filters_pagination(site):
    c,p,u=site
    from flask import g
    g.pop('csrf_valid',None)
    assert c.post(BASE+'/baru',data=profile(p)).status_code==400
    a=create(c,p)
    for index in range(21):
        db.session.add(Alternatif(id_periode=p.id_periode,kode_alternatif=f'PAG-{index:02}',sumber='survei',fakultas='Uji',prodi='Uji',semester=3,ipk=3))
    db.session.commit()
    page=c.get(BASE+'/?id_periode='+str(p.id_periode)).text
    assert '22 alternatif' in page and 'EVAL-TEST' not in page
    assert 'EVAL-TEST' in c.get(BASE+'/?id_periode='+str(p.id_periode)+'&page=2').text
    assert 'EVAL-TEST' in c.get(BASE+'/?q=EVAL-TEST').text
    assert 'EVAL-TEST' not in c.get(BASE+'/?status_administrasi=lolos').text
    assert 'EVAL-TEST' not in c.get(BASE+'/?sumber=pendaftaran').text
    assert c.post(BASE+'/baru',data={**profile(p),'csrf_token':token(c,BASE+'/baru')}).status_code==400


def test_explicit_administration_review(site):
    c,p,u=site;a=create(c,p)
    requirement=Persyaratan(id_periode=p.id_periode,nama_syarat='Bukti',wajib=True)
    db.session.add(requirement);db.session.flush()
    d=DokumenPendaftaran(id_alternatif=a.id_alternatif,id_syarat=requirement.id_syarat,lokasi_privat='private-test.pdf')
    db.session.add(d);db.session.commit()
    path=f'{BASE}/{a.id_alternatif}/administrasi'
    csrf=token(c,path)
    data={'csrf_token':csrf,f'dokumen_{d.id_dokumen}':'valid',f'catatan_{d.id_dokumen}':'Sudah diperiksa'}
    assert c.post(path,data=data).status_code==400
    assert a.status_administrasi=='belum_diverifikasi'
    data['status_administrasi']='lolos'
    # Unknown administrative attributes must not be treated as eligible.
    assert c.post(path,data=data).status_code==400
    configuration(p)
    a.aktif=True;a.rumpun='saintek';a.status_beasiswa='belum'
    db.session.commit()
    assert c.post(path,data=data).status_code==302
    assert a.status_administrasi=='lolos' and d.status_verifikasi=='valid'
    data[f'dokumen_{d.id_dokumen}']='tidak_valid'
    assert c.post(path,data=data).status_code==400
    assert d.status_verifikasi=='valid'
    data['status_administrasi']='perlu_perbaikan'
    assert c.post(path,data=data).status_code==302
    assert a.status_administrasi=='perlu_perbaikan'
    assert c.post(f'{BASE}/{a.id_alternatif}/hapus',data={'csrf_token':csrf}).status_code==302
    assert db.session.get(Alternatif,a.id_alternatif) is not None
