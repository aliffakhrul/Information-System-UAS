from flask import Blueprint,render_template,redirect,url_for,flash,abort
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField,BooleanField,SubmitField
from wtforms.validators import InputRequired,Length
from app.extensions import db
from app.models import VersiKonfigurasi,Alternatif
from app.services.access_service import roles_required
from app.services.research_protocol_service import approve_protocol,verify_research

bp=Blueprint('research',__name__,url_prefix='/penelitian')

class ProtocolForm(FlaskForm):
    reference=StringField('Referensi persetujuan metodologi (dokumen/tanggal)',validators=[InputRequired(),Length(max=255)])
    semester=BooleanField('Terapkan semester 3–7 sebagai aturan inklusi')
    scholarship=BooleanField('Terapkan tidak sedang menerima beasiswa lain')
    confirm=BooleanField('Saya telah memperoleh persetujuan yang diperlukan, bukan persetujuan otomatis aplikasi',validators=[InputRequired()])
    submit=SubmitField('Sahkan protokol inklusi penelitian')

@bp.route('/protokol/<int:version_id>',methods=['GET','POST'])
@roles_required('admin')
def protocol(version_id):
    version=db.get_or_404(VersiKonfigurasi,version_id)
    form=ProtocolForm()
    if form.validate_on_submit():
        try:
            approve_protocol(version,current_user,form.reference.data,form.semester.data,form.scholarship.data)
            db.session.commit();flash('Protokol disahkan oleh Admin; konfigurasi bobot/kuota tetap tahap terpisah.')
            return redirect(url_for('configuration.version_detail',version_id=version_id))
        except ValueError as error:db.session.rollback();flash(str(error))
    return render_template('research/protocol.html',version=version,form=form)

@bp.post('/alternatif/<int:alternative_id>/verifikasi/<int:version_id>')
@roles_required('penilai')
def verify(alternative_id,version_id):
    if not FlaskForm().validate_on_submit():abort(400)
    a=db.get_or_404(Alternatif,alternative_id);v=db.get_or_404(VersiKonfigurasi,version_id)
    try:
        verify_research(a,v,current_user);db.session.commit();flash('Keanggotaan penelitian diverifikasi; bukan kelulusan administrasi beasiswa.')
    except ValueError as error:db.session.rollback();flash(str(error))
    return redirect(url_for('evaluation.detail',id_alternatif=alternative_id))
