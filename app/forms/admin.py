from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField
from wtforms.validators import InputRequired, Length
from wtforms.fields.choices import SelectChoice

class PeriodForm(FlaskForm):
    nama_periode = StringField('Nama periode', validators=[InputRequired(), Length(min=3, max=100)])
    status = SelectField('Status', choices=[SelectChoice('draft','Rancangan'),SelectChoice('aktif','Aktif'),SelectChoice('ditutup','Ditutup')])
    submit = SubmitField('Simpan periode')

class UserForm(FlaskForm):
    role = SelectField('Role', choices=[SelectChoice(x,x.capitalize()) for x in ['admin','penilai','pimpinan','mahasiswa']])
    status = SelectField('Status akun', choices=[SelectChoice('aktif','Aktif'),SelectChoice('nonaktif','Nonaktif')])
    submit = SubmitField('Simpan akun')
