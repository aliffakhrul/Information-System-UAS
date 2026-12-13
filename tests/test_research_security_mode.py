from test_mariadb import app,user,login,token
from test_research_import_persist import setup_research,make_manifest
from app.extensions import db
from app.models import Alternatif
from app.services.research_import_service import confirm_research
from app.services.assessment_service import save_profile
import pytest


def test_research_import_cannot_bypass_frozen_period_with_clone(app):
    from app.services.version_service import clone_version
    v,e=setup_research();v.status='disahkan';v.kuota=0;db.session.flush()
    clone=clone_version(v)
    from app.services.research_protocol_service import approve_protocol
    admin=user('admin',suffix='newprotocol');approve_protocol(clone,admin,'TEST second protocol')
    with pytest.raises(ValueError,match='beku|dibekukan'):
        confirm_research(make_manifest(clone),clone,e,set())


def test_imported_research_profile_cannot_be_overwritten(app):
    v,e=setup_research();out=confirm_research(make_manifest(v),v,e,set())
    a=db.session.get(Alternatif,out['alternative_ids'][0])
    data=dict(kode_alternatif=a.kode_alternatif,fakultas='Changed',prodi=a.prodi,semester='3',ipk='3.50',sumber='survei',rumpun='',aktif='',status_beasiswa='belum',id_periode=str(v.id_periode))
    with pytest.raises(ValueError,match='survei|penelitian'):save_profile(data,a)


def test_clone_cannot_reuse_prior_protocol_verification(app):
    from datetime import datetime
    from app.services.version_service import clone_version,approve_version
    from app.services.research_protocol_service import approve_protocol
    v,e=setup_research();out=confirm_research(make_manifest(v),v,e,set())
    a=db.session.get(Alternatif,out['alternative_ids'][0])
    a.research_verified_by=e.id_user;a.research_verified_at=datetime.now()
    db.session.flush()
    clone=clone_version(v);admin=user('admin',suffix='clone-approval')
    approve_protocol(clone,admin,'TEST ONLY NEW PROTOCOL',semester=True)
    with pytest.raises(ValueError):approve_version(clone)


def test_admin_protocol_route_and_research_import_http(app,tmp_path):
    from app.services import preprocessing_service as service
    v,e=setup_research();m=make_manifest(v);m.update(owner=e.id_user,manifest_id='a'*64)
    app.config['IMPORT_ROOT']=str(tmp_path)
    service.atomic(tmp_path/('a'*64+'.manifest.json'),m)
    c=app.test_client();login(c,e);p='/penilai/preprocessing/review/'+m['manifest_id']+'/research-confirm'
    assert c.get(p).status_code==200
    response=c.post(p,data={'csrf_token':token(c,p),'confirm':'yes'})
    assert response.status_code==200 and 'research_applied' in response.text
    assert c.post(p,data={'csrf_token':token(c,p),'confirm':'yes'}).status_code==200
    assert db.session.query(Alternatif).count()==1
    assert c.get('/penelitian/protokol/'+str(v.id_versi)).status_code==403
