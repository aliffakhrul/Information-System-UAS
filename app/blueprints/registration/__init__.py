from flask import Blueprint,render_template,request,redirect,url_for,flash,abort,send_file
from flask_login import current_user
from flask_wtf import FlaskForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Alternatif,PeriodeSeleksi,VersiKonfigurasi,BobotPeriode,SkalaPenilaian,DokumenPendaftaran,Persyaratan
from app.forms.registration import ProfileForm,UploadForm,VerificationForm,RequirementForm
from app.services.access_service import roles_required
from app.services.registration_service import active_version,save_profile,save_answers
from app.services.document_service import store_document,safe_document_path,document_summary,verify_document

bp=Blueprint('registration',__name__,url_prefix='/pendaftaran')


def own(alternative_id):
    alternative=db.get_or_404(Alternatif,alternative_id)
    if alternative.id_user!=current_user.id_user:
        abort(404)
    return alternative

@bp.get('/')
@roles_required('mahasiswa')
def index():
    periods=db.session.scalars(select(PeriodeSeleksi).where(PeriodeSeleksi.status=='aktif',PeriodeSeleksi.mode=='selection')).all()
    history=db.session.scalars(select(Alternatif).where(Alternatif.id_user==current_user.id_user).order_by(Alternatif.id_alternatif.desc())).all()
    return render_template('registration/index.html',periods=periods,history=history)

@bp.route('/periode/<int:period_id>',methods=['GET','POST'])
@roles_required('mahasiswa')
def profile(period_id):
    period=db.get_or_404(PeriodeSeleksi,period_id)
    alternative=db.session.scalar(select(Alternatif).where(Alternatif.id_periode==period_id,Alternatif.id_user==current_user.id_user))
    form=ProfileForm(obj=alternative)
    if request.method=='GET' and alternative:
        form.aktif.data={True:'ya',False:'tidak',None:''}[alternative.aktif]
        form.rumpun.data=alternative.rumpun or ''
        form.status_beasiswa.data=alternative.status_beasiswa or ''
    if form.validate_on_submit():
        try:
            alternative=save_profile(period,current_user,form,alternative)
            return redirect(url_for('registration.detail',alternative_id=alternative.id_alternatif))
        except (ValueError,IntegrityError) as error:
            db.session.rollback();flash(str(error) if isinstance(error,ValueError) else 'Pendaftaran periode ini sudah ada.')
    return render_template('registration/form.html',title='Profil pendaftaran · '+period.nama_periode,form=form)

@bp.get('/<int:alternative_id>')
@roles_required('mahasiswa')
def detail(alternative_id):
    alternative=own(alternative_id)
    requirements,docs,latest=document_summary(alternative)
    return render_template('registration/detail.html',alternative=alternative,requirements=requirements,docs=docs,latest=latest)

@bp.route('/<int:alternative_id>/kriteria',methods=['GET','POST'])
@roles_required('mahasiswa')
def answers(alternative_id):
    alternative=own(alternative_id)
    version=active_version(alternative.id_periode)
    if not version or alternative.periode.status!='aktif':abort(409)
    weights=db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi==version.id_versi).order_by(BobotPeriode.id_bobot)).all()
    form=FlaskForm()
    if form.validate_on_submit():
        try:
            choices={w.id_bobot:int(request.form.get(f'scale_{w.id_bobot}','0')) for w in weights}
            raw={w.id_bobot:request.form.get(f'raw_{w.id_bobot}','') for w in weights}
            save_answers(alternative,version,choices,raw,current_user)
            flash('Jawaban tersimpan sebagai pengajuan, belum merupakan verifikasi penilai.')
            return redirect(url_for('registration.detail',alternative_id=alternative_id))
        except ValueError as error:db.session.rollback();flash(str(error))
    return render_template('registration/answers.html',alternative=alternative,weights=weights,form=form,version=version)

@bp.route('/<int:alternative_id>/upload',methods=['GET','POST'])
@roles_required('mahasiswa')
def upload(alternative_id):
    alternative=own(alternative_id)
    if alternative.periode.status!='aktif':abort(409)
    if db.session.scalar(select(VersiKonfigurasi.id_versi).where(VersiKonfigurasi.id_periode==alternative.id_periode,VersiKonfigurasi.status=='disahkan')):abort(409)
    form=UploadForm()
    requirements,_,_=document_summary(alternative)
    from wtforms.fields.choices import SelectChoice
    form.id_syarat.choices=[SelectChoice(str(s.id_syarat),s.nama_syarat) for s in requirements]
    if form.validate_on_submit():
        try:
            store_document(alternative,form.id_syarat.data,form.berkas.data)
            flash('Dokumen tersimpan privat dan menunggu pemeriksaan.')
            return redirect(url_for('registration.detail',alternative_id=alternative_id))
        except ValueError as error:flash(str(error))
    return render_template('registration/form.html',title='Unggah persyaratan',form=form,upload=True)

@bp.get('/dokumen/<int:document_id>/download')
@roles_required('mahasiswa','penilai')
def download(document_id):
    document=db.get_or_404(DokumenPendaftaran,document_id)
    if current_user.role=='mahasiswa' and document.alternatif.id_user!=current_user.id_user:abort(404)
    path=safe_document_path(document)
    response=send_file(path,as_attachment=True,download_name=f'dokumen-{document_id}'+path.suffix)
    response.headers['Cache-Control']='no-store, private'
    return response

@bp.route('/dokumen/<int:document_id>/verifikasi',methods=['GET','POST'])
@roles_required('penilai')
def verify(document_id):
    document=db.get_or_404(DokumenPendaftaran,document_id)
    form=VerificationForm(catatan=document.catatan)
    if form.validate_on_submit():
        try:
            verify_document(document,form.status.data,form.catatan.data or '')
            flash('Verifikasi disimpan. Kelayakan administrasi diperiksa terpisah.')
            return redirect(url_for('registration.queue'))
        except ValueError as error:flash(str(error))
    return render_template('registration/form.html',title='Verifikasi dokumen',form=form,document=document)

@bp.get('/verifikasi')
@roles_required('penilai')
def queue():
    page=db.paginate(select(DokumenPendaftaran).order_by(DokumenPendaftaran.id_dokumen.desc()),per_page=20,max_per_page=50)
    return render_template('registration/queue.html',page=page)

@bp.route('/persyaratan/<int:period_id>',methods=['GET','POST'])
@roles_required('admin')
def requirements(period_id):
    period=db.get_or_404(PeriodeSeleksi,period_id)
    form=RequirementForm()
    if form.validate_on_submit():
        if period.status!='draft':abort(409)
        db.session.add(Persyaratan(id_periode=period_id,nama_syarat=form.nama_syarat.data.strip(),wajib=form.wajib.data))
        db.session.commit()
        return redirect(url_for('registration.requirements',period_id=period_id))
    rows=db.session.scalars(select(Persyaratan).where(Persyaratan.id_periode==period_id)).all()
    return render_template('registration/form.html',title='Persyaratan · '+period.nama_periode,form=form,requirements=rows)
