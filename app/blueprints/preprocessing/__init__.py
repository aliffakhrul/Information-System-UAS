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
    return render_template('preprocessing/mapping.html',upload_id=upload_id,metadata=metadata,worksheet=worksheet,header_row=header_row,headers=headers,fields=FIELDS,required=REQUIRED,versions=versions,form=FlaskForm())


@bp.post('/<upload_id>/mapping/preview')
@roles_required('penilai')
def preview(upload_id):
    try:
        mapped={field:int(request.form['map_'+field]) for field in FIELDS if request.form.get('map_'+field,'')!=''}
        header=int(request.form.get('header_row','1'));version=int(request.form.get('version_id',''))
    except (ValueError,TypeError): raise ValueError('Pemetaan, baris header, atau versi tidak valid.')
    result=service.preview_import(upload_id,request.form.get('worksheet'),header,mapped,version,current_user.id_user)
    return redirect(url_for('.review',manifest_id=result['manifest_id']))


@bp.get('/review/<manifest_id>')
@roles_required('penilai')
def review(manifest_id):
    manifest=service.load_manifest(manifest_id,current_user.id_user)
    page=max(1,request.args.get('page',1,type=int))
    rows=manifest['rows'][(page-1)*50:page*50]
    return render_template('preprocessing/review.html',manifest=manifest,rows=rows,page=page,form=FlaskForm())


@bp.post('/review/<manifest_id>/confirm')
@roles_required('penilai')
def confirm(manifest_id):
    if request.form.get('confirm')!='yes': raise ValueError('Konfirmasi eksplisit diperlukan.')
    service.confirm_import(manifest_id,current_user.id_user)
    return redirect(url_for('.review',manifest_id=manifest_id))
