from flask import Blueprint, render_template, abort, request, redirect, url_for, flash, current_app
from flask_login import current_user
from sqlalchemy import select
from pathlib import Path
from flask_wtf import FlaskForm
from app.extensions import db
from app.models import Alternatif, DokumenPendaftaran, EksperimenIndividual
from app.services.access_service import roles_required

bp = Blueprint('user', __name__, url_prefix='/user')

@bp.get('/')
@roles_required('user')
def index():
    from app.services.dashboard_service import dashboard_stats
    return render_template('core/dashboard.html',dashboard_stats=dashboard_stats())

@bp.get('/pendaftaran')
@roles_required('user')
def applications():
    page = db.paginate(select(Alternatif).where(Alternatif.id_user == current_user.id_user).order_by(Alternatif.id_alternatif),max_per_page=50)
    return render_template('admin/list.html',title='Pendaftaran saya',form=None,headings=['Kode','Administrasi'],rows=[(a.kode_alternatif,a.status_administrasi) for a in page.items],page=page)

@bp.get('/pendaftaran/<int:alternative_id>')
@roles_required('user')
def application(alternative_id):
    alternative = db.get_or_404(Alternatif,alternative_id)
    if alternative.id_user != current_user.id_user:
        abort(404)
    return render_template('admin/list.html',title='Status pendaftaran',form=None,headings=['Kode','Administrasi'],rows=[(alternative.kode_alternatif,alternative.status_administrasi)])

@bp.get('/dokumen/<int:document_id>')
@roles_required('user')
def document(document_id):
    document = db.get_or_404(DokumenPendaftaran,document_id)
    alternative = db.session.get(Alternatif,document.id_alternatif)
    if alternative.id_user != current_user.id_user:
        abort(404)
    from flask import redirect, url_for
    return redirect(url_for('registration.download',document_id=document_id))


@bp.route('/eksperimen-individual', methods=['GET', 'POST'])
@roles_required('user')
def individual_experiment():
    form = FlaskForm()
    if form.validate_on_submit():
        from app.services.individual_experiment_service import run
        nim = request.form.get('nim', '').strip()
        source_path = Path(current_app.root_path).parent / 'data' / 'raw' / 'dataset_beasiswa.xlsx'
        try:
            parameter, result, digest = run(nim, source_path.read_bytes())
            experiment = EksperimenIndividual(
                id_user=current_user.id_user, nim=nim, parameter=parameter,
                hasil=result, dataset_sha256=digest,
            )
            db.session.add(experiment)
            db.session.commit()
            return redirect(url_for('user.individual_experiment_detail', experiment_id=experiment.id_eksperimen))
        except (ValueError, OSError) as error:
            db.session.rollback()
            flash(str(error) if isinstance(error, ValueError) else 'Dataset eksperimen tidak dapat dibaca.')
    history = db.session.scalars(select(EksperimenIndividual).where(
        EksperimenIndividual.id_user == current_user.id_user
    ).order_by(EksperimenIndividual.id_eksperimen.desc()).limit(20)).all()
    return render_template('individual/index.html', form=form, history=history)


@bp.get('/eksperimen-individual/<int:experiment_id>')
@roles_required('user')
def individual_experiment_detail(experiment_id):
    experiment = db.get_or_404(EksperimenIndividual, experiment_id)
    if experiment.id_user != current_user.id_user:
        abort(404)
    return render_template('individual/detail.html', experiment=experiment)

