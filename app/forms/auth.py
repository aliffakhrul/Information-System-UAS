import re
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Length, EqualTo, ValidationError


def email_format(form, field):
    field.data = field.data.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", field.data):
        raise ValidationError('Alamat email tidak valid.')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired('Email wajib diisi.'), Length(max=255), email_format])
    password = PasswordField('Kata sandi', validators=[InputRequired('Kata sandi wajib diisi.'), Length(max=128)])
    submit = SubmitField('Masuk')

class RegisterForm(LoginForm):
    nama = StringField('Nama lengkap', validators=[InputRequired('Nama wajib diisi.'), Length(min=2, max=120)])
    password = PasswordField('Kata sandi', validators=[InputRequired(), Length(min=10, max=128, message='Kata sandi harus 10–128 karakter.')])
    confirmation = PasswordField('Ulangi kata sandi', validators=[InputRequired(), EqualTo('password', message='Konfirmasi kata sandi tidak sama.')])
    submit = SubmitField('Daftar mahasiswa')

class LogoutForm(FlaskForm):
    submit = SubmitField('Keluar')
