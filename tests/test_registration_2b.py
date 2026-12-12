from test_mariadb import app, user, login, token
from app.extensions import db
from app.models import PeriodeSeleksi,Persyaratan,Alternatif,DokumenPendaftaran
from sqlalchemy import select
from io import BytesIO
import pytest


def test_registration_upload_download_verify(app,tmp_path):
    app.config['PRIVATE_UPLOAD_ROOT']=str(tmp_path)
    student=user();other=user(suffix='other');evaluator=user('penilai',suffix='eval')
    period=PeriodeSeleksi(nama_periode='Uji daftar',status='aktif')
    db.session.add(period);db.session.flush()
    syarat=Persyaratan(id_periode=period.id_periode,nama_syarat='Berkas uji',wajib=True)
    db.session.add(syarat);db.session.commit()
    c=app.test_client();login(c,student)
    path=f'/pendaftaran/periode/{period.id_periode}'
    csrf=token(c,path)
    response=c.post(path,data={'csrf_token':csrf,'fakultas':'Uji','prodi':'Uji','semester':3,'ipk':'3.50','rumpun':'','aktif':'','status_beasiswa':''})
    assert response.status_code==302
    a=db.session.scalar(select(Alternatif).where(Alternatif.id_user==student.id_user))
    assert a.aktif is None and a.rumpun is None and a.status_administrasi=='belum_diverifikasi'
    upload=f'/pendaftaran/{a.id_alternatif}/upload'
    csrf=token(c,upload)
    assert c.post(upload,data={'csrf_token':csrf,'id_syarat':syarat.id_syarat,'berkas':(BytesIO(b'<html>bad</html>'),'bad.pdf')}).status_code==200
    assert db.session.scalar(select(DokumenPendaftaran)) is None
    response=c.post(upload,data={'csrf_token':csrf,'id_syarat':syarat.id_syarat,'berkas':(BytesIO(b'%PDF-1.4\nTechnical test only\n%%EOF'),'../../private.pdf')})
    assert response.status_code==302
    document=db.session.scalar(select(DokumenPendaftaran))
    assert '/' not in document.lokasi_privat
    download=f'/pendaftaran/dokumen/{document.id_dokumen}/download'
    assert c.get(download).status_code==200
    assert c.get(download).headers['Cache-Control']=='no-store, private'
    c2=app.test_client();login(c2,other)
    assert c2.get(download).status_code==404
    assert c2.get(f'/pendaftaran/{a.id_alternatif}').status_code==404
    cv=app.test_client();login(cv,evaluator)
    verify=f'/pendaftaran/dokumen/{document.id_dokumen}/verifikasi'
    csrfv=token(cv,verify)
    assert cv.post(verify,data={'csrf_token':csrfv,'status':'tidak_valid','catatan':'Perbaiki dokumen'}).status_code==302
    assert document.status_verifikasi=='tidak_valid' and a.status_administrasi=='perlu_perbaikan'
    assert cv.post(verify,data={'csrf_token':csrfv,'status':'valid','catatan':''}).status_code==302
    assert document.status_verifikasi=='valid' and a.status_administrasi!='lolos'


def test_upload_rejects_oversize_cross_period(app,tmp_path):
    from app.services.document_service import store_document
    from werkzeug.datastructures import FileStorage
    app.config['PRIVATE_UPLOAD_ROOT']=str(tmp_path)
    p=PeriodeSeleksi(nama_periode='A',status='aktif');q=PeriodeSeleksi(nama_periode='B',status='draft')
    db.session.add_all([p,q]);db.session.flush()
    a=Alternatif(id_periode=p.id_periode,kode_alternatif='TEST-UP',sumber='pendaftaran',fakultas='Uji',prodi='Uji',semester=3,ipk=3)
    s=Persyaratan(id_periode=q.id_periode,nama_syarat='B',wajib=True)
    db.session.add_all([a,s]);db.session.flush()
    with pytest.raises(ValueError):store_document(a,s.id_syarat,FileStorage(stream=BytesIO(b'%PDF-1.4'),filename='a.pdf'))
    s2=Persyaratan(id_periode=p.id_periode,nama_syarat='A',wajib=True);db.session.add(s2);db.session.flush()
    with pytest.raises(ValueError):store_document(a,s2.id_syarat,FileStorage(stream=BytesIO(b'%PDF-'+b'x'*(5*1024*1024)),filename='a.pdf'))


def test_registration_page(app):
    c=app.test_client(); login(c,user())
    assert c.get('/pendaftaran/').status_code==200
