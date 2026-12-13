"""Penilai-only private import UI; parent application registers bp explicitly."""
from flask import Blueprint, render_template, request, redirect, url_for, abort
from flask_login import current_user
from flask_wtf import FlaskForm
from sqlalchemy import select
from app.extensions import db
from app.models import VersiKonfigurasi
from app.services.access_service import roles_required
from app.services import preprocessing_service as service
from app.domain.preprocessing.cleaning import FIELDS, REQUIRED
from app.domain.preprocessing.presentation import LABELS,reason_label,recommend,view_manifest

bp=Blueprint('preprocessing',__name__,url_prefix='/penilai/preprocessing')


@bp.after_request
def private_headers(response):
    response.headers['Cache-Control']='no-store, private'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


@bp.errorhandler(ValueError)
def invalid(error):
    return render_template('preprocessing/error.html',message=str(error)),400


@bp.get('/')
@roles_required('penilai')
def index():
    return render_template('preprocessing/index.html',form=FlaskForm())


@bp.post('/upload')
@roles_required('penilai')
def upload():
    file=request.files.get('file')
    if file is None: raise ValueError('Pilih berkas sumber.')
    result=service.inspect_upload(file.stream.read(service.MAX_BYTES+1),file.filename,current_user.id_user)
    return redirect(url_for('.mapping',upload_id=result['upload_id']))


@bp.get('/<upload_id>/mapping')
@roles_required('penilai')
def mapping(upload_id):
    metadata=service.read_private(upload_id,'upload',current_user.id_user)
    worksheet=request.args.get('worksheet',metadata['worksheets'][0])
    header_row=request.args.get('header_row',1,type=int)
    headers,_,_=service.upload_headers(upload_id,worksheet,header_row,current_user.id_user)
    versions=db.session.scalars(select(VersiKonfigurasi).where(VersiKonfigurasi.status=='draft')).all()
    return render_template('preprocessing/mapping.html',upload_id=upload_id,metadata=metadata,worksheet=worksheet,header_row=header_row,headers=headers,fields=FIELDS,required=REQUIRED,versions=versions,form=FlaskForm(),labels=LABELS,recommended=recommend(headers))


@bp.post('/<upload_id>/mapping/preview')
@roles_required('penilai')
def preview(upload_id):
    try:
        mapped={field:int(request.form['map_'+field]) for field in FIELDS if request.form.get('map_'+field,'')!=''}
        header=int(request.form.get('header_row','1'));version=int(request.form.get('version_id',''))
    except (ValueError,TypeError): raise ValueError('Pemetaan, baris header, atau versi tidak valid.')
    result=service.preview_import(upload_id,request.form.get('worksheet'),header,mapped,version,current_user.id_user)
    return redirect(url_for('.review',manifest_id=result['manifest_id'],mode=request.form.get('mode','selection'),semester=request.form.get('semester',''),scholarship=request.form.get('scholarship','')))


@bp.get('/review/<manifest_id>')
@roles_required('penilai')
def review(manifest_id):
    manifest=service.load_manifest(manifest_id,current_user.id_user)
    version=db.get_or_404(VersiKonfigurasi,manifest['version_id'])
    from app.services.research_protocol_service import approved
    mode=request.args.get('mode','selection')
    rules={key:request.args.get(key)=='yes' for key in ['semester','scholarship']}
    view=view_manifest(manifest,mode,rules)
    rows=view['rows']
    query=request.args.get('q','').strip().casefold();status=request.args.get('status','')
    rows=[row for row in rows if (not status or row['status']==status) and (not query or query in str(row['source_row']) or query in ' '.join(row['reasons']).casefold())]
    if request.args.get('export')=='xlsx':
        from app.blueprints.wp import workbook_response
        data=[['Mode','Baris','C1','C2','C3','C4','C5','Status','Alasan']]
        for row in rows:data.append([mode,row['source_row']]+[row['scores'].get(code,{}).get('score') if row['scores'].get(code) else None for code in ['C1','C2','C3','C4','C5']]+[row['status'],'; '.join(reason_label(x) for x in row['reasons'])])
        return workbook_response({'Cleaning':data,'Protokol':[['Status','Simulasi, aturan inklusi belum disahkan'],['Mode',mode],['Sumber SHA256',manifest['source_sha256']],['Semester',rules['semester']],['Beasiswa lain',rules['scholarship']]]},'pemeriksaan-dataset.xlsx')
    def page_url(number):
        args=request.args.to_dict();args['page']=number
        return url_for('.review',manifest_id=manifest_id,**args)
    page=max(1,request.args.get('page',1,type=int));total=len(rows)
    return render_template('preprocessing/review.html',manifest=view,rows=rows[(page-1)*20:page*20],page=page,total=total,form=FlaskForm(),labels=LABELS,reason_label=reason_label,page_url=page_url,version=version,protocol_approved=approved(version))


@bp.post('/review/<manifest_id>/research-simulation')
@roles_required('penilai')
def research_simulation(manifest_id):
    manifest=service.load_manifest(manifest_id,current_user.id_user)
    rules={key:request.form.get(key)=='yes' for key in ['semester','scholarship']}
    view=view_manifest(manifest,'research',rules)
    version=db.get_or_404(VersiKonfigurasi,manifest['version_id'])
    if service.configuration_hash(version)!=manifest['configuration_hash']:
        raise ValueError('Konfigurasi telah berubah; periksa ulang preview.')
    from app.services.wp_service import configuration,POLICIES
    from app.domain.wp.engine import calculate
    _,criteria=configuration(version)
    policy=POLICIES.get(version.kebijakan_seri)
    if policy is None:raise ValueError('Kebijakan seri tidak dikenali.')
    records=[{'id':r['source_row'],'code':'R-'+str(r['source_row']).zfill(5),'scores':{c:s['score'] for c,s in r['scores'].items() if s}} for r in view['rows'] if r['status']=='research_candidate']
    output=calculate(criteria,records,version.persentase_kuota,tie_policy=policy)
    return render_template('preprocessing/simulation.html',output=output,manifest=view)

@bp.route('/review/<manifest_id>/research-confirm',methods=['GET','POST'])
@roles_required('penilai')
def research_confirm(manifest_id):
    from app.services.research_import_service import review_research,confirm_research
    from app.services.research_protocol_service import approved
    manifest=service.load_manifest(manifest_id,current_user.id_user)
    version=db.get_or_404(VersiKonfigurasi,manifest['version_id'])
    form=FlaskForm()
    if request.method=='POST':
        if not form.validate_on_submit() or request.form.get('confirm')!='yes':raise ValueError('Konfirmasi dan CSRF wajib.')
        with service.lock('period-'+str(version.id_periode)):
            try:
                result=confirm_research(manifest,version,current_user,set(request.form.getlist('reviewed_keys')))
                if result['state']=='research_applied':
                    audit=service.root()/(manifest_id+'.research-audit.json')
                    # Persist applying evidence before commit; retries reconcile by stable key.
                    result['audit_state']='applying'
                    service.atomic(audit,result)
                    db.session.commit()
                    result['audit_state']='confirmed'
                    service.atomic(audit,result)
                else:db.session.rollback()
            except Exception:
                db.session.rollback();raise
        return render_template('preprocessing/research_confirm.html',manifest=manifest,version=version,rows=result['rows'],result=result,form=form)
    rows=review_research(manifest,version)
    return render_template('preprocessing/research_confirm.html',manifest=manifest,version=version,rows=rows,result=None,form=form)


@bp.post('/review/<manifest_id>/confirm')
@roles_required('penilai')
def confirm(manifest_id):
    if request.form.get('mode','selection')!='selection':raise ValueError('Mode penelitian belum disahkan dan hanya boleh preview; import final diblokir.')
    if request.form.get('confirm')!='yes': raise ValueError('Konfirmasi eksplisit diperlukan.')
    service.confirm_import(manifest_id,current_user.id_user)
    return redirect(url_for('.review',manifest_id=manifest_id))
