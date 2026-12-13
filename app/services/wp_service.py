"""Atomic WP runs over explicit same-version evaluator assessment revisions."""
from decimal import Decimal
from sqlalchemy import select
from app.extensions import db
from app.models import (VersiKonfigurasi,BobotPeriode,SkalaPenilaian,Alternatif,
    Penilaian,User,ProsesWP,DetailProsesWP,HasilWP,Persyaratan,DokumenPendaftaran)

POLICIES={
    'penghasilan ASC, tanggungan DESC, kode_alternatif ASC':'income_dependents_code',
    'income_dependents_code':'income_dependents_code',
    'kode_alternatif ASC':'code', 'code':'code',
}


def configuration(version):
    weights=db.session.scalars(select(BobotPeriode).where(BobotPeriode.id_versi==version.id_versi).order_by(BobotPeriode.id_kriteria)).all()
    return weights,[{'id':w.id_kriteria,'code':w.kriteria.kode,'weight':w.bobot,'kind':w.kriteria.jenis} for w in weights]


def matrix(version):
    weights,criteria=configuration(version)
    if not weights:raise ValueError('Konfigurasi tidak memiliki kriteria aktif.')
    alternatives=db.session.scalars(select(Alternatif).where(Alternatif.id_periode==version.id_periode).order_by(Alternatif.kode_alternatif)).all()
    rows=[]
    for alternative in alternatives:
        assessments=db.session.scalars(select(Penilaian).join(SkalaPenilaian).join(BobotPeriode).join(User,Penilaian.id_user==User.id_user).where(
            Penilaian.id_alternatif==alternative.id_alternatif,BobotPeriode.id_versi==version.id_versi,
            User.role=='penilai').order_by(Penilaian.id_nilai)).all()
        latest={n.skala.id_bobot:n for n in assessments}
        reasons=[]
        if version.periode.mode=='research':
            from app.services.research_protocol_service import approved
            if not approved(version):reasons.append('Protokol penelitian belum disahkan')
            from app.services.research_protocol_service import membership_valid
            if not membership_valid(alternative,version):
                reasons.append('Keanggotaan kohort penelitian belum diverifikasi')
        else:
            if alternative.status_administrasi!='lolos':reasons.append('Administrasi belum lolos')
            if alternative.aktif is not True or alternative.rumpun is None or alternative.status_beasiswa not in {'belum','pernah'}:
                reasons.append('Atribut administratif belum sah/lengkap')
            if not 3<=alternative.semester<=7:reasons.append('Semester tidak memenuhi persyaratan')
            threshold=version.ipk_saintek if alternative.rumpun=='saintek' else version.ipk_soshum
            if alternative.ipk<threshold:reasons.append('IPK di bawah batas konfigurasi')
            requirements=db.session.scalars(select(Persyaratan).where(Persyaratan.id_periode==version.id_periode,Persyaratan.wajib.is_(True))).all()
            documents=db.session.scalars(select(DokumenPendaftaran).where(DokumenPendaftaran.id_alternatif==alternative.id_alternatif).order_by(DokumenPendaftaran.id_dokumen)).all()
            latest_docs={d.id_syarat:d for d in documents}
            if any(s.id_syarat not in latest_docs or latest_docs[s.id_syarat].status_verifikasi!='valid' for s in requirements):
                reasons.append('Dokumen wajib belum valid')
        if set(latest)!=set(w.id_bobot for w in weights):reasons.append('Penilaian final penilai belum lengkap pada versi ini')
        scores={w.kriteria.kode:latest[w.id_bobot].skala.skor for w in weights if w.id_bobot in latest}
        values={w.kriteria.kode:latest[w.id_bobot].jawaban_asli for w in weights if w.id_bobot in latest}
        rows.append({'alternative':alternative,'id':alternative.id_alternatif,'code':alternative.kode_alternatif,
            'scores':scores,'values':values,'assessment_ids':[latest[w.id_bobot].id_nilai for w in weights if w.id_bobot in latest],
            'eligible':not reasons,'reasons':reasons})
    return criteria,rows


def run_wp(version_id,evaluator,persist=False):
    from app.domain.wp.engine import calculate
    version=db.session.scalar(select(VersiKonfigurasi).where(VersiKonfigurasi.id_versi==version_id).with_for_update().execution_options(populate_existing=True))
    if version is None:raise ValueError('Versi konfigurasi tidak ditemukan.')
    if evaluator.role!='penilai' or not evaluator.is_active:raise ValueError('Penilai aktif diperlukan.')
    criteria,rows=matrix(version)
    selected=[r for r in rows if r['eligible']]
    if not selected:raise ValueError('Belum ada alternatif dengan administrasi dan penilaian final yang sah.')
    # Never silently shrink approved quota because a final assessment is missing.
    cohort=[r for r in rows if (r['alternative'].research_verified_by is not None if version.periode.mode=='research' else r['alternative'].status_administrasi=='lolos')]
    if version.status=='disahkan' and len(selected)!=len(cohort):
        raise ValueError('Kohort disahkan belum seluruhnya memiliki penilaian final sah.')
    policy=POLICIES.get(version.kebijakan_seri)
    if policy is None:raise ValueError('Kebijakan seri tidak dikenali. Gunakan aturan terstruktur yang diizinkan.')
    output=calculate(criteria,[{k:r[k] for k in ['id','code','scores']} for r in selected],version.persentase_kuota,tie_policy=policy)
    output['version_id']=version.id_versi
    output['mode']=version.periode.mode
    output['warning']='Target minimal 60 alternatif penelitian belum terpenuhi.' if version.periode.mode=='research' and len(selected)<60 else None
    output['simulation']=version.status!='disahkan'
    output['excluded']=[{'code':r['code'],'reasons':r['reasons']} for r in rows if not r['eligible']]
    if persist:
        if output['simulation']:raise ValueError('Draft hanya boleh disimulasikan; sahkan konfigurasi terlebih dahulu.')
        if output['quota']!=version.kuota:raise ValueError('Kuota/kohort tidak sesuai snapshot konfigurasi disahkan.')
        process=ProsesWP(id_versi=version.id_versi,id_user=evaluator.id_user)
        db.session.add(process);db.session.flush()
        for row in selected:
            for assessment_id in row['assessment_ids']:
                db.session.add(DetailProsesWP(id_proses=process.id_proses,id_nilai=assessment_id))
        for row in output['results']:
            db.session.add(HasilWP(id_proses=process.id_proses,id_alternatif=row['id'],
                vektor_s=row['vektor_s'],vektor_v=row['vektor_v'],ranking=row['ranking'],label=row['label']))
        # Private metadata supplements immutable relational configuration/input refs.
        # Prepare before commit; failed commits remove this orphan snapshot.
        from flask import current_app
        from pathlib import Path
        import json,hashlib,secrets
        root=Path(current_app.config.get('WP_SNAPSHOT_ROOT',Path(current_app.instance_path)/'wp_snapshots'))
        root.mkdir(parents=True,exist_ok=True)
        payload={'algorithm':'wp-log-v1','process_id':process.id_proses,'version_id':version.id_versi,
            'criteria':criteria,'mode':version.periode.mode,'protocol':version.inclusion_policy,'protocol_reference':version.protocol_reference,'quota_percent':str(version.persentase_kuota),'quota':output['quota'],
            'tie_policy':policy,'inputs':[{'id':r['id'],'code':r['code'],'scores':r['scores'],'assessment_ids':r['assessment_ids']} for r in selected],
            'excluded':output['excluded']}
        encoded=json.dumps(payload,sort_keys=True,default=str).encode('utf8')
        destination=root/f'{process.id_proses}.json'
        if destination.exists():raise ValueError('Snapshot proses sudah ada; jangan menimpa riwayat.')
        payload['sha256']=hashlib.sha256(encoded).hexdigest()
        with destination.open('x',encoding='utf8') as stream:
            json.dump(payload,stream,ensure_ascii=False,default=str)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback();destination.unlink(missing_ok=True);raise
        output['process_id']=process.id_proses
    return output


def historical_dataset(process):
    weights,criteria=configuration(process.versi)
    details=db.session.scalars(select(DetailProsesWP).where(DetailProsesWP.id_proses==process.id_proses)).all()
    by_alternative={}
    for detail in details:
        n=detail.penilaian
        by_alternative.setdefault(n.id_alternatif,{})[n.skala.bobot.kriteria.kode]=n.skala.skor
    results=db.session.scalars(select(HasilWP).where(HasilWP.id_proses==process.id_proses).order_by(HasilWP.ranking)).all()
    records=[]
    for result in results:
        scores=by_alternative.get(result.id_alternatif,{})
        if set(scores)!=set(c['code'] for c in criteria):raise ValueError('Snapshot penilaian historis tidak lengkap.')
        records.append({'code':result.alternatif.kode_alternatif,'scores':scores,'label':result.label,'result':result})
    from flask import current_app
    from pathlib import Path
    import json,hashlib
    root=Path(current_app.config.get('WP_SNAPSHOT_ROOT',Path(current_app.instance_path)/'wp_snapshots'))
    path=root/f'{process.id_proses}.json'
    if not path.is_file():raise ValueError('Snapshot privat proses tidak tersedia; riwayat perlu rekonsiliasi.')
    payload=json.loads(path.read_text(encoding='utf8'))
    checksum=payload.pop('sha256',None)
    if checksum!=hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode('utf8')).hexdigest():
        raise ValueError('Integritas snapshot proses tidak sesuai.')
    if payload['process_id']!=process.id_proses or payload['version_id']!=process.id_versi:
        raise ValueError('Referensi snapshot proses tidak sesuai.')
    if payload.get('mode','selection')!=process.versi.periode.mode or payload.get('protocol')!=process.versi.inclusion_policy or payload.get('protocol_reference')!=process.versi.protocol_reference:
        raise ValueError('Identitas mode/protokol snapshot tidak sesuai.')
    # Check immutable relational input selection against private manifest.
    expected={str(row['id']):set(row['assessment_ids']) for row in payload['inputs']}
    actual={}
    for detail in details:
        actual.setdefault(str(detail.penilaian.id_alternatif),set()).add(detail.id_nilai)
    if actual!=expected:
        raise ValueError('Snapshot pilihan penilaian berbeda dari riwayat relasional.')
    return criteria,records
