"""Private, bounded imports. Only confirm_import commits; previews never write DB rows.

Manifest is a private audit/recovery journal, not a scoring source for WP.
A prepared journal survives interruption; deterministic alternative codes reconcile
an uncertain commit on retry. No score or student account is ever created here.
"""
import csv
import hashlib
import io
import json
import os
import re
import uuid
import zipfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from flask import current_app
from sqlalchemy import select
from app.extensions import db
from app.models import Alternatif, VersiKonfigurasi
from app.services.assessment_service import assert_period_mutable
from app.domain.preprocessing.cleaning import FIELDS, REQUIRED, clean_row, text

MAX_BYTES=8*1024*1024
MAX_ROWS=10000
MAX_COLUMNS=128
MAX_CELLS=250000


def root():
    path=Path(current_app.config.get('IMPORT_ROOT',Path(current_app.instance_path)/'imports')).resolve()
    static=Path(current_app.static_folder).resolve()
    if path==static or static in path.parents:
        raise ValueError('IMPORT_ROOT wajib berada di luar folder statis.')
    path.mkdir(parents=True,exist_ok=True,mode=0o700)
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path,value):
    temporary=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temporary.open('x',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,default=str);f.flush();os.fsync(f.fileno())
        os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def lock(key):
    path=root()/(key+'.lock')
    try: fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError: raise ValueError('Impor sedang diproses; jika proses terhenti, administrator perlu meninjau lock privat.')
    try:
        os.write(fd,str(os.getpid()).encode());os.close(fd)
        yield
    finally: path.unlink(missing_ok=True)


def read_private(identifier,kind,owner):
    if not re.fullmatch('[a-f0-9]{64}',str(identifier)):
        raise ValueError('Identitas impor tidak valid.')
    path=root()/(identifier+'.'+kind+'.json')
    try: value=json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError,json.JSONDecodeError): raise ValueError('Impor tidak ditemukan atau manifest rusak.')
    if str(value['owner'])!=str(owner): raise ValueError('Impor tidak ditemukan.')
    return value


def load_manifest(identifier,owner):
    return read_private(identifier,'manifest',owner)


def table(data,extension,worksheet=None):
    if extension=='.csv':
        try:
            decoded=data.decode('utf-8-sig')
            try: dialect=csv.Sniffer().sniff(decoded[:8192],delimiters=',;\t')
            except csv.Error: dialect=csv.excel
            values=csv.reader(io.StringIO(decoded),dialect)
            return ['CSV'],bounded_rows(values)
        except (UnicodeError,csv.Error): raise ValueError('CSV harus UTF-8 dan terstruktur valid.')
    from openpyxl import load_workbook
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members=archive.infolist()
            if len(members)>1000 or sum(m.file_size for m in members)>50*1024*1024 or any(m.flag_bits&1 for m in members):
                raise ValueError('Arsip Excel melewati batas ekspansi atau terenkripsi.')
        workbook=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            names=workbook.sheetnames
            if worksheet is not None and worksheet not in names: raise ValueError('Worksheet tidak ditemukan.')
            sheet=workbook[worksheet or names[0]]
            return names,bounded_rows(sheet.iter_rows(values_only=True))
        finally: workbook.close()
    except (zipfile.BadZipFile,KeyError,TypeError,EOFError,OSError): raise ValueError('Excel tidak valid.')


def bounded_rows(values):
    rows=[];cells=0
    for row in values:
        if len(rows)>=MAX_ROWS+1 or len(row)>MAX_COLUMNS: raise ValueError('Batas 10000 baris / 128 kolom terlampaui.')
        cells+=len(row)
        if cells>MAX_CELLS: raise ValueError('Batas sel terlampaui.')
        cleaned=[text(v) for v in row]
        if any(len(v)>10000 for v in cleaned): raise ValueError('Nilai sel terlalu panjang.')
        rows.append(cleaned)
    return rows


def inspect_upload(data,filename,owner):
    extension=Path(filename or '').suffix.lower()
    if extension not in {'.xlsx','.csv'} or not data or len(data)>MAX_BYTES:
        raise ValueError('Unggah Excel .xlsx / CSV UTF-8, maksimal 8 MB.')
    names,_=table(data,extension)
    identifier=digest(str(owner).encode()+data)
    with lock('upload-'+identifier):
        blob=root()/(identifier+'.source')
        if not blob.exists():
            temporary=blob.with_suffix('.tmp');temporary.write_bytes(data);os.replace(temporary,blob)
        atomic(root()/(identifier+'.upload.json'),{'owner':owner,'extension':extension,'source_sha256':digest(data),'worksheets':names})
    return {'upload_id':identifier,'worksheets':names}


def upload_headers(identifier,worksheet,header_row,owner):
    metadata=read_private(identifier,'upload',owner)
    if worksheet not in metadata['worksheets']: raise ValueError('Worksheet tidak ditemukan.')
    data=(root()/(identifier+'.source')).read_bytes()
    if digest(data)!=metadata['source_sha256']: raise ValueError('Hash sumber tidak sesuai.')
    _,rows=table(data,metadata['extension'],worksheet)
    if not isinstance(header_row,int) or not 1<=header_row<=min(100,len(rows)): raise ValueError('Baris header tidak valid.')
    return rows[header_row-1],rows,metadata


def configuration_hash(version):
    values=[str(version.ipk_saintek),str(version.ipk_soshum)]
    for weight in sorted(version.bobot_periode,key=lambda w:w.id_bobot):
        values.append([weight.kriteria.kode,str(weight.bobot),[(s.id_skala,s.skor,s.deskripsi,str(s.batas_bawah),str(s.batas_atas),s.batas_atas_inklusif) for s in sorted(weight.skala_penilaian,key=lambda s:s.id_skala)]])
    return digest(json.dumps(values).encode())


def preview_import(identifier,worksheet,header_row,mapping,version_id,owner):
    headers,rows,metadata=upload_headers(identifier,worksheet,header_row,owner)
    if not isinstance(mapping,dict) or not set(REQUIRED)<=mapping.keys() or not set(mapping)<=set(FIELDS): raise ValueError('Pemetaan kolom wajib belum lengkap.')
    if any(type(i) is not int or not 0<=i<len(headers) for i in mapping.values()) or len(set(mapping.values()))!=len(mapping): raise ValueError('Pemetaan kolom tidak valid atau ganda.')
    version=db.session.get(VersiKonfigurasi,version_id)
    if version is None: raise ValueError('Versi tidak ditemukan.')
    assert_period_mutable(version.id_periode)
    key=digest(f"{metadata['source_sha256']}:{version.id_periode}:{worksheet}".encode())
    path=root()/(key+'.manifest.json')
    with lock('period-'+str(version.id_periode)):
        if path.exists():
            existing=load_manifest(key,owner)
            if existing['mapping']!=mapping or existing['header_row']!=header_row or existing['version_id']!=version.id_versi:
                raise ValueError('Sumber/worksheet ini sudah memiliki manifest dengan pemetaan atau versi berbeda.')
            return existing
        result=[];seen={}
        for index,row in enumerate(rows[header_row:],header_row+1):
            if not any(row): continue
            raw={field:row[column] if column<len(row) else '' for field,column in mapping.items()}
            transformed=clean_row(raw,version)
            fingerprint=digest(json.dumps(raw,sort_keys=True,ensure_ascii=False).encode())
            entry={'source_row':index,'raw':raw,'raw_cells':row,'duplicate_of':seen.get(fingerprint),**transformed}
            seen.setdefault(fingerprint,index);result.append(entry)
        counts=dict(Counter(r['status'] for r in result))
        counts.update(total=len(result),complete_candidates=sum(r['consent'] and r['complete'] for r in result),importable=sum(r['status']=='needs_verification' and r['complete'] for r in result),duplicate_indications=sum(r['duplicate_of'] is not None for r in result),verified=0)
        manifest={'manifest_id':key,'owner':owner,'source_sha256':metadata['source_sha256'],'upload_id':identifier,'worksheet':worksheet,'header_row':header_row,'headers':headers,'mapping':mapping,'period_id':version.id_periode,'version_id':version.id_versi,'configuration_hash':configuration_hash(version),'state':'preview','counts':counts,'rows':result,'alternative_ids':[]}
        atomic(path,manifest)
        return manifest


def confirm_import(identifier,owner):
    manifest=load_manifest(identifier,owner)
    version=db.session.get(VersiKonfigurasi,manifest['version_id'])
    if version.periode.mode!='selection':raise ValueError('Gunakan konfirmasi penelitian dengan protokol sah.')
    with lock('period-'+str(manifest['period_id'])):
        manifest=load_manifest(identifier,owner)
        assert_period_mutable(manifest['period_id'])
        path=root()/(identifier+'.manifest.json')
        if manifest['state']=='confirmed':
            if any(db.session.get(Alternatif,i) is None for i in manifest['alternative_ids']): raise ValueError('Manifest dan database tidak konsisten; perlu rekonsiliasi administrator.')
            return manifest
        version=db.session.get(VersiKonfigurasi,manifest['version_id'])
        if version is None or configuration_hash(version)!=manifest['configuration_hash']:
            raise ValueError('Konfigurasi telah berubah; administrator harus membatalkan manifest lama dan meninjau pratinjau ulang.')
        manifest['state']='applying';atomic(path,manifest)
        ids=[]
        try:
            for row in manifest['rows']:
                if row['status']!='needs_verification' or not row['complete']: continue
                code='I'+identifier[:20]+'-'+str(row['source_row'])
                alternative=db.session.scalar(select(Alternatif).where(Alternatif.id_periode==manifest['period_id'],Alternatif.kode_alternatif==code))
                if alternative is None:
                    alternative=Alternatif(id_periode=manifest['period_id'],kode_alternatif=code,sumber='survei',id_user=None,status_administrasi='belum_diverifikasi',**row['profile'])
                    db.session.add(alternative);db.session.flush()
                elif alternative.sumber!='survei' or alternative.id_user is not None:
                    raise ValueError('Kode impor bertabrakan; rekonsiliasi administrator diperlukan.')
                ids.append(alternative.id_alternatif)
                row['alternative_id']=alternative.id_alternatif
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        manifest.update(state='confirmed',alternative_ids=ids)
        atomic(path,manifest)
        return manifest
