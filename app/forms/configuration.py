from flask_wtf import FlaskForm
from wtforms import DecimalField, SubmitField
from wtforms.validators import InputRequired, NumberRange

class ConfigurationForm(FlaskForm):
    persentase_kuota = DecimalField('Kuota (%)', places=2, validators=[InputRequired(), NumberRange(min=0,max=100)])
    ipk_saintek = DecimalField('IPK minimum Saintek (rancangan)',places=2,validators=[InputRequired(),NumberRange(min=0,max=4)])
    ipk_soshum = DecimalField('IPK minimum Soshum (rancangan)',places=2,validators=[InputRequired(),NumberRange(min=0,max=4)])
    submit = SubmitField('Simpan rancangan')
