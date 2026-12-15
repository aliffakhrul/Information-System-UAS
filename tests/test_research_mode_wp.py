from test_mariadb import app,user
from app.extensions import db
from app.models import *
from sqlalchemy import select
from app.services.configuration_service import create_initial_configuration
from app.services.research_protocol_service import approve_protocol,verify_research
from app.services.version_service import approve_version
from app.services.wp_service import run_wp
from app.services import ml_service
import pytest


def test_research_wp_ml_separate_from_selection(app,tmp_path):
    app.config['WP_SNAPSHOT_ROOT']=str(tmp_path/'wp');app.config['ML_ARTIFACT_ROOT']=str(tmp_path/'models')
    admin=user('admin');evaluator=user('penilai',suffix='eval')
    p=PeriodeSeleksi(nama_periode='Research technical rollback',status='draft',mode='research')
    db.session.add(p);db.session.flush();v=create_initial_configuration(p)
    with pytest.raises(ValueError):approve_version(v)
    approve_protocol(v,admin,'TECHNICAL FIXTURE approval only, not academic approval')
    db.session.commit()
    for i in range(30):
        a=Alternatif(id_periode=p.id_periode,kode_alternatif=f'R-TECH-{i:02}',sumber='survei',fakultas='Test',prodi='Test',semester=1,ipk=3.5,aktif=None,rumpun=None,status_beasiswa='sedang',status_administrasi='belum_diverifikasi',research_source_key=str(i).zfill(64),research_response_hash=str(i).zfill(64))
        db.session.add(a);db.session.flush()
        for j,w in enumerate(v.bobot_periode):
            scale=sorted(w.skala_penilaian,key=lambda s:s.skor)[(i+j)%5]
            db.session.add(Penilaian(id_alternatif=a.id_alternatif,id_skala=scale.id_skala,id_user=evaluator.id_user,jawaban_asli='Technical response only'))
        db.session.flush();verify_research(a,v,evaluator)
    db.session.commit();approve_version(v);db.session.commit()
    assert v.kuota==12
    out=run_wp(v.id_versi,evaluator,True)
    process=db.session.get(ProsesWP,out['process_id'])
    assert len(process.hasil_wp)==30
    assert all(r.alternatif.status_administrasi=='belum_diverifikasi' and r.alternatif.aktif is None for r in process.hasil_wp)
    ml_service.train(process,42)
    models=db.session.scalars(select(ModelML)).all()
    assert len(models)==4 and all(m.eksperimen.metrik['metadata']['mode']=='research' for m in models)
    best=max(models,key=lambda m:m.eksperimen.metrik['metadata']['validation_macro_f1'] or -1)
    ml_service.activate(best)
    assert ml_service.active_model('research').id_model==best.id_model
    assert ml_service.active_model('selection') is None
