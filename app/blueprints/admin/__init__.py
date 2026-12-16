import csv
from io import StringIO

from flask import Blueprint, Response, render_template, redirect, url_for, abort, flash, request
from flask_login import current_user
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import User, PeriodeSeleksi
from app.models.entities import USER_ROLES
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


def insight_periods():
    periods = db.session.scalars(
        select(PeriodeSeleksi).order_by(PeriodeSeleksi.id_periode.desc())
    ).all()
    if 'period_id' in request.args:
        requested_id = request.args.get('period_id', type=int)
        period = next((item for item in periods if item.id_periode == requested_id), None)
        if period is None:
            abort(404)
    else:
        period = next((item for item in periods if item.status == 'aktif'), periods[0]) if periods else None
    return periods, period


@bp.get('/insights')
@roles_required('admin', 'pimpinan')
def insights():
    from app.services.insights_service import period_insights

    periods, period = insight_periods()
    stats = period_insights(period) if period else None
    return render_template(
        'admin/insights.html', periods=periods, period=period, stats=stats
    )


@bp.get('/insights/export.csv')
@roles_required('admin', 'pimpinan')
def insights_export():
    from app.services.insights_service import period_insights

    _, period = insight_periods()
    if period is None:
        abort(404)
    stats = period_insights(period)

    def csv_cell(value):
        value = str(value)
        return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value

    output = StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['BeaSelect - Ringkasan periode'])
    writer.writerow(['Periode', csv_cell(period.nama_periode)])
    writer.writerow(['Mode', period.mode])
    writer.writerow(['Status periode', period.status])
    writer.writerow(['Total pendaftar', stats['total']])
    writer.writerow(['Berkas wajib yang belum lengkap', stats['missing_required_documents']])
    writer.writerow(['Jumlah persyaratan wajib', stats['required_count']])
    writer.writerow(['Proses WP tersimpan', stats['process_count']])
    writer.writerow(['Alternatif dalam hasil WP', stats['ranked_count']])
    writer.writerow([])
    writer.writerow(['Status administrasi', 'Jumlah'])
    writer.writerows(stats['statuses'])
    writer.writerow([])
    writer.writerow(['Status dokumen', 'Jumlah'])
    writer.writerows(stats['documents'])
    writer.writerow([])
    writer.writerow(['Fakultas', 'Jumlah pendaftar'])
    writer.writerows((csv_cell(name), value) for name, value in stats['faculties'])
    writer.writerow([])
    writer.writerow(['Data profil belum diketahui', 'Jumlah pendaftar'])
    writer.writerows(stats['missing_fields'])

    response = Response('\ufeff' + output.getvalue(), mimetype='text/csv; charset=utf-8')
    response.headers['Content-Disposition'] = 'attachment; filename="beaselect-ringkasan-periode.csv"'
    response.headers['Cache-Control'] = 'no-store, private'
    return response

@bp.get('/users')
@roles_required('admin')
def users():
    query=select(User)
    search=request.args.get('q','').strip()
    if search:query=query.where(db.or_(User.nama.ilike('%'+search+'%'),User.email.ilike('%'+search+'%')))
    role=request.args.get('role','')
    if role in USER_ROLES:query=query.where(User.role==role)
    page = db.paginate(query.order_by(User.id_user), max_per_page=50)
    return render_template('admin/users.html', page=page, account_roles=USER_ROLES)

@bp.route('/users/<int:user_id>/edit', methods=['GET','POST'])
@roles_required('admin')
def edit_user(user_id):
    from app.forms.admin import UserEditForm
    from app.services.user_service import update_user
    user = db.get_or_404(User, user_id)
    form = UserEditForm(obj=user,status='aktif' if user.is_active else 'nonaktif')
    if form.validate_on_submit():
        try:
            update_user(user,form.nama.data,form.email.data,form.role.data,form.status.data=='aktif',current_user)
            db.session.commit()
            flash('Pengguna berhasil diperbarui.')
            return redirect(url_for('admin.users'))
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            flash(str(error) if isinstance(error,ValueError) else 'Email sudah digunakan atau data bertentangan. Periksa kembali.')
    return render_template('admin/user_form.html',form=form,title='Edit Pengguna',user=user)

@bp.route('/users/new',methods=['GET','POST'])
@roles_required('admin')
def user_new():
    from app.forms.admin import UserCreateForm
    from app.services.user_service import create_user
    form=UserCreateForm()
    if form.validate_on_submit():
        try:
            create_user(form.nama.data,form.email.data,form.password.data,form.role.data,form.status.data=='aktif')
            db.session.commit()
            flash('Pengguna berhasil dibuat.')
            return redirect(url_for('admin.users'))
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            flash(str(error) if isinstance(error,ValueError) else 'Email sudah digunakan atau data bertentangan. Periksa kembali.')
    return render_template('admin/user_form.html',form=form,title='Tambah Pengguna',user=None)

@bp.route('/users/<int:user_id>/reset-password',methods=['GET','POST'])
@roles_required('admin')
def reset_user_password(user_id):
    from app.forms.admin import PasswordResetForm
    from app.services.user_service import reset_password
    user=db.get_or_404(User,user_id)
    form=PasswordResetForm()
    if form.validate_on_submit():
        try:
            reset_password(user,form.password.data)
            db.session.commit()
            flash('Kata sandi berhasil direset. Sampaikan melalui saluran privat.')
            return redirect(url_for('admin.users'))
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            flash(str(error) if isinstance(error,ValueError) else 'Email sudah digunakan atau data bertentangan. Periksa kembali.')
    return render_template('admin/user_form.html',form=form,title='Reset Kata Sandi',user=user)

@bp.route('/periode', methods=['GET','POST'])
@roles_required('admin')
def periods():
    form = PeriodForm()
    if form.validate_on_submit():
        try:
            period = save_period(form.nama_periode.data, form.status.data, mode=form.mode.data)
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
    if request.method=='POST' and form.mode.data!=period.mode:
        flash('Mode periode tetap; buat periode baru untuk mode berbeda.');return redirect(url_for('admin.edit_period',period_id=period_id))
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

