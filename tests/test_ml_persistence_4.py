from test_mariadb import app,user,login,token
from app.extensions import db
from app.models import EksperimenML,ModelML,ProsesWP
from sqlalchemy import select,func
import pytest


def test_ml_training_storage_prediction_compatibility(app,tmp_path):
    from test_wp_persistence_3 import cohort
    from app.services.wp_service import run_wp
    from app.services.ml_service import train,activate,predict,load_internal,compatible
    app.config['WP_SNAPSHOT_ROOT']=str(tmp_path/'wp')
    app.config['ML_ARTIFACT_ROOT']=str(tmp_path/'models')
    evaluator,student,version,alternatives=cohort()
    # Five-row source cannot stratify 80:20 into both classes. Never invent rows.
    version.status='disahkan';version.kuota=2;db.session.commit()
    result=run_wp(version.id_versi,evaluator,persist=True)
    process=db.session.get(ProsesWP,result['process_id'])
    with pytest.raises(ValueError):train(process,42)
    assert db.session.scalar(select(func.count()).select_from(EksperimenML))==0


def test_full_internal_training_and_prediction(app,tmp_path):
    from app.models import PeriodeSeleksi,Alternatif,Penilaian
    from app.services.configuration_service import create_initial_configuration
    from app.services.wp_service import run_wp
    from app.services import ml_service as service
    app.config['WP_SNAPSHOT_ROOT']=str(tmp_path/'wp')
    app.config['ML_ARTIFACT_ROOT']=str(tmp_path/'models')
    evaluator=user('penilai');student=user(suffix='predict')
    p=PeriodeSeleksi(nama_periode='Technical ML only rollback',status='draft')
    db.session.add(p);db.session.flush();v=create_initial_configuration(p)
    # Technical fixtures only; labels below are computed by the real WP engine.
    for i in range(30):
        a=Alternatif(id_periode=p.id_periode,kode_alternatif=f'ML-TEST-{i:02}',sumber='survei',fakultas='Test',prodi='Test',semester=3,ipk=3.8,aktif=True,rumpun='saintek',status_beasiswa='belum',status_administrasi='lolos')
        db.session.add(a);db.session.flush()
        for j,w in enumerate(v.bobot_periode):
            scale=sorted(w.skala_penilaian,key=lambda s:s.skor)[(i+j*2)%5]
            db.session.add(Penilaian(id_alternatif=a.id_alternatif,id_skala=scale.id_skala,id_user=evaluator.id_user,jawaban_asli='Technical fixture only'))
    db.session.commit();v.status='disahkan';v.kuota=12;db.session.commit()
    output=run_wp(v.id_versi,evaluator,persist=True)
    process=db.session.get(ProsesWP,output['process_id'])
    service.train(process,42)
    models=db.session.scalars(select(ModelML)).all()
    assert len(models)==4
    best=max(models,key=lambda m:m.eksperimen.metrik['metadata']['validation_macro_f1'] or -1)
    service.activate(best)
    assert service.active_model().id_model==best.id_model
    prediction=service.predict(best,{'C1':'3.8','C2':'2000000','C3':'3','C4':str(v.bobot_periode[3].skala_penilaian[0].id_skala),'C5':str(v.bobot_periode[4].skala_penilaian[0].id_skala)})
    assert prediction['label'] in [0,1] and set(prediction['scores'])=={'C1','C2','C3','C4','C5'}
    cs=app.test_client();login(cs,student)
    prediction_response=cs.post('/ml/prediksi',data={'csrf_token':token(cs,'/ml/prediksi'),'C1':'3.8','C2':'2000000','C3':'3','C4':str(v.bobot_periode[3].skala_penilaian[0].id_skala),'C5':str(v.bobot_periode[4].skala_penilaian[0].id_skala)})
    assert prediction_response.status_code==200 and 'menurut model' in prediction_response.text
    c=app.test_client();login(c,evaluator)
    assert c.get('/ml/').status_code==200
    assert c.get(f'/ml/eksperimen/{best.id_eksperimen}').status_code==200
    response=c.get('/ml/export');assert response.status_code==200
    from openpyxl import load_workbook
    from io import BytesIO
    assert load_workbook(BytesIO(response.data)).active.max_row==5
    path=service.root()/best.lokasi_model
    original=path.read_bytes();path.write_bytes(b'tampered')
    with pytest.raises(ValueError):service.load_internal(best)
    path.write_bytes(original)
    from app.services.version_service import clone_version
    clone_version(v);db.session.commit()
    assert not service.compatible(best)
    assert service.active_model() is None


def test_ml_roles_prediction_empty_and_export(app):
    for role in ['penilai','pimpinan','mahasiswa','admin']:
        u=user(role,suffix='ml-'+role);c=app.test_client();login(c,u)
        assert c.get('/ml/').status_code==(200 if role in ['penilai','pimpinan'] else 403)
        assert c.get('/ml/export').status_code==(200 if role in ['penilai','pimpinan'] else 403)
        response=c.get('/ml/prediksi')
        assert response.status_code==(200 if role=='mahasiswa' else 403)
        if role=='mahasiswa':assert 'belum tersedia' in response.text



def test_ml_empty_state(app):
    c=app.test_client();login(c,user('penilai'))
    response=c.get('/ml/')
    assert response.status_code==200
    assert 'Belum ada proses WP' in response.text
