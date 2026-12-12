from app import create_app
from test_mariadb import app,user,login,token
from app.extensions import db
from app.models import PeriodeSeleksi,VersiKonfigurasi,Alternatif
from sqlalchemy import select
import pytest


def test_development_rejects_nonlocal():
    application=create_app('development')
    assert application.test_client().get('/',environ_overrides={'REMOTE_ADDR':'192.0.2.1'}).status_code==403
    assert application.test_client().get('/',environ_overrides={'REMOTE_ADDR':'127.0.0.1'}).status_code==200


def test_frozen_cohort_cannot_be_edited(app):
    from app.services.assessment_service import save_profile,review_administration,delete_alternative
    p=PeriodeSeleksi(nama_periode='Frozen test',status='aktif');db.session.add(p);db.session.flush()
    v=VersiKonfigurasi(id_periode=p.id_periode,nomor_versi=1,kuota=0,status='disahkan',ipk_saintek=2.75,ipk_soshum=3)
    a=Alternatif(id_periode=p.id_periode,kode_alternatif='FREEZE-TEST',fakultas='Uji',prodi='Uji',semester=3,ipk=3,sumber='survei')
    db.session.add_all([v,a]);db.session.commit()
    with pytest.raises(ValueError):delete_alternative(a)
    with pytest.raises(ValueError):review_administration(a,{'status_administrasi':'lolos'})


def test_unknown_administrative_data_cannot_pass(app):
    from app.services.assessment_service import review_administration
    p=PeriodeSeleksi(nama_periode='Unknown test',status='aktif');db.session.add(p);db.session.flush()
    a=Alternatif(id_periode=p.id_periode,kode_alternatif='UNKNOWN-TEST',fakultas='Uji',prodi='Uji',semester=3,ipk=3,sumber='survei')
    db.session.add(a);db.session.flush()
    with pytest.raises(ValueError):review_administration(a,{'status_administrasi':'lolos'})
