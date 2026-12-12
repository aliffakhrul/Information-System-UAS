from flask import Blueprint, render_template, abort
from flask_login import current_user
from sqlalchemy import select
from app.extensions import db
from app.models import Alternatif, DokumenPendaftaran
from app.services.access_service import roles_required

bp = Blueprint('mahasiswa', __name__, url_prefix='/mahasiswa')

@bp.get('/')
@roles_required('mahasiswa')
def index():
    from app.services.dashboard_service import dashboard_stats
    return render_template('core/dashboard.html',dashboard_stats=dashboard_stats())

@bp.get('/pendaftaran')
@roles_required('mahasiswa')
def applications():
    page = db.paginate(select(Alternatif).where(Alternatif.id_user == current_user.id_user).order_by(Alternatif.id_alternatif),max_per_page=50)
    return render_template('admin/list.html',title='Pendaftaran saya',form=None,headings=['Kode','Administrasi'],rows=[(a.kode_alternatif,a.status_administrasi) for a in page.items],page=page)

@bp.get('/pendaftaran/<int:alternative_id>')
@roles_required('mahasiswa')
def application(alternative_id):
    alternative = db.get_or_404(Alternatif,alternative_id)
    if alternative.id_user != current_user.id_user:
        abort(404)
    return render_template('admin/list.html',title='Status pendaftaran',form=None,headings=['Kode','Administrasi'],rows=[(alternative.kode_alternatif,alternative.status_administrasi)])

@bp.get('/dokumen/<int:document_id>')
@roles_required('mahasiswa')
def document(document_id):
    document = db.get_or_404(DokumenPendaftaran,document_id)
    alternative = db.session.get(Alternatif,document.id_alternatif)
    if alternative.id_user != current_user.id_user:
        abort(404)
    from flask import redirect, url_for
    return redirect(url_for('registration.download',document_id=document_id))

