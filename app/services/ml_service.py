"""Internal-only artifact lifecycle. Never deserialize uploaded models."""
import hashlib,json,secrets
from pathlib import Path
from collections import Counter
import joblib,sklearn,numpy
from flask import current_app
from sqlalchemy import select
from app.extensions import db
from app.models import ProsesWP,VersiKonfigurasi,EksperimenML,ModelML,BobotPeriode
from app.services.wp_service import historical_dataset,configuration


def root():
    path=Path(current_app.config.get('ML_ARTIFACT_ROOT',Path(current_app.instance_path)/'models')).resolve()
    if path==Path(current_app.static_folder).resolve() or Path(current_app.static_folder).resolve() in path.parents:
        raise ValueError('Artefak wajib berada di luar static.')
    path.mkdir(parents=True,exist_ok=True)
    return path


def fingerprint(version):
    weights,criteria=configuration(version)
    data={'mode':version.periode.mode,'protocol':version.inclusion_policy,'protocol_reference':version.protocol_reference,'version_id':version.id_versi,'criteria':criteria,'quota':version.kuota,'percent':str(version.persentase_kuota),'policy':version.kebijakan_seri,
        'scales':[{ 'weight':w.id_bobot,'rows':[(s.id_skala,s.skor,s.deskripsi,str(s.batas_bawah),str(s.batas_atas),s.batas_atas_inklusif) for s in sorted(w.skala_penilaian,key=lambda x:x.skor)]} for w in weights]}
    return hashlib.sha256(json.dumps(data,sort_keys=True,default=str).encode()).hexdigest()


def dataset(process):
    if process.versi.status!='disahkan':raise ValueError('Sumber WP belum disahkan.')
    if process.versi.periode.mode=='research':
        from app.services.research_protocol_service import approved
        if not approved(process.versi):raise ValueError('Protokol penelitian sumber belum sah.')
    criteria,rows=historical_dataset(process)
    order=[c['code'] for c in criteria]
    records=[{'code':r['code'],'scores':r['scores'],'label':r['label']} for r in rows]
    from app.domain.ml.engine import prepare_dataset
    X,y,codes=prepare_dataset(order,records)
    if set(int(value) for value in y)!={0,1}:
        raise ValueError('Dataset memerlukan kedua kelas WP, 0 dan 1.')
    return order,records


def readiness(process):
    try:
        order,records=dataset(process)
        counts=Counter(r['label'] for r in records)
        return {'ready':True,'n':len(records),'features':order,'classes':dict(counts),'warning':'Target minimal 60 alternatif belum terpenuhi.' if len(records)<60 else None}
    except ValueError as error:return {'ready':False,'error':str(error)}


def train(process,random_state):
    from app.domain.ml.engine import train_scenarios
    # Serialize one process per local request; competing submissions fail fast.
    from app.services.preprocessing_service import lock
    with lock('ml-training-'+str(process.id_proses)):
        return _train(process,random_state)


def _train(process,random_state):
    from app.domain.ml.engine import train_scenarios
    if not isinstance(random_state,int) or not 0<=random_state<=2**32-1:raise ValueError('Random state tidak valid.')
    order,records=dataset(process)
    scenarios=train_scenarios(order,records,random_state=random_state)
    paths=[]
    try:
        for result in scenarios:
            metadata={'configuration_fingerprint':fingerprint(process.versi),'version_id':process.id_versi,'process_id':process.id_proses,
                'feature_order':order,'dataset_sha256':hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),'sklearn_version':sklearn.__version__,'numpy_version':numpy.__version__,'mode':process.versi.periode.mode,'scope':'academic_research_simulation' if process.versi.periode.mode=='research' else 'agreement_with_full_cohort_wp_labels',
                'warnings':result['warnings'],'parameters':result['parameters'],'training_seconds':result['training_seconds'],
                'validation_macro_f1':result.get('validation_macro_f1'),'validation_folds':result.get('validation_folds'),'validation_reason':result.get('validation_reason'),
                'train_count':len(result['manifest']['train_codes']),'test_count':len(result['manifest']['test_codes'])}
            name=secrets.token_hex(24)+'.joblib';path=root()/name
            joblib.dump({'pipeline':result['pipeline'],'metadata':metadata},path)
            paths.append(path)
            metadata['artifact_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            metrics=dict(result['metrics']);metrics['metadata']=metadata
            metrics['y_true']=result['y_true'];metrics['y_pred']=result['y_pred']
            experiment=EksperimenML(id_proses=process.id_proses,algoritma=result['algorithm'],split=result['split'],random_state=random_state,
                metrik=metrics,manifest_split=result['manifest'])
            db.session.add(experiment);db.session.flush()
            db.session.add(ModelML(id_eksperimen=experiment.id_eksperimen,lokasi_model=name,status='nonaktif'))
        db.session.commit()
    except Exception:
        db.session.rollback()
        for path in paths:path.unlink(missing_ok=True)
        raise
    return scenarios


def compatible(model):
    experiment=model.eksperimen
    metadata=experiment.metrik.get('metadata',{})
    version=experiment.proses.versi
    latest=db.session.scalar(select(VersiKonfigurasi).where(VersiKonfigurasi.id_periode==version.id_periode).order_by(VersiKonfigurasi.nomor_versi.desc()))
    try:
        order,records=dataset(experiment.proses)
        dataset_hash=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()
    except (ValueError,FileNotFoundError):
        return False
    return (metadata.get('feature_order')==order and metadata.get('dataset_sha256')==dataset_hash and version.status=='disahkan'  and latest.id_versi==version.id_versi and metadata.get('configuration_fingerprint')==fingerprint(version)
        and metadata.get('sklearn_version')==sklearn.__version__)


def load_internal(model):
    if not compatible(model):raise ValueError('Model tidak kompatibel; pelatihan ulang diperlukan.')
    path=(root()/model.lokasi_model).resolve()
    if path.parent!=root() or path.suffix!='.joblib' or not path.is_file():raise ValueError('Artefak internal tidak tersedia.')
    expected=model.eksperimen.metrik['metadata'].get('artifact_sha256')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Checksum artefak tidak cocok.')
    artifact=joblib.load(path)
    if artifact['metadata']['configuration_fingerprint']!=fingerprint(model.eksperimen.proses.versi):raise ValueError('Metadata artefak tidak sesuai.')
    return artifact['pipeline']


def activate(model):
    load_internal(model)
    # Selection uses training-only validation, never test-set metrics.
    candidates=db.session.scalars(select(ModelML).join(EksperimenML).where(EksperimenML.id_proses==model.eksperimen.id_proses)).all()
    def score(m):return m.eksperimen.metrik.get('metadata',{}).get('validation_macro_f1')
    eligible=[m for m in candidates if isinstance(score(m),(int,float))]
    if not eligible:raise ValueError('Validasi training belum memadai; aktivasi tidak diizinkan.')
    best=max(score(m) for m in eligible)
    if score(model) is None or score(model)<best:raise ValueError('Aktifkan model dengan macro F1 validasi training tertinggi, bukan berdasarkan testing.')
    for other in db.session.scalars(select(ModelML).where(ModelML.status=='aktif')):
        if other.eksperimen.proses.versi.periode.mode==model.eksperimen.proses.versi.periode.mode:other.status='nonaktif'
    model.status='aktif';db.session.commit()


def active_model(mode='selection'):
    changed=False;valid=[]
    for model in db.session.scalars(select(ModelML).where(ModelML.status=='aktif').order_by(ModelML.id_model.desc())):
        if compatible(model):
            if model.eksperimen.proses.versi.periode.mode==mode:valid.append(model)
        else:model.status='nonaktif';changed=True
    if changed:db.session.commit()
    return valid[0] if valid else None


def predict(model,raw):
    from decimal import Decimal,InvalidOperation
    version=model.eksperimen.proses.versi
    weights,_=configuration(version)
    scores={}
    for weight in weights:
        code=weight.kriteria.kode;value=raw.get(code,'')
        scales=weight.skala_penilaian
        numeric=any(s.batas_bawah is not None or s.batas_atas is not None for s in scales)
        if numeric:
            try: number=Decimal(str(value).replace(',','.'))
            except InvalidOperation:raise ValueError('Nilai '+code+' tidak valid.')
            if not number.is_finite() or number<0 or code=='C1' and number>4 or code=='C3' and number!=number.to_integral_value():raise ValueError('Nilai '+code+' di luar batas.')
            matches=[s for s in scales if (s.batas_bawah is None or number>=s.batas_bawah) and (s.batas_atas is None or number<s.batas_atas or s.batas_atas_inklusif and number==s.batas_atas)]
        else:matches=[s for s in scales if str(s.id_skala)==str(value)]
        if len(matches)!=1:raise ValueError('Input '+code+' tidak sesuai skala konfigurasi model.')
        scores[code]=matches[0].skor
    order=model.eksperimen.metrik['metadata']['feature_order']
    pipeline=load_internal(model);X=[[scores[c] for c in order]]
    label=int(pipeline.predict(X)[0]);probabilities=pipeline.predict_proba(X)[0]
    return {'label':label,'scores':scores,'probability':float(probabilities[list(pipeline.classes_).index(label)])}
