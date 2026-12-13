from test_mariadb import app,user,login,token
from app.extensions import db
from app.models import PeriodeSeleksi,Alternatif,Penilaian,BobotPeriode,ProsesWP,HasilWP,DetailProsesWP,ValidasiNarasumber
from app.services.configuration_service import create_initial_configuration
from app.services.wp_service import run_wp
from sqlalchemy import select,func
import pytest
from io import BytesIO
from openpyxl import load_workbook


def cohort():
    evaluator=user('penilai');student=user('mahasiswa',suffix='student')
    period=PeriodeSeleksi(nama_periode='WP technical rollback',status='draft')
    db.session.add(period);db.session.flush()
    version=create_initial_configuration(period)
    weights=list(version.bobot_periode)
    alternatives=[]
    for i in range(5):
        a=Alternatif(id_periode=period.id_periode,kode_alternatif=f'TECH-{i}',sumber='survei',fakultas='Uji',prodi='Uji',semester=3,ipk=3.8,aktif=True,rumpun='saintek',status_beasiswa='belum',status_administrasi='lolos')
        db.session.add(a);db.session.flush();alternatives.append(a)
        for weight in weights:
            scale=sorted(weight.skala_penilaian,key=lambda x:x.skor)[i]
            db.session.add(Penilaian(id_alternatif=a.id_alternatif,id_skala=scale.id_skala,id_user=evaluator.id_user,jawaban_asli='Technical test fixture only'))
    db.session.commit()
    return evaluator,student,version,alternatives


def test_wp_simulation_history_export_and_blind(app,tmp_path):
    app.config['WP_SNAPSHOT_ROOT']=str(tmp_path)
    evaluator,student,v,alternatives=cohort()
    output=run_wp(v.id_versi,evaluator)
    assert output['simulation'] and output['quota']==2
    assert db.session.scalar(select(func.count()).select_from(ProsesWP))==0
    with pytest.raises(ValueError):run_wp(v.id_versi,evaluator,persist=True)
    v.status='disahkan';v.kuota=2;db.session.commit()
    output=run_wp(v.id_versi,evaluator,persist=True)
    process=db.session.get(ProsesWP,output['process_id'])
    assert len(process.hasil_wp)==5 and len(process.detail_proses_wp)==25
    assert abs(sum(r.vektor_v for r in process.hasil_wp)-1)<1e-12
    assert sum(r.label for r in process.hasil_wp)==2
    assert (tmp_path/f'{process.id_proses}.json').exists()
    c=app.test_client();login(c,evaluator)
    detail=c.get(f'/penilai/wp/proses/{process.id_proses}')
    assert detail.status_code==200
    export=c.get(f'/penilai/wp/proses/{process.id_proses}/export')
    wb=load_workbook(BytesIO(export.data),read_only=True)
    headers=list(next(wb['Dataset_ML'].iter_rows(values_only=True)))
    assert headers==['kode_alternatif','C1','C2','C3','C4','C5','label']
    result=process.hasil_wp[0]
    blind=f'/penilai/wp/hasil/{result.id_hasil}/validasi'
    text=c.get(blind).text
    assert 'Label WP' not in text and 'Ranking' not in text
    assert db.session.scalar(select(func.count()).select_from(ValidasiNarasumber))==0
    assert c.post(blind,data={'csrf_token':token(c,blind),'kode':'TECH-EXPERT','keputusan':'1','alasan':'Fixture teknik, bukan keputusan narasumber penelitian.'}).status_code==302
    assert c.get(f'/penilai/wp/proses/{process.id_proses}/validasi').status_code==200
    assert c.post(blind,data={'csrf_token':token(c,blind),'kode':'TECH-EXPERT','keputusan':'0','alasan':'Cannot overwrite'}).status_code==200
    assert db.session.scalar(select(func.count()).select_from(ValidasiNarasumber))==1
    with pytest.raises(ValueError):
        process.versi.persentase_kuota=50;db.session.flush()
    db.session.rollback()


def test_wp_does_not_accept_student_or_incomplete_scores(app):
    evaluator,student,v,alternatives=cohort()
    with pytest.raises(ValueError):run_wp(v.id_versi,student)
    # Student-supplied revisions do not override evaluator final scores.
    first=alternatives[0]
    scale=v.bobot_periode[0].skala_penilaian[-1]
    db.session.add(Penilaian(id_alternatif=first.id_alternatif,id_skala=scale.id_skala,id_user=student.id_user,jawaban_asli='Student submission'))
    db.session.commit()
    from app.services.wp_service import matrix
    criteria,rows=matrix(v)
    assert rows[0]['scores']['C1']==1
    other=user('pimpinan',suffix='leader');c=app.test_client();login(c,other)
    assert c.get('/penilai/wp/').status_code==403



def test_wp_page(app):
    c=app.test_client();login(c,user('penilai'))
    assert c.get('/penilai/wp/').status_code==200
