import pytest
from tests.test_mariadb import app, user, login, token
from app.extensions import db
from app.models import PeriodeSeleksi, Alternatif, Penilaian
from app.services.configuration_service import create_initial_configuration


def setup_version():
    p=PeriodeSeleksi(nama_periode='Preprocessing rollback',status='draft')
    db.session.add(p);db.session.flush()
    return create_initial_configuration(p)


def sample():
    return dict(consent='Ya, saya bersedia',fakultas='Fakultas Uji',prodi='Program Uji',semester='5',status_beasiswa='Belum pernah menerima beasiswa',ipk='3,50',penghasilan='Tidak mengetahui / tidak bersedia menjawab',tanggungan='3 orang',prestasi='Tingkat regional/provinsi',organisasi='Anggota Aktif')


def test_cleaning_unknown_never_scored_and_database_ranges(app):
    from app.domain.preprocessing.cleaning import clean_row
    v=setup_version()
    result=clean_row(sample(),v)
    assert result['status']=='needs_verification'
    assert result['scores']['C2'] is None
    assert result['complete'] is False
    assert clean_row(dict(sample(),penghasilan='Rp2.000.000 – kurang dari Rp3.000.000'),v)['complete'] is True
    assert result['scores']['C4']['score']==4
    assert result['scores']['C5']['score']==3
    assert result['scores']['C1']['score']==5
    s=next(s for w in v.bobot_periode if w.kriteria.kode=='C1' for s in w.skala_penilaian if s.skor==5)
    from decimal import Decimal
    s.batas_bawah=Decimal('3.75');db.session.flush()
    assert clean_row(sample(),v)['scores']['C1'] is None
    assert clean_row(dict(sample(),consent='Tidak'),v)['status']=='consent_rejected'
    assert clean_row(dict(sample(),semester='1'),v)['status']=='excluded_administration'
    assert clean_row(dict(sample(),ipk=''),v)['status']=='incomplete'


def test_preview_confirm_private_idempotent_no_scores(app,tmp_path):
    import csv,io
    from app.services.preprocessing_service import inspect_upload, preview_import, confirm_import, load_manifest
    v=setup_version();u=user('penilai');app.config['IMPORT_ROOT']=str(tmp_path)
    f=io.StringIO();writer=csv.DictWriter(f,fieldnames=list(sample()));writer.writeheader();known=dict(sample(),penghasilan='Rp2.000.000 – kurang dari Rp3.000.000');writer.writerows([known,known,dict(known,consent='Tidak')])
    raw=f.getvalue().encode()
    uploaded=inspect_upload(raw,'survey.csv',u.id_user)
    assert uploaded['worksheets']==['CSV']
    mapping={k:i for i,k in enumerate(sample())}
    preview=preview_import(uploaded['upload_id'],'CSV',1,mapping,v.id_versi,u.id_user)
    assert preview['counts']['importable']==2 and preview['counts']['duplicate_indications']==1
    assert db.session.query(Alternatif).count()==0
    result=confirm_import(preview['manifest_id'],u.id_user)
    assert len(result['alternative_ids'])==2
    assert confirm_import(preview['manifest_id'],u.id_user)['alternative_ids']==result['alternative_ids']
    assert db.session.query(Penilaian).count()==0
    assert all(a.status_administrasi=='belum_diverifikasi' and a.aktif is None and a.rumpun is None and a.id_user is None for a in db.session.query(Alternatif))
    manifest=load_manifest(preview['manifest_id'],u.id_user)
    assert manifest['rows'][0]['raw']['ipk']=='3,50'
    assert manifest['source_sha256'] and manifest['rows'][0]['source_row']==2
    assert manifest['rows'][1]['duplicate_of']==2
    with pytest.raises(ValueError):load_manifest(preview['manifest_id'],'other')
    second=preview_import(uploaded['upload_id'],'CSV',1,mapping,v.id_versi,u.id_user)
    assert second['manifest_id']==preview['manifest_id']


def test_http_upload_mapping_confirm_and_roles(app,tmp_path):
    import io,csv
    from app.blueprints.preprocessing import bp
    if 'preprocessing' not in app.blueprints: app.register_blueprint(bp)
    app.config['IMPORT_ROOT']=str(tmp_path)
    v=setup_version();u=user('penilai');c=app.test_client();login(c,u)
    base='/penilai/preprocessing/'
    csrf=token(c,base)
    f=io.StringIO();writer=csv.DictWriter(f,fieldnames=list(sample()));writer.writeheader();writer.writerow(dict(sample(),penghasilan='Rp2.000.000 – kurang dari Rp3.000.000'))
    r=c.post(base+'upload',data={'csrf_token':csrf,'file':(io.BytesIO(f.getvalue().encode()),'survey.csv')})
    assert r.status_code==302
    mapping_url=r.location
    assert 'consent' in c.get(mapping_url).text
    data={'csrf_token':token(c,mapping_url),'worksheet':'CSV','header_row':'1','version_id':str(v.id_versi)}
    data.update({'map_'+k:str(i) for i,k in enumerate(sample())})
    r=c.post(mapping_url+'/preview',data=data)
    assert r.status_code==302
    review=r.location.split('?',1)[0]
    assert 'active_unverified' in c.get(review).text
    assert c.post(review+'/confirm',data={}).status_code==400
    assert c.post(review+'/confirm',data={'csrf_token':token(c,review),'confirm':'yes'}).status_code==302
    assert db.session.query(Alternatif).count()==1
    assert db.session.query(Penilaian).count()==0
    stranger=user('mahasiswa',suffix='other');c2=app.test_client();login(c2,stranger)
    assert c2.get(base).status_code==403


def test_actual_workbook_aggregate_baseline_only(app,tmp_path):
    from pathlib import Path
    from app.services.preprocessing_service import inspect_upload,preview_import
    source=Path('data/raw/dataset_beasiswa.xlsx')
    if not source.exists(): pytest.skip('Private local research workbook not available')
    app.config['IMPORT_ROOT']=str(tmp_path);v=setup_version()
    uploaded=inspect_upload(source.read_bytes(),source.name,1)
    fields=['consent','fakultas','prodi','semester','status_beasiswa','ipk','penghasilan','tanggungan','prestasi','organisasi']
    manifest=preview_import(uploaded['upload_id'],uploaded['worksheets'][0],1,{key:i+1 for i,key in enumerate(fields)},v.id_versi,1)
    assert manifest['counts']['complete_candidates']==58
    assert manifest['counts']['importable']==37
    assert manifest['counts']['verified']==0
    assert db.session.query(Alternatif).count()==0


def test_stale_configuration_cannot_confirm(app,tmp_path):
    import csv,io
    from decimal import Decimal
    from app.services.preprocessing_service import inspect_upload,preview_import,confirm_import
    app.config['IMPORT_ROOT']=str(tmp_path);v=setup_version()
    row=dict(sample(),penghasilan='Rp2.000.000 – kurang dari Rp3.000.000')
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerow(row)
    uploaded=inspect_upload(f.getvalue().encode(),'x.csv',1)
    manifest=preview_import(uploaded['upload_id'],'CSV',1,{key:i for i,key in enumerate(row)},v.id_versi,1)
    v.ipk_saintek=Decimal('3.99');db.session.commit()
    with pytest.raises(ValueError,match='Konfigurasi'):
        confirm_import(manifest['manifest_id'],1)
    assert db.session.query(Alternatif).count()==0


def test_zip_bomb_row_limits_and_formula_are_safe(app,tmp_path):
    import io,zipfile
    from app.services.preprocessing_service import inspect_upload,upload_headers
    app.config['IMPORT_ROOT']=str(tmp_path)
    z=io.BytesIO()
    with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('huge.xml',b' '* (50*1024*1024+1))
    with pytest.raises(ValueError):inspect_upload(z.getvalue(),'bomb.xlsx',1)
    with pytest.raises(ValueError):inspect_upload(('h\n'+'a\n'*10001).encode(),'large.csv',1)
    uploaded=inspect_upload(b'header\n=1+2\n','formula.csv',1)
    _,rows,_=upload_headers(uploaded['upload_id'],'CSV',1,1)
    assert rows[1][0]=='=1+2'  # preserved text, never evaluated or exported as CSV


def test_upload_boundaries(app,tmp_path):
    from app.services.preprocessing_service import inspect_upload
    app.config['IMPORT_ROOT']=str(tmp_path)
    for payload,name in [(b'x','x.exe'),(b'x'* (8*1024*1024+1),'x.csv'),(b'not a zip','x.xlsx')]:
        with pytest.raises(ValueError):inspect_upload(payload,name,1)
