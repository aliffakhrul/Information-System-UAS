from io import BytesIO
from flask import Blueprint,render_template,request,redirect,url_for,flash,abort,send_file
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import SelectField,SubmitField,StringField,TextAreaField
from wtforms.validators import InputRequired,Length
from wtforms.fields.choices import SelectChoice
from sqlalchemy import select
from openpyxl import Workbook
from app.extensions import db
from app.models import VersiKonfigurasi,ProsesWP,HasilWP,ValidasiNarasumber,DetailProsesWP,Penilaian
from app.services.access_service import roles_required
from app.services.wp_service import matrix,run_wp,historical_dataset

bp=Blueprint('wp',__name__,url_prefix='/penilai/wp')

@bp.errorhandler(ValueError)
def invalid(error):
    return render_template('preprocessing/error.html',message=str(error)),409

class RunForm(FlaskForm):
    version=SelectField('Versi konfigurasi',coerce=int,validators=[InputRequired()])
    action=SelectField('Tindakan',choices=[SelectChoice('simulate','Simulasi'),SelectChoice('persist','Simpan proses disahkan')])
    submit=SubmitField('Jalankan WP')

class ExpertForm(FlaskForm):
    kode=StringField('Kode narasumber anonim',validators=[InputRequired(),Length(max=30)])
    keputusan=SelectField('Keputusan independen',choices=[SelectChoice('1','Layak'),SelectChoice('0','Tidak Layak')])
    alasan=TextAreaField('Alasan keputusan narasumber',validators=[InputRequired(),Length(max=4000)])
    submit=SubmitField('Simpan keputusan dan buka perbandingan')

@bp.route('/',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def index():
    versions=db.session.scalars(select(VersiKonfigurasi).order_by(VersiKonfigurasi.id_versi.desc())).all()
    form=RunForm();form.version.choices=[SelectChoice(str(v.id_versi),v.periode.nama_periode+' · '+v.periode.mode+' · versi '+str(v.nomor_versi)+' · '+v.status) for v in versions]
    output=None
    if form.validate_on_submit():
        try:
            output=run_wp(form.version.data,current_user,persist=form.action.data=='persist')
            if 'process_id' in output:return redirect(url_for('wp.detail',process_id=output['process_id']))
        except ValueError as error:db.session.rollback();flash(str(error))
    processes=db.session.scalars(select(ProsesWP).order_by(ProsesWP.id_proses.desc()).limit(100)).all()
    return render_template('wp/index.html',form=form,output=output,processes=processes,versions=versions)

@bp.get('/matriks/<int:version_id>')
@roles_required('admin', 'penilai')
def decision_matrix(version_id):
    version=db.get_or_404(VersiKonfigurasi,version_id)
    criteria,rows=matrix(version)
    query=request.args.get('q','').strip().lower();status=request.args.get('status','')
    rows=[r for r in rows if query in r['code'].lower() and (not status or r['eligible']==(status=='valid'))]
    page=request.args.get('page',1,type=int)
    if page<1:abort(404)
    return render_template('wp/matrix.html',version=version,criteria=criteria,rows=rows[(page-1)*20:page*20],total=len(rows),page=page)

@bp.get('/proses/<int:process_id>')
@roles_required('admin', 'penilai', 'pimpinan')
def detail(process_id):
    process=db.get_or_404(ProsesWP,process_id)
    criteria,rows=historical_dataset(process)
    weights={c['code']:float(c['weight'])/sum(float(x['weight']) for x in criteria) for c in criteria}
    import math
    for row in rows:
        row['factors']=[{'code':c['code'],'score':row['scores'][c['code']],
            'exponent':-weights[c['code']] if c['kind']=='cost' else weights[c['code']],
            'factor':row['scores'][c['code']]**(-weights[c['code']] if c['kind']=='cost' else weights[c['code']])} for c in criteria]
    denominator=math.fsum(row['result'].vektor_s for row in rows)
    return render_template('wp/detail.html',process=process,criteria=criteria,rows=rows,weights=weights,
        positive=sum(r['label'] for r in rows),negative=sum(1-r['label'] for r in rows),denominator=denominator)


def cell(value):
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):return "'"+value
    return value


def workbook_response(sheets,name):
    wb=Workbook();wb.remove(wb.active)
    for title,rows in sheets.items():
        ws=wb.create_sheet(title)
        for row in rows:ws.append([cell(v) for v in row])
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    output=BytesIO();wb.save(output);output.seek(0)
    response=send_file(output,as_attachment=True,download_name=name,mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response.headers['Cache-Control']='no-store, private'
    return response

@bp.get('/proses/<int:process_id>/export')
@roles_required('admin', 'penilai', 'pimpinan')
def export(process_id):
    process=db.get_or_404(ProsesWP,process_id);criteria,rows=historical_dataset(process)
    metadata=[['Mode',process.versi.periode.mode],['Protokol inklusi',process.versi.protocol_reference],['Proses WP',process.id_proses],['Versi konfigurasi',process.id_versi],['Fitur',', '.join(c['code'] for c in criteria)],['Dilarang sebagai fitur','Kode, S, V, ranking, label'],['Interpretasi','Target meniru rekomendasi WP, bukan keputusan resmi'],['Kuota',process.versi.kuota],['Kebijakan seri',process.versi.kebijakan_seri]]
    ml=[['kode_alternatif']+[c['code'] for c in criteria]+['label']]+[[r['code']]+[r['scores'][c['code']] for c in criteria]+[r['label']] for r in rows]
    ranking=[['Kode','S','V','Ranking','Label']]+[[r['code'],r['result'].vektor_s,r['result'].vektor_v,r['result'].ranking,r['label']] for r in rows]
    return workbook_response({'Metadata':metadata,'Dataset_ML':ml,'Ranking':ranking},f'beaselect-wp-{process_id}.xlsx')

@bp.route('/hasil/<int:result_id>/validasi',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def validate(result_id):
    result=db.get_or_404(HasilWP,result_id)
    form=ExpertForm()
    details=db.session.scalars(select(DetailProsesWP).where(DetailProsesWP.id_proses==result.id_proses).join(DetailProsesWP.penilaian).where(Penilaian.id_alternatif==result.id_alternatif)).all()
    if form.validate_on_submit():
        db.session.scalar(select(HasilWP).where(HasilWP.id_hasil==result_id).with_for_update())
        duplicate=db.session.scalar(select(ValidasiNarasumber).where(ValidasiNarasumber.id_hasil==result_id,ValidasiNarasumber.kode_narasumber==form.kode.data.strip()).with_for_update())
        if duplicate:flash('Keputusan narasumber untuk alternatif ini sudah dicatat; tidak ditimpa.')
        else:
            db.session.add(ValidasiNarasumber(id_hasil=result_id,kode_narasumber=form.kode.data.strip(),keputusan=int(form.keputusan.data),alasan=form.alasan.data))
            db.session.commit()
            return redirect(url_for('wp.validation_summary',process_id=result.id_proses))
    # Deliberately never pass S, V, ranking or label into the blind template.
    return render_template('wp/blind.html',code=result.alternatif.kode_alternatif,details=details,form=form)

@bp.get('/proses/<int:process_id>/validasi')
@roles_required('admin', 'penilai', 'pimpinan')
def validation_summary(process_id):
    process=db.get_or_404(ProsesWP,process_id)
    decisions=db.session.scalars(select(ValidasiNarasumber).join(HasilWP).where(HasilWP.id_proses==process_id)).all()
    n=len(decisions);distinct=len(set(d.id_hasil for d in decisions))
    agreement=100*sum(d.keputusan==d.hasil.label for d in decisions)/n if n else None
    if request.args.get('export')=='xlsx':
        return workbook_response({'Validasi':[['Kode','Narasumber','Keputusan','WP','Alasan']]+[[d.hasil.alternatif.kode_alternatif,d.kode_narasumber,d.keputusan,d.hasil.label,d.alasan] for d in decisions]},f'validasi-{process_id}.xlsx')
    return render_template('wp/validation.html',process=process,decisions=decisions,n=n,distinct=distinct,agreement=agreement)
