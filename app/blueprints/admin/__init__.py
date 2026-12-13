from flask import Blueprint, render_template, redirect, url_for, abort, flash, request
from flask_login import current_user
from sqlalchemy import select, func
from app.extensions import db
from app.models import User, PeriodeSeleksi
from app.forms.admin import PeriodForm, UserForm
from app.services.access_service import roles_required
from app.services.period_service import save_period

bp = Blueprint('admin', __name__, url_prefix='/admin')

@bp.route('/periode/<int:period_id>/konfigurasi', methods=['GET', 'POST'])
@roles_required('admin')
def configurations(period_id):
    from app.models import VersiKonfigurasi
    from app.forms.auth import LogoutForm
    period = db.get_or_404(PeriodeSeleksi,period_id)
    if LogoutForm().validate_on_submit():
        from app.services.configuration_service import create_initial_configuration
        try:
            create_initial_configuration(period)
            db.session.commit()
        except ValueError as error:
            db.session.rollback()
            flash(str(error))
        return redirect(url_for('admin.configurations',period_id=period_id))
    versions = db.session.scalars(select(VersiKonfigurasi).where(VersiKonfigurasi.id_periode==period_id)).all()
    return render_template('admin/configurations.html',period=period,versions=versions)

@bp.route('/konfigurasi/<int:version_id>/edit',methods=['GET','POST'])
@roles_required('admin')
def configuration_edit(version_id):
    from app.models import VersiKonfigurasi
    from app.forms.configuration import ConfigurationForm
    version=db.get_or_404(VersiKonfigurasi,version_id)
    if version.status != 'draft':
        abort(409)
    form=ConfigurationForm(obj=version)
    if form.validate_on_submit():
        version.persentase_kuota=form.persentase_kuota.data
        version.ipk_saintek=form.ipk_saintek.data
        version.ipk_soshum=form.ipk_soshum.data
        db.session.commit()
        flash('Rancangan disimpan; belum disahkan.')
        return redirect(url_for('admin.configurations',period_id=version.id_periode))
    return render_template('admin/list.html',title='Rancangan konfigurasi',form=form,headings=['Kebijakan seri'],rows=[(version.kebijakan_seri,)])


@bp.get('/')
@roles_required('admin')
def index():
    from app.services.dashboard_service import dashboard_stats
    return render_template('core/dashboard.html',dashboard_stats=dashboard_stats())

@bp.get('/users')
@roles_required('admin')
def users():
    query=select(User)
    search=request.args.get('q','').strip()
    if search:query=query.where(db.or_(User.nama.ilike('%'+search+'%'),User.email.ilike('%'+search+'%')))
    role=request.args.get('role','')
    if role in {'admin','penilai','pimpinan','mahasiswa'}:query=query.where(User.role==role)
    page = db.paginate(query.order_by(User.id_user), max_per_page=50)
    rows = [(u.id_user,u.nama,u.email,u.role,'Aktif' if u.is_active else 'Nonaktif') for u in page.items]
    return render_template('admin/list.html', title='Pengguna', headings=['ID','Nama','Email','Role','Status'], rows=rows, form=None, page=page, note='Pilih ID akun untuk mengubah role atau status. Administrator awal dibuat melalui CLI.')

@bp.route('/users/<int:user_id>/edit', methods=['GET','POST'])
@roles_required('admin')
def edit_user(user_id):
    user = db.get_or_404(User, user_id)
    form = UserForm(role=user.role, status='aktif' if user.is_active else 'nonaktif')
    if form.validate_on_submit():
        if user.id_user == current_user.id_user and (form.role.data != 'admin' or form.status.data != 'aktif'):
            flash('Administrator tidak dapat menonaktifkan atau menurunkan hak akses dirinya sendiri.')
        else:
            user.role, user.is_active = form.role.data, form.status.data == 'aktif'
            db.session.commit()
            return redirect(url_for('admin.users'))
    return render_template('admin/list.html', title='Ubah akun '+user.nama, form=form, rows=[], headings=['Akun'])

@bp.route('/periode', methods=['GET','POST'])
@roles_required('admin')
def periods():
    form = PeriodForm()
    if form.validate_on_submit():
        try:
            period = save_period(form.nama_periode.data, form.status.data)
            return redirect(url_for('admin.edit_period', period_id=period.id_periode))
        except ValueError as error:
            flash(str(error))
    page = db.paginate(select(PeriodeSeleksi).order_by(PeriodeSeleksi.id_periode.desc()), max_per_page=50)
    rows = [(p.id_periode,p.nama_periode,p.status) for p in page.items]
    return render_template('admin/list.html',title='Periode seleksi',form=form,headings=['ID','Periode','Status'],rows=rows,page=page)

@bp.route('/periode/<int:period_id>/edit', methods=['GET','POST'])
@roles_required('admin')
def edit_period(period_id):
    period = db.get_or_404(PeriodeSeleksi,period_id)
    form = PeriodForm(obj=period)
    if form.validate_on_submit():
        try:
            save_period(form.nama_periode.data,form.status.data,period)
            flash('Periode disimpan. Periode lama tidak dihapus.')
            return redirect(url_for('admin.periods'))
        except ValueError as error:
            flash(str(error))
    return render_template('admin/list.html',title='Ubah periode',form=form,headings=['Periode','Status'],rows=[(period.nama_periode,period.status)],period_id=period_id)

@bp.post('/periode/<int:period_id>/konfigurasi-awal')
@roles_required('admin')
def initial_configuration(period_id):
    from app.services.configuration_service import create_initial_configuration
    period = db.get_or_404(PeriodeSeleksi,period_id)
    try:
        create_initial_configuration(period)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        flash(str(error))
        return redirect(url_for('admin.edit_period',period_id=period_id))
    flash('Konfigurasi awal rancangan dibuat tanpa mengesahkan kebijakan penelitian.')
    return redirect(url_for('admin.edit_period',period_id=period_id))

