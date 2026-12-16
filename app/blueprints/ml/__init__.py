from flask import Blueprint,render_template,redirect,url_for,flash,request,abort
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import SelectField,IntegerField,SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired,NumberRange
from sqlalchemy import select
from app.extensions import db
from app.models import ProsesWP,EksperimenML,ModelML
from app.services.access_service import roles_required
from app.services import ml_service as service

bp=Blueprint('ml',__name__,url_prefix='/ml')

class TrainForm(FlaskForm):
    process_id=SelectField('Proses WP sah',coerce=int,validators=[InputRequired()])
    random_state=IntegerField('Random state',default=42,validators=[InputRequired(),NumberRange(min=0,max=4294967295)])
    submit=SubmitField('Jalankan empat skenario')

@bp.errorhandler(ValueError)
def invalid(error):return render_template('preprocessing/error.html',message=str(error)),409

@bp.route('/',methods=['GET','POST'])
@roles_required('admin', 'penilai', 'pimpinan')
def index():
    can_train = current_user.role in ('admin', 'penilai')
    if request.method == 'POST' and not can_train:
        abort(403)
    if can_train:
        service.active_model()  # only staff may deactivate stale active artifacts
    processes=db.session.scalars(select(ProsesWP).order_by(ProsesWP.id_proses.desc())).all()
    form=TrainForm();form.process_id.choices=[SelectChoice(str(p.id_proses),f'{p.versi.periode.mode} · Proses {p.id_proses} · versi {p.id_versi}') for p in processes]
    if form.validate_on_submit():
        process=db.get_or_404(ProsesWP,form.process_id.data)
        service.train(process,form.random_state.data)
        flash('Empat eksperimen tersimpan.')
        return redirect(url_for('ml.index'))
    experiments=db.session.scalars(select(EksperimenML).order_by(EksperimenML.id_eksperimen.desc())).all()
    checks=[(p,service.readiness(p)) for p in processes]
    return render_template('ml/index.html',form=form,checks=checks,experiments=experiments,chart_data=[{'label':str(e.id_eksperimen)+' '+e.algoritma+' '+e.split,'accuracy':e.metrik.get('accuracy'),'f1':e.metrik.get('report',{}).get('macro avg',{}).get('f1-score')} for e in experiments])

@bp.get('/eksperimen/<int:experiment_id>')
@roles_required('admin', 'penilai', 'pimpinan')
def detail(experiment_id):
    experiment=db.get_or_404(EksperimenML,experiment_id)
    return render_template('ml/detail.html',experiment=experiment,form=FlaskForm())

@bp.post('/model/<int:model_id>/activate')
@roles_required('admin', 'penilai')
def activate(model_id):
    if not FlaskForm().validate_on_submit():abort(400)
    service.activate(db.get_or_404(ModelML,model_id))
    flash('Model diaktifkan berdasarkan validasi training dan kompatibilitas.')
    return redirect(url_for('ml.index'))

@bp.get('/export')
@roles_required('admin', 'penilai', 'pimpinan')
def export():
    from app.blueprints.wp import workbook_response
    experiments=db.session.scalars(select(EksperimenML).order_by(EksperimenML.id_eksperimen)).all()
    rows=[['Eksperimen','Proses WP','Mode','Protokol','Algoritma','Split','Random state','Accuracy','Macro F1','Validasi training F1']]
    for e in experiments:
        rows.append([e.id_eksperimen,e.id_proses,e.proses.versi.periode.mode,e.proses.versi.protocol_reference,e.algoritma,e.split,e.random_state,e.metrik.get('accuracy'),e.metrik.get('report',{}).get('macro avg',{}).get('f1-score'),e.metrik.get('metadata',{}).get('validation_macro_f1')])
    class_rows=[['Eksperimen','Kelas','Precision','Recall','F1','Support']]
    matrices=[['Eksperimen','Aktual','Prediksi','Jumlah']]
    for e in experiments:
        for label,value in e.metrik.get('report',{}).items():
            if isinstance(value,dict):class_rows.append([e.id_eksperimen,label,value.get('precision'),value.get('recall'),value.get('f1-score'),value.get('support')])
        for actual,row in enumerate(e.metrik.get('confusion_matrix',[])):
            for predicted,value in enumerate(row):matrices.append([e.id_eksperimen,actual,predicted,value])
    return workbook_response({'Evaluasi':rows,'Per_kelas':class_rows,'Confusion_matrix':matrices},'evaluasi-beaselect.xlsx')

@bp.route('/prediksi',methods=['GET','POST'])
@roles_required('user')
def prediction():
    model=service.active_model();form=FlaskForm();output=None;weights=[]
    if model:
        weights,_=service.configuration(model.eksperimen.proses.versi)
        if form.validate_on_submit():output=service.predict(model,request.form)
    return render_template('ml/predict.html',model=model,weights=weights,form=form,output=output)
