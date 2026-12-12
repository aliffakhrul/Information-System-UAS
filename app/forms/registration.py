from flask_wtf import FlaskForm
from wtforms.fields.choices import SelectChoice
from flask_wtf.file import FileField, FileRequired
from wtforms import StringField, SelectField, IntegerField, DecimalField, SubmitField, TextAreaField, BooleanField
from wtforms.validators import InputRequired, Length, NumberRange

class ProfileForm(FlaskForm):
    fakultas=StringField('Fakultas',validators=[InputRequired(),Length(max=100)])
    prodi=StringField('Program studi',validators=[InputRequired(),Length(max=100)])
    semester=IntegerField('Semester',validators=[InputRequired(),NumberRange(min=1,max=20)])
    ipk=DecimalField('IPK terakhir',places=2,validators=[InputRequired(),NumberRange(min=0,max=4)])
    rumpun=SelectField('Rumpun ilmu',choices=['','saintek','soshum'])
    aktif=SelectField('Status mahasiswa aktif',choices=[SelectChoice('', 'Belum diketahui'),SelectChoice('ya','Aktif'),SelectChoice('tidak','Tidak aktif')])
    status_beasiswa=SelectField('Status beasiswa lain',choices=[SelectChoice('', 'Belum diketahui'),SelectChoice('belum','Belum pernah'),SelectChoice('pernah','Pernah, sudah berakhir'),SelectChoice('sedang','Sedang menerima')])
    submit=SubmitField('Simpan profil')

class UploadForm(FlaskForm):
    id_syarat=SelectField('Jenis persyaratan',coerce=int,validators=[InputRequired()])
    berkas=FileField('Dokumen PDF/JPG/PNG (maksimal 5 MB)',validators=[FileRequired('Pilih berkas.')])
    submit=SubmitField('Unggah dokumen')

class VerificationForm(FlaskForm):
    status=SelectField('Hasil verifikasi',choices=[SelectChoice('valid','Valid'),SelectChoice('tidak_valid','Perlu perbaikan')])
    catatan=TextAreaField('Catatan perbaikan',validators=[Length(max=2000)])
    submit=SubmitField('Simpan verifikasi')

class RequirementForm(FlaskForm):
    nama_syarat=StringField('Nama persyaratan',validators=[InputRequired(),Length(max=150)])
    wajib=BooleanField('Wajib',default=True)
    submit=SubmitField('Tambah persyaratan rancangan')
