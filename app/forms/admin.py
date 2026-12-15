from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField, PasswordField
from wtforms.validators import InputRequired, Length, EqualTo
from app.forms.auth import email_format
from app.models.entities import USER_ROLES
from wtforms.fields.choices import SelectChoice

class PeriodForm(FlaskForm):
    mode = SelectField('Mode kohort (tetap)', choices=[SelectChoice('selection','Seleksi beasiswa'),SelectChoice('research','Penelitian akademik')], default='selection')
    nama_periode = StringField('Nama periode', validators=[InputRequired(), Length(min=3, max=100)])
    status = SelectField('Status', choices=[SelectChoice('draft','Rancangan'),SelectChoice('aktif','Aktif'),SelectChoice('ditutup','Ditutup')])
    submit = SubmitField('Simpan periode')

class UserForm(FlaskForm):
    role = SelectField('Peran', choices=[SelectChoice(role, role.capitalize()) for role in USER_ROLES])
    status = SelectField('Status akun', choices=[SelectChoice('aktif','Aktif'),SelectChoice('nonaktif','Nonaktif')])
    submit = SubmitField('Simpan akun')


class UserEditForm(UserForm):
    nama = StringField('Nama lengkap', filters=[lambda value: value.strip() if value else value], validators=[InputRequired('Nama wajib diisi.'), Length(min=2, max=120)])
    email = StringField('Email', validators=[InputRequired('Email wajib diisi.'), Length(max=255), email_format])


class UserCreateForm(UserEditForm):
    password = PasswordField('Kata sandi', validators=[InputRequired(), Length(min=10, max=128, message='Kata sandi harus 10–128 karakter.')])
    confirmation = PasswordField('Ulangi kata sandi', validators=[InputRequired(), EqualTo('password', message='Konfirmasi kata sandi tidak sama.')])
    submit = SubmitField('Tambah pengguna')


class PasswordResetForm(FlaskForm):
    password = PasswordField('Kata sandi baru', validators=[InputRequired(), Length(min=10, max=128, message='Kata sandi harus 10–128 karakter.')])
    confirmation = PasswordField('Ulangi kata sandi baru', validators=[InputRequired(), EqualTo('password', message='Konfirmasi kata sandi tidak sama.')])
    submit = SubmitField('Atur ulang kata sandi')
