from test_mariadb import app,user,login,token
from test_preprocessing_3 import setup_version
from app.extensions import db
from app.models import Alternatif,ProsesWP
from app.services.preprocessing_service import inspect_upload,preview_import
from app.domain.preprocessing.presentation import view_manifest,recommend
from pathlib import Path


def test_actual_research_preview_no_import(app,tmp_path):
    app.config['IMPORT_ROOT']=str(tmp_path)
    v=setup_version();u=user('penilai')
    source=Path('data/raw/dataset_beasiswa.xlsx')
    uploaded=inspect_upload(source.read_bytes(),source.name,u.id_user)
    fields=['consent','fakultas','prodi','semester','status_beasiswa','ipk','penghasilan','tanggungan','prestasi','organisasi']
    m=preview_import(uploaded['upload_id'],uploaded['worksheets'][0],1,{k:i+1 for i,k in enumerate(fields)},v.id_versi,u.id_user)
    research=view_manifest(m,'research')
    selection=view_manifest(m,'selection')
    assert research['display_counts']['ready']==58
    assert research['display_counts']['incomplete']==2
    assert selection['display_counts']['ready']==37
    assert view_manifest(m,'research',{'semester':True,'scholarship':True})['display_counts']['ready']==37
    assert [r['source_row'] for r in research['rows'] if r['consent'] and not r['complete']]==[15,22]
    assert all(r['profile']['aktif'] is None and r['profile']['rumpun'] is None for r in research['rows'] if r['consent'])
    assert recommend(m['headers'])['ipk']==6
    c=app.test_client();login(c,u)
    path='/penilai/preprocessing/review/'+m['manifest_id']
    response=c.get(path+'?mode=research');assert response.status_code==200 and 'Detail Audit' in response.text
    csrf=token(c,path+'?mode=research')
    assert c.post(path+'/confirm',data={'csrf_token':csrf,'confirm':'yes','mode':'research'}).status_code==400
    assert c.post(path+'/research-simulation',data={'csrf_token':csrf}).status_code==200
    assert c.get(path+'?mode=research&export=xlsx').status_code==200
    assert db.session.query(Alternatif).count()==0 and db.session.query(ProsesWP).count()==0
