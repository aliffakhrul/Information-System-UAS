import re
import pytest
from sqlalchemy import select, inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from app import create_app
from app.extensions import db
from app.models import User, PeriodeSeleksi, Alternatif, Persyaratan
from scripts.verify_backend import test_url as database_url

@pytest.fixture
def app():
    app=create_app('testing',{'SQLALCHEMY_DATABASE_URI':database_url()})
    with app.app_context():
        engine=db.engine
        connection=engine.connect()
        assert connection.scalar(text('SELECT DATABASE()'))=='beaselect_test_db'
        connection.rollback()
        transaction=connection.begin()
        db.session.remove()
        db.engines[None]=connection
        db.session.configure(join_transaction_mode='create_savepoint')
        from app.blueprints.auth import _attempts
        _attempts.clear()
        yield app
        db.session.remove()
        transaction.rollback()
        db.engines[None]=engine
        connection.close()

def token(c,path):
    # The fixture holds one app context for transaction isolation; real requests
    # have separate g objects. Do not reuse Flask-WTF's request-local token cache.
    from flask import g
    g.pop('csrf_token', None)
    g.pop('csrf_valid', None)
    g.pop('_login_user', None)
    response=c.get(path)
    assert response.status_code==200
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"',response.text).group(1)

def user(role='mahasiswa',suffix='one',active=True):
    u=User(nama='Akun uji rollback',email=suffix+'@test.invalid',password_hash=generate_password_hash('Password-test-123'),role=role,is_active=active)
    db.session.add(u);db.session.commit()
    return u

def login(c,u,password='Password-test-123'):
    return c.post('/auth/login',data={'csrf_token':token(c,'/auth/login'),'email':u.email,'password':password})

def test_register_login_logout(app):
    c=app.test_client()
    data={'csrf_token':token(c,'/auth/register'),'nama':'Uji rollback','email':'new@test.invalid','password':'Password-test-123','confirmation':'Password-test-123'}
    assert c.post('/auth/register',data=data).status_code==302
    u=db.session.scalar(select(User).where(User.email==data['email']))
    assert u.role=='mahasiswa' and u.password_hash!=data['password']
    assert check_password_hash(u.password_hash,data['password'])
    assert 'sudah terdaftar' in c.post('/auth/register',data=data).text
    data.update(email='inject@test.invalid',role='admin')
    assert c.post('/auth/register',data=data).status_code==400
    assert login(c,u).location.endswith('/mahasiswa/')
    assert c.get('/mahasiswa/').status_code==200
    assert c.post('/auth/logout',data={'csrf_token':token(c,'/mahasiswa/')}).status_code==302
    assert c.get('/mahasiswa/').status_code==302

@pytest.mark.parametrize('role',['admin','penilai','pimpinan','mahasiswa'])
def test_roles(app,role):
    u=user(role);c=app.test_client();assert login(c,u).status_code==302
    for other in ['admin','penilai','pimpinan','mahasiswa']:
        assert c.get('/'+other+'/').status_code==(200 if other==role else 403)

def test_failed_login_inactive_throttle_csrf(app):
    u=user(active=False);c=app.test_client()
    assert c.post('/auth/login',data={'email':u.email,'password':'anything'}).status_code==400
    for i in range(5):
        response=login(c,u,'wrong' if i else 'Password-test-123')
        assert response.status_code==200 and 'akun tidak aktif' in response.text
    assert login(c,u).status_code==429
    assert c.get('/mahasiswa/').status_code==302

def test_ownership(app):
    one,two=user(),user(suffix='two')
    p=PeriodeSeleksi(nama_periode='Uji rollback',status='draft');db.session.add(p);db.session.flush()
    a=Alternatif(id_periode=p.id_periode,id_user=two.id_user,kode_alternatif='ONLY-TEST',sumber='pendaftaran',fakultas='Uji',prodi='Uji',semester=3,ipk=3.5,status_administrasi='belum_diverifikasi')
    db.session.add(a);db.session.commit()
    c=app.test_client();login(c,one)
    assert c.get(f'/mahasiswa/pendaftaran/{a.id_alternatif}').status_code==404
    assert 'ONLY-TEST' not in c.get('/mahasiswa/pendaftaran').text

def test_seed_constraints(app):
    from app.services.configuration_service import create_initial_configuration
    from app.models import BobotPeriode,SkalaPenilaian,VersiKonfigurasi
    p=PeriodeSeleksi(nama_periode='Draft uji',status='draft');db.session.add(p);db.session.flush()
    v=create_initial_configuration(p)
    assert create_initial_configuration(p).id_versi==v.id_versi
    assert v.kuota is None and v.persentase_kuota==40 and v.ipk_soshum==3
    assert sorted(float(w.bobot) for w in db.session.scalars(select(BobotPeriode)))==[15,15,20,20,30]
    assert len(db.session.scalars(select(SkalaPenilaian)).all())==25
    db.session.commit()
    with pytest.raises(IntegrityError):
        with db.session.begin_nested():
            db.session.add(Persyaratan(id_periode=999999999,nama_syarat='Bad FK',wajib=True));db.session.flush()
    with pytest.raises(IntegrityError):
        with db.session.begin_nested():
            db.session.add(VersiKonfigurasi(id_periode=p.id_periode,nomor_versi=1,kuota=None,ipk_saintek=2.75,ipk_soshum=3,status='draft',persentase_kuota=40,kebijakan_seri='test'));db.session.flush()

def test_cross_period_document_rejected(app):
    from app.models import DokumenPendaftaran
    p=PeriodeSeleksi(nama_periode='One',status='draft')
    q=PeriodeSeleksi(nama_periode='Two',status='draft')
    db.session.add_all([p,q]);db.session.flush()
    a=Alternatif(id_periode=p.id_periode,kode_alternatif='TEST-X',sumber='survei',fakultas='Uji',prodi='Uji',semester=3,ipk=3,status_administrasi='belum_diverifikasi')
    s=Persyaratan(id_periode=q.id_periode,nama_syarat='Uji',wajib=True)
    db.session.add_all([a,s]);db.session.flush()
    with pytest.raises(ValueError):
        with db.session.begin_nested():
            db.session.add(DokumenPendaftaran(id_alternatif=a.id_alternatif,id_syarat=s.id_syarat,lokasi_privat='test',status_verifikasi='belum_diverifikasi'))
            db.session.flush()


def test_historical_process_reference_immutable(app):
    from app.models import ProsesWP
    from app.services.configuration_service import create_initial_configuration
    p=PeriodeSeleksi(nama_periode='History test',status='draft')
    db.session.add(p);db.session.flush()
    v=create_initial_configuration(p)
    u=user('penilai')
    process=ProsesWP(id_versi=v.id_versi,id_user=u.id_user)
    db.session.add(process);db.session.commit()
    with pytest.raises(ValueError):
        with db.session.begin_nested():
            db.session.delete(process)
            db.session.flush()


def test_configuration_page_and_admin_cli(app):
    u=user('admin');c=app.test_client();login(c,u)
    p=PeriodeSeleksi(nama_periode='Draft UI',status='draft')
    db.session.add(p);db.session.commit()
    path=f'/admin/periode/{p.id_periode}/konfigurasi'
    csrf=token(c,path)
    assert c.post(path,data={'csrf_token':csrf}).status_code==302
    response=c.get(path)
    assert response.status_code==200 and 'C1' in response.text and 'C5' in response.text
    runner=app.test_cli_runner()
    result=runner.invoke(args=['create-admin','--email','admin-cli@test.invalid','--nama','Admin CLI'],input='Password-cli-test\nPassword-cli-test\n')
    assert result.exit_code==0, result.output
    assert 'Password-cli-test' not in result.output
    created=db.session.scalar(select(User).where(User.email=='admin-cli@test.invalid'))
    assert created.role=='admin' and check_password_hash(created.password_hash,'Password-cli-test')


def test_period_workflow(app):
    u=user('admin');c=app.test_client();login(c,u)
    csrf=token(c,'/admin/periode')
    assert c.post('/admin/periode',data={'csrf_token':csrf,'nama_periode':'Uji periode','status':'draft'}).status_code==302
    p=db.session.scalar(select(PeriodeSeleksi))
    for status in ['aktif','ditutup']:
        assert c.post(f'/admin/periode/{p.id_periode}/edit',data={'csrf_token':csrf,'nama_periode':'Uji periode','status':status}).status_code==302
        assert p.status==status
