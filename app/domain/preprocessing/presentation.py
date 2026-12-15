"""Explicit preview protocol; never grants administrative eligibility."""
from collections import Counter
LABELS={'consent':'Persetujuan Responden','fakultas':'Fakultas','prodi':'Program Studi','semester':'Semester','status_beasiswa':'Status Penerimaan Beasiswa','ipk':'IPK Terakhir','penghasilan':'Penghasilan Orang Tua','tanggungan':'Jumlah Tanggungan Keluarga','prestasi':'Prestasi','organisasi':'Keaktifan Organisasi','aktif':'Status Mahasiswa Aktif','rumpun':'Rumpun Ilmu'}
REASONS={'active_unverified':'Status mahasiswa aktif belum diketahui','rumpun_unverified':'Rumpun ilmu belum diketahui','scholarship_unverified':'Status beasiswa belum diketahui','consent_not_granted':'Tidak memberikan persetujuan','known_administrative_ineligibility':'Tidak memenuhi syarat administratif yang diketahui','unknown_C2':'Penghasilan tidak diketahui atau kategori tidak valid','manual_administration_required':'Pemeriksaan administrasi manual diperlukan','ipk_below_version_requirement':'IPK di bawah syarat seleksi'}


def reason_label(reason):
    if reason in REASONS:return REASONS[reason]
    if reason.startswith('unknown_C'):return 'Kategori '+reason.removeprefix('unknown_')+' belum valid'
    return LABELS.get(reason,reason.replace('_',' ').capitalize())


def recommend(headers):
    aliases={'consent':['bersedia menjadi responden','consent'],'ipk':['ipk'],'penghasilan':['penghasilan'],'tanggungan':['tanggungan'],'prestasi':['prestasi'],'organisasi':['organisasi'],'status_beasiswa':['status penerimaan beasiswa','status_beasiswa'],'fakultas':['fakultas'],'prodi':['program studi','prodi'],'semester':['semester'],'aktif':['status mahasiswa aktif'],'rumpun':['rumpun']}
    result={};used=set()
    for key,terms in aliases.items():
        matches=[i for i,h in enumerate(headers) if any(t in str(h).strip().casefold() for t in terms)]
        if len(matches)==1 and matches[0] not in used:result[key]=matches[0];used.add(matches[0])
    return result


def view_manifest(manifest,mode='selection',rules=None):
    import copy
    output=copy.deepcopy(manifest)
    if mode not in {'selection','research'}:raise ValueError('Mode tidak valid.')
    rules=rules or {}
    for key in rules:
        if key not in {'semester','scholarship'}:raise ValueError('Aturan inklusi tidak dikenal.')
    for row in output['rows']:
        row['selection_status']=row['status']
        reasons=list(row['reasons'])
        p=row['profile']
        if row['consent']:
            if p['semester'] is not None and not 3<=p['semester']<=7:reasons.append('semester_outside')
            if p['status_beasiswa']=='sedang':reasons.append('active_scholarship')
        if mode=='research':
            reasons=[]
            if not row['consent']:reasons.append('consent_not_granted')
            elif not row['complete']:
                reasons.extend('unknown_'+code for code,value in row['scores'].items() if value is None)
                if not reasons:reasons.append('missing_or_invalid_fields')
            if row['consent'] and rules.get('semester') and (p['semester'] is None or not 3<=p['semester']<=7):reasons.append('semester_outside')
            if row['consent'] and rules.get('scholarship') and p['status_beasiswa'] not in {'belum','pernah'}:reasons.append('active_scholarship')
            row['status']='research_candidate' if not reasons else 'consent_rejected' if not row['consent'] else 'research_excluded'
            row['administrative_unknown']=[key for key in ['aktif','rumpun'] if p[key] is None]
        for code,value in row['scores'].items():
            if row['consent'] and value is None:reasons.append('unknown_'+code)
        row['reasons']=sorted(set(reasons))
    counts=Counter(r['status'] for r in output['rows'])
    output['display_counts']={'total':len(output['rows']),'consented':sum(r['consent'] for r in output['rows']),'complete':sum(r['consent'] and r['complete'] for r in output['rows']),'incomplete':sum(r['consent'] and not r['complete'] for r in output['rows']),'needs_verification':sum(r['status']=='needs_verification' for r in output['rows']),'excluded':sum(r['status'] in {'consent_rejected','excluded_administration','research_excluded'} for r in output['rows']),'ready':sum(r['status']=='research_candidate' if mode=='research' else r['status']=='needs_verification' and r['complete'] for r in output['rows']),'duplicates':sum(r['duplicate_of'] is not None for r in output['rows'])}
    output['reason_counts']=dict(Counter(reason for r in output['rows'] for reason in r['reasons']))
    output['mode']=mode;output['rules']=rules;output['approved']=False
    return output
