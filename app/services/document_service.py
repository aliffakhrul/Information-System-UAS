from pathlib import Path
import secrets
from flask import current_app, abort
from sqlalchemy import select
from app.extensions import db
from app.models import DokumenPendaftaran, Persyaratan

MAX_DOCUMENT_BYTES=5*1024*1024


def private_root():
    path=Path(current_app.config.get('PRIVATE_UPLOAD_ROOT',Path(current_app.instance_path)/'uploads')).resolve()
    path.mkdir(parents=True,exist_ok=True)
    return path


def store_document(alternative, requirement_id, storage):
    requirement=db.session.get(Persyaratan,requirement_id)
    if not requirement or requirement.id_periode!=alternative.id_periode:
        raise ValueError('Persyaratan tidak sesuai periode pendaftaran.')
    if alternative.status_administrasi=='lolos':
        raise ValueError('Berkas pendaftaran yang telah lolos dikunci.')
    extension=Path(storage.filename or '').suffix.lower()
    data=storage.stream.read(MAX_DOCUMENT_BYTES+1)
    signatures={'.pdf':data.startswith(b'%PDF-'),'.png':data.startswith(b'\x89PNG\r\n\x1a\n'),'.jpg':data.startswith(b'\xff\xd8\xff'),'.jpeg':data.startswith(b'\xff\xd8\xff')}
    if not data or len(data)>MAX_DOCUMENT_BYTES or not signatures.get(extension,False):
        raise ValueError('Berkas harus PDF/JPG/PNG yang valid, maksimal 5 MB.')
    # Signature screening is NOT antivirus or complete file-content validation.
    name=secrets.token_hex(24)+extension
    destination=private_root()/name
    try:
        with destination.open('xb') as output:
            output.write(data)
        document=DokumenPendaftaran(id_alternatif=alternative.id_alternatif,id_syarat=requirement_id,
            lokasi_privat=name,status_verifikasi='belum_diverifikasi')
        db.session.add(document)
        alternative.status_administrasi='belum_diverifikasi'
        db.session.commit()
    except Exception:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        raise
    return document


def safe_document_path(document):
    root=private_root()
    path=(root/document.lokasi_privat).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        abort(404)
    return path


def document_summary(alternative):
    requirements=db.session.scalars(select(Persyaratan).where(Persyaratan.id_periode==alternative.id_periode).order_by(Persyaratan.id_syarat)).all()
    docs=db.session.scalars(select(DokumenPendaftaran).where(DokumenPendaftaran.id_alternatif==alternative.id_alternatif).order_by(DokumenPendaftaran.id_dokumen)).all()
    latest={d.id_syarat:d for d in docs}
    return requirements,docs,latest


def verify_document(document,status,note):
    if status not in {'valid','tidak_valid'}:
        raise ValueError('Status verifikasi tidak valid.')
    if status=='tidak_valid' and not note.strip():
        raise ValueError('Catatan perbaikan wajib diisi saat menolak dokumen.')
    alternative=document.alternatif
    from app.models import ProsesWP,VersiKonfigurasi
    frozen=db.session.scalar(select(VersiKonfigurasi.id_versi).where(VersiKonfigurasi.id_periode==alternative.id_periode,VersiKonfigurasi.status=='disahkan'))
    if frozen:
        raise ValueError('Verifikasi dikunci karena konfigurasi periode telah disahkan.')
    document.status_verifikasi=status
    document.catatan=note.strip()
    # Document acceptance is NOT administrative eligibility.
    if status=='tidak_valid':
        alternative.status_administrasi='perlu_perbaikan'
    elif alternative.status_administrasi=='perlu_perbaikan':
        other_invalid=db.session.scalar(select(DokumenPendaftaran.id_dokumen).where(
            DokumenPendaftaran.id_alternatif==alternative.id_alternatif,
            DokumenPendaftaran.id_dokumen!=document.id_dokumen,
            DokumenPendaftaran.status_verifikasi=='tidak_valid',
        ).limit(1))
        if other_invalid is None:
            alternative.status_administrasi='belum_diverifikasi'
    db.session.commit()
