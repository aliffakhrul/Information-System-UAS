"""MariaDB-only configuration workflow; outer fixture rolls back every write."""
import pytest
from sqlalchemy import select
from test_mariadb import app, user, token, login
from app.extensions import db
from app.models import (Kriteria, PeriodeSeleksi, VersiKonfigurasi, BobotPeriode,
                        SkalaPenilaian, Alternatif, ProsesWP)


@pytest.fixture
def client(app):
    if 'configuration' not in app.blueprints:
        from app.blueprints.configuration import bp
        app.register_blueprint(bp)
    c = app.test_client()
    login(c, user('admin'))
    return c


def post(c, path, **data):
    data['csrf_token'] = token(c, '/admin/config/')
    return c.post(path, data=data)


def test_criteria_crud_and_validation(client):
    c = client
    root = '/admin/config/criteria'
    assert post(c, root + '/new', kode='CX', nama='Dinamis', jenis='cost').status_code == 302
    row = db.session.scalar(select(Kriteria).where(Kriteria.kode == 'CX'))
    assert row and row.jenis == 'cost'
    assert post(c, root + '/new', kode='CX', nama='Duplikat', jenis='benefit').status_code == 409
    assert post(c, root + '/new', kode='CY', nama='Salah', jenis='invalid').status_code == 400
    assert post(c, f'{root}/{row.id_kriteria}/edit', kode='CX', nama='Baru', jenis='benefit').status_code == 302
    db.session.expire_all()
    assert db.session.get(Kriteria, row.id_kriteria).nama == 'Baru'
    assert post(c, f'{root}/{row.id_kriteria}/delete').status_code == 302
    assert db.session.get(Kriteria, row.id_kriteria) is None
    assert c.post(root + '/new', data={'kode': 'BAD'}).status_code == 400


def seeded():
    from app.services.configuration_service import create_initial_configuration
    p = PeriodeSeleksi(nama_periode='Configuration rollback', status='draft')
    db.session.add(p)
    db.session.flush()
    v = create_initial_configuration(p)
    db.session.commit()
    return v


def test_clone_edit_and_approval(client):
    c = client
    v = seeded()
    base = f'/admin/config/versions/{v.id_versi}'
    assert c.get(base).status_code == 200
    for page in [base + '/edit', base + '/weights/new', '/admin/config/criteria/new']:
        assert c.get(page).status_code == 200
    original_weight = v.bobot_periode[0]
    for page in [base + f'/weights/{original_weight.id_bobot}/edit', base + f'/weights/{original_weight.id_bobot}/scales/new', base + f'/weights/{original_weight.id_bobot}/scales/{original_weight.skala_penilaian[0].id_skala}/edit']:
        assert c.get(page).status_code == 200
    assert post(c, base + '/clone').status_code == 302
    clone = db.session.scalar(select(VersiKonfigurasi).where(VersiKonfigurasi.id_periode == v.id_periode, VersiKonfigurasi.nomor_versi == 2))
    assert clone.status == 'draft' and clone.kuota is None
    assert len(clone.bobot_periode) == 5
    assert sum(len(w.skala_penilaian) for w in clone.bobot_periode) == 25
    weight = clone.bobot_periode[0]
    path = f'/admin/config/versions/{clone.id_versi}'
    assert post(c, path + '/edit', ipk_saintek='2.8', ipk_soshum='3', persentase_kuota='40', kebijakan_seri='kode_alternatif ASC').status_code == 302
    assert post(c, path + f'/weights/{weight.id_bobot}/edit', id_kriteria=weight.id_kriteria, bobot='25').status_code == 302
    assert post(c, base + f'/weights/{weight.id_bobot}/edit', id_kriteria=weight.id_kriteria, bobot='22').status_code == 404
    assert post(c, path + '/approve').status_code == 409  # no eligible cohort
    for n in range(6):
        db.session.add(Alternatif(id_periode=v.id_periode, kode_alternatif=f'TEST-{n}', sumber='survei', fakultas='Uji', prodi='Uji', semester=3, ipk=3, status_administrasi='lolos' if n < 5 else 'belum_diverifikasi'))
    db.session.commit()
    assert post(c, path + '/approve').status_code == 302
    db.session.expire_all()
    assert clone.status == 'disahkan' and clone.kuota == 2
    assert post(c, path + '/edit', ipk_saintek='2.5').status_code == 409
    assert post(c, path + f'/weights/{weight.id_bobot}/delete').status_code == 409
    assert post(c, path + '/clone').status_code == 302
    assert v.bobot_periode[0].bobot != 25


def test_weight_scale_crud_validation_and_ownership(client):
    c = client
    v = seeded()
    base = f'/admin/config/versions/{v.id_versi}'
    assert post(c, '/admin/config/criteria/new', kode='CX', nama='Extra', jenis='benefit').status_code == 302
    criterion = db.session.scalar(select(Kriteria).where(Kriteria.kode == 'CX'))
    assert post(c, base + '/weights/new', id_kriteria=criterion.id_kriteria, bobot='0').status_code == 400
    assert post(c, base + '/weights/new', id_kriteria=criterion.id_kriteria, bobot='10').status_code == 302
    w = db.session.scalar(select(BobotPeriode).where(BobotPeriode.id_versi == v.id_versi, BobotPeriode.id_kriteria == criterion.id_kriteria))
    path = base + f'/weights/{w.id_bobot}'
    assert post(c, f'/admin/config/criteria/{criterion.id_kriteria}/edit', kode='CX', nama='Changed', jenis='cost').status_code == 409
    for score in range(1, 6):
        assert post(c, path + '/scales/new', skor=score, deskripsi=f'Level {score}', batas_bawah='', batas_atas='').status_code == 302
    s = w.skala_penilaian[0]
    assert post(c, path + '/scales/new', skor=6, deskripsi='Bad').status_code == 400
    other = v.bobot_periode[0]
    assert post(c, base + f'/weights/{other.id_bobot}/scales/{s.id_skala}/delete').status_code == 404
    assert post(c, path + f'/scales/{s.id_skala}/edit', skor=s.skor, deskripsi='Updated', batas_bawah='10', batas_atas='2').status_code == 400
    assert post(c, path + f'/scales/{s.id_skala}/edit', skor=s.skor, deskripsi='Updated', batas_bawah='', batas_atas='').status_code == 302
    assert post(c, path + '/delete').status_code == 409  # FK-safe: remove scales explicitly
    assert post(c, path + f'/scales/{s.id_skala}/delete').status_code == 302
    for row in list(w.skala_penilaian):
        if row.id_skala != s.id_skala:
            assert post(c, path + f'/scales/{row.id_skala}/delete').status_code == 302
    assert post(c, path + '/delete').status_code == 302
    assert post(c, base + '/approve').status_code == 409


def test_numeric_rejection_used_immutability_and_access(client, app):
    c = client
    v = seeded()
    base = f'/admin/config/versions/{v.id_versi}'
    weight = v.bobot_periode[0]
    for value in ['NaN', 'Infinity', '-1', '9999999999999999999999999', 'broken']:
        assert post(c, base + f'/weights/{weight.id_bobot}/edit', id_kriteria=weight.id_kriteria, bobot=value).status_code == 400
    process = ProsesWP(id_versi=v.id_versi, id_user=user('penilai', suffix='used').id_user)
    db.session.add(process)
    db.session.commit()
    assert post(c, base + '/approve').status_code == 409
    assert post(c, base + '/edit').status_code == 409
    assert post(c, base + '/clone').status_code == 302
    from flask import g
    anon = app.test_client()
    g.pop('_login_user', None)  # shared fixture app context caches Flask-Login
    assert anon.get('/admin/config/').status_code == 302
    login(anon, user('mahasiswa', suffix='denied'))
    g.pop('_login_user', None)
    assert anon.get('/admin/config/').status_code == 403


def test_approval_rejects_overlapping_and_incomplete_scales(client):
    c = client
    v = seeded()
    base = f'/admin/config/versions/{v.id_versi}'
    db.session.add(Alternatif(id_periode=v.id_periode, kode_alternatif='TEST-ELIGIBLE', sumber='survei', fakultas='Uji', prodi='Uji', semester=3, ipk=3, status_administrasi='lolos'))
    db.session.commit()
    weight = next(w for w in v.bobot_periode if w.kriteria.kode == 'C1')
    scale = next(s for s in weight.skala_penilaian if s.skor == 2)
    path = base + f'/weights/{weight.id_bobot}/scales/{scale.id_skala}'
    assert post(c, path + '/edit', skor=2, deskripsi='Overlap', batas_bawah='2', batas_atas='3').status_code == 302
    assert post(c, base + '/approve').status_code == 409
    assert v.status == 'draft' and v.kuota is None
    assert post(c, path + '/delete').status_code == 302
    assert post(c, base + '/approve').status_code == 409
