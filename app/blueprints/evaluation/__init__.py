from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_wtf import FlaskForm
from flask_login import current_user
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Alternatif, PeriodeSeleksi
from app.services.access_service import roles_required
from app.services import assessment_service as service

bp=Blueprint('evaluation',__name__,url_prefix='/penilai/alternatif')


def get_alternative(id_alternatif):
    return db.get_or_404(Alternatif,id_alternatif)


def result_error(error):
    db.session.rollback()
    flash(str(error) if isinstance(error,ValueError) else 'Data tidak dapat disimpan karena konflik referensi atau kode duplikat.')


@bp.get('/')
@roles_required('admin', 'penilai')
def index():
    query=select(Alternatif)
    q=request.args.get('q','').strip()
    if q:
        pattern='%'+q.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
        query=query.where(or_(*(getattr(Alternatif,key).ilike(pattern,escape='!') for key in ['kode_alternatif','prodi','fakultas'])))
    for field in ['id_periode','status_administrasi','sumber']:
        value=request.args.get(field,'')
        if value:
            query=query.where(getattr(Alternatif,field)==value)
    page=db.paginate(query.order_by(Alternatif.id_alternatif.desc()),per_page=20,max_per_page=20,error_out=False)
    return render_template('evaluation/list.html',page=page,periods=db.session.scalars(select(PeriodeSeleksi)).all())


@bp.route('/baru',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def create():
    return profile_page()


@bp.route('/<int:id_alternatif>/edit',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def edit(id_alternatif):
    return profile_page(get_alternative(id_alternatif))


def profile_page(alternative=None):
    form=FlaskForm()
    status=200
    if form.validate_on_submit():
        try:
            alternative=service.save_profile(request.form,alternative)
            db.session.commit()
            flash('Profil alternatif disimpan.')
            return redirect(url_for('evaluation.detail',id_alternatif=alternative.id_alternatif))
        except (ValueError,IntegrityError) as error:
            result_error(error);status=400
    elif request.method=='POST':
        status=400
    values=request.form if request.method=='POST' else alternative
    return render_template('evaluation/profile.html',form=form,values=values,alternative=alternative,
        periods=db.session.scalars(select(PeriodeSeleksi)).all()),status


@bp.get('/<int:id_alternatif>')
@roles_required('admin', 'penilai')
def detail(id_alternatif):
    return render_template('evaluation/detail.html',alternative=get_alternative(id_alternatif),form=FlaskForm())


@bp.post('/<int:id_alternatif>/hapus')
@roles_required('admin')
def delete(id_alternatif):
    alternative=get_alternative(id_alternatif)
    form=FlaskForm()
    if not form.validate_on_submit():
        return 'Permintaan tidak valid.',400
    try:
        service.delete_alternative(alternative);db.session.commit()
    except (ValueError,IntegrityError) as error:
        result_error(error)
        return redirect(url_for('evaluation.detail',id_alternatif=id_alternatif)),302
    flash('Alternatif dihapus.')
    return redirect(url_for('evaluation.index'))


@bp.route('/<int:id_alternatif>/penilaian',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def scoring(id_alternatif):
    alternative=get_alternative(id_alternatif)
    form=FlaskForm();status=200
    if form.validate_on_submit():
        try:
            service.record_scores(alternative,request.form,current_user)
            db.session.commit();flash('Revisi penilaian baru disimpan; riwayat sebelumnya tetap utuh.')
            return redirect(url_for('evaluation.detail',id_alternatif=id_alternatif))
        except (ValueError,IntegrityError) as error:
            result_error(error);status=400
    elif request.method=='POST':
        status=400
    version=service.current_version(alternative)
    return render_template('evaluation/scoring.html',alternative=alternative,form=form,
        version=version,weights=service.scoring_weights(version)),status


@bp.route('/<int:id_alternatif>/administrasi',methods=['GET','POST'])
@roles_required('admin', 'penilai')
def administration(id_alternatif):
    alternative=get_alternative(id_alternatif)
    form=FlaskForm();status=200
    if form.validate_on_submit():
        try:
            service.review_administration(alternative,request.form)
            db.session.commit();flash('Hasil tinjauan administrasi disimpan.')
            return redirect(url_for('evaluation.detail',id_alternatif=id_alternatif))
        except (ValueError,IntegrityError) as error:
            result_error(error);status=400
    elif request.method=='POST':
        status=400
    return render_template('evaluation/administration.html',alternative=alternative,form=form),status

