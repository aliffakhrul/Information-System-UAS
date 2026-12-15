"""Admin configuration website. All mutations require CSRF and admin role."""
from flask import Blueprint, abort, render_template, redirect, url_for, request
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Kriteria, BobotPeriode, VersiKonfigurasi
from app.services.access_service import roles_required

bp = Blueprint('configuration', __name__, url_prefix='/admin/config')


class ActionForm(FlaskForm):
    submit = SubmitField('Simpan')


class CriterionForm(ActionForm):
    kode = StringField('Kode', validators=[DataRequired(), Length(max=20)])
    nama = StringField('Nama', validators=[DataRequired(), Length(max=120)])
    jenis = SelectField('Jenis', choices=[SelectChoice('benefit', 'Benefit'), SelectChoice('cost', 'Cost')])


def commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409)
    except ValueError:
        db.session.rollback()
        abort(409)


def valid(form):
    if not form.validate_on_submit():
        abort(400)


@bp.get('/')
@roles_required('admin')
def index():
    return render_template('configuration/index.html', form=ActionForm(),
                           criteria=db.session.scalars(select(Kriteria).order_by(Kriteria.kode)).all(),
                           versions=db.session.scalars(select(VersiKonfigurasi).order_by(VersiKonfigurasi.id_periode, VersiKonfigurasi.nomor_versi)).all())


@bp.route('/criteria/new', methods=['GET', 'POST'])
@bp.route('/criteria/<int:criterion_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def criterion_edit(criterion_id=None):
    row = db.get_or_404(Kriteria, criterion_id) if criterion_id else None
    if row and db.session.scalar(select(BobotPeriode.id_bobot).where(BobotPeriode.id_kriteria == row.id_kriteria).limit(1)):
        abort(409)
    form = CriterionForm(obj=row)
    if request.method == 'POST':
        valid(form)
        if row is None:
            row = Kriteria()
            db.session.add(row)
        form.populate_obj(row)
        commit()
        return redirect(url_for('configuration.index'))
    return render_template('configuration/form.html', form=form, title='Kriteria')


@bp.post('/criteria/<int:criterion_id>/delete')
@roles_required('admin')
def criterion_delete(criterion_id):
    valid(ActionForm())
    row = db.get_or_404(Kriteria, criterion_id)
    if db.session.scalar(select(BobotPeriode.id_bobot).where(BobotPeriode.id_kriteria == row.id_kriteria).limit(1)):
        abort(409)
    db.session.delete(row)
    commit()
    return redirect(url_for('configuration.index'))


from decimal import Decimal
from wtforms import DecimalField, IntegerField, BooleanField
from wtforms.validators import InputRequired, NumberRange, Optional, ValidationError
from app.models import SkalaPenilaian, PeriodeSeleksi
from app.services.version_service import require_draft, lock_version, clone_version, approve_version


def finite(form, field):
    if field.data is not None and not field.data.is_finite():
        raise ValidationError('Angka harus terbatas.')


class VersionForm(ActionForm):
    ipk_saintek = DecimalField('IPK Saintek', places=2, validators=[InputRequired(), finite, NumberRange(0, 4)])
    ipk_soshum = DecimalField('IPK Soshum', places=2, validators=[InputRequired(), finite, NumberRange(0, 4)])
    persentase_kuota = DecimalField('Persentase kuota (dibulatkan ke bawah)', places=2, default=40, validators=[InputRequired(), finite, NumberRange(0, 100)])
    kebijakan_seri = StringField('Kebijakan seri', validators=[DataRequired(), Length(max=255)])


class WeightForm(ActionForm):
    id_kriteria = SelectField('Kriteria', coerce=int, validators=[InputRequired()])
    bobot = DecimalField('Bobot positif', places=4, validators=[InputRequired(), finite, NumberRange(min=Decimal('0.0001'), max=Decimal('9999.9999'))])


class ScaleForm(ActionForm):
    skor = IntegerField('Skor (1–5)', validators=[InputRequired(), NumberRange(1, 5)])
    deskripsi = StringField('Deskripsi', validators=[DataRequired(), Length(max=255)])
    batas_bawah = DecimalField('Batas bawah (kosong: terbuka/kategorikal)', places=2, validators=[Optional(), finite, NumberRange(-Decimal('9999999999999999.99'), Decimal('9999999999999999.99'))])
    batas_atas = DecimalField('Batas atas', places=2, validators=[Optional(), finite, NumberRange(-Decimal('9999999999999999.99'), Decimal('9999999999999999.99'))])
    batas_atas_inklusif = BooleanField('Batas atas inklusif')

    def validate_batas_atas(self, field):
        if self.batas_bawah.data is not None and field.data is not None and self.batas_bawah.data.is_finite() and field.data.is_finite() and self.batas_bawah.data > field.data:
            raise ValidationError('Batas bawah melebihi batas atas.')


def version_row(version_id, editing=False):
    try:
        version = lock_version(version_id)
        if editing:
            require_draft(version)
        return version
    except LookupError:
        abort(404)
    except ValueError:
        abort(409)


def weight_row(version, weight_id):
    row = db.get_or_404(BobotPeriode, weight_id)
    if row.id_versi != version.id_versi:
        abort(404)
    return row


def scale_row(weight, scale_id):
    row = db.get_or_404(SkalaPenilaian, scale_id)
    if row.id_bobot != weight.id_bobot:
        abort(404)
    return row


def detail_redirect(version):
    return redirect(url_for('configuration.version_detail', version_id=version.id_versi))


@bp.get('/versions/<int:version_id>')
@roles_required('admin')
def version_detail(version_id):
    version = version_row(version_id)
    try:
        require_draft(version)
        editable = True
    except ValueError:
        editable = False
    return render_template('configuration/version.html', version=version, editable=editable, form=ActionForm())


@bp.route('/versions/<int:version_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def version_edit(version_id):
    version = version_row(version_id, True)
    form = VersionForm(obj=version)
    if request.method == 'POST':
        valid(form)
        form.populate_obj(version)
        commit()
        return detail_redirect(version)
    return render_template('configuration/form.html', title='Edit versi', form=form)


@bp.post('/versions/<int:version_id>/clone')
@roles_required('admin')
def version_clone(version_id):
    valid(ActionForm())
    version = version_row(version_id)
    try:
        clone = clone_version(version)
        commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        abort(409)
    return detail_redirect(clone)


@bp.post('/versions/<int:version_id>/approve')
@roles_required('admin')
def version_approve(version_id):
    valid(ActionForm())
    version = version_row(version_id, True)
    try:
        approve_version(version)
        commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        abort(409)
    return detail_redirect(version)


@bp.route('/versions/<int:version_id>/weights/new', methods=['GET', 'POST'])
@bp.route('/versions/<int:version_id>/weights/<int:weight_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def weight_edit(version_id, weight_id=None):
    version = version_row(version_id)
    row = weight_row(version, weight_id) if weight_id else None
    try:
        require_draft(version)
    except ValueError:
        abort(409)
    form = WeightForm(obj=row)
    form.id_kriteria.choices = [SelectChoice(str(r.id_kriteria), r.kode + ' · ' + r.nama) for r in db.session.scalars(select(Kriteria).order_by(Kriteria.kode))]
    if request.method == 'POST':
        valid(form)
        if row is None:
            row = BobotPeriode(id_versi=version.id_versi)
            db.session.add(row)
        if row.id_bobot is not None and row.id_kriteria != form.id_kriteria.data:
            abort(409)
        form.populate_obj(row)
        commit()
        return detail_redirect(version)
    return render_template('configuration/form.html', title='Bobot', form=form)


@bp.post('/versions/<int:version_id>/weights/<int:weight_id>/delete')
@roles_required('admin')
def weight_delete(version_id, weight_id):
    valid(ActionForm())
    version = version_row(version_id)
    row = weight_row(version, weight_id)
    try:
        require_draft(version)
    except ValueError:
        abort(409)
    if row.skala_penilaian:
        abort(409)
    db.session.delete(row)
    commit()
    return detail_redirect(version)


@bp.route('/versions/<int:version_id>/weights/<int:weight_id>/scales/new', methods=['GET', 'POST'])
@bp.route('/versions/<int:version_id>/weights/<int:weight_id>/scales/<int:scale_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def scale_edit(version_id, weight_id, scale_id=None):
    version = version_row(version_id)
    weight = weight_row(version, weight_id)
    row = scale_row(weight, scale_id) if scale_id else None
    try:
        require_draft(version)
    except ValueError:
        abort(409)
    form = ScaleForm(obj=row)
    if request.method == 'POST':
        valid(form)
        if row is None:
            row = SkalaPenilaian(id_bobot=weight.id_bobot)
            db.session.add(row)
        form.populate_obj(row)
        commit()
        return detail_redirect(version)
    return render_template('configuration/form.html', title='Skala penilaian', form=form)


@bp.post('/versions/<int:version_id>/weights/<int:weight_id>/scales/<int:scale_id>/delete')
@roles_required('admin')
def scale_delete(version_id, weight_id, scale_id):
    valid(ActionForm())
    version = version_row(version_id)
    weight = weight_row(version, weight_id)
    row = scale_row(weight, scale_id)
    try:
        require_draft(version)
    except ValueError:
        abort(409)
    db.session.delete(row)
    commit()
    return detail_redirect(version)

