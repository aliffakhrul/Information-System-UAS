"""Survey adapter. Unknown values stay unknown; scales belong to the supplied version."""
import re
from decimal import Decimal, InvalidOperation

FIELDS=('consent','fakultas','prodi','semester','status_beasiswa','ipk','penghasilan','tanggungan','prestasi','organisasi','aktif','rumpun')
REQUIRED=FIELDS[:10]


def text(value):
    return '' if value is None else ' '.join(str(value).strip().split())


def norm(value):
    return text(value).casefold()


def number(value):
    try:
        value=Decimal(text(value).replace(',','.'))
        return value if value.is_finite() else None
    except InvalidOperation:
        return None


INCOME={
 'kurang dari rp1.000.000':(None,'1000000'),
 'rp1.000.000 – kurang dari rp2.000.000':('1000000','2000000'),
 'rp2.000.000 – kurang dari rp3.000.000':('2000000','3000000'),
 'rp3.000.000 – kurang dari rp4.000.000':('3000000','4000000'),
 'rp4.000.000 atau lebih':('4000000',None),
}
CATEGORY={
 'C4':{'tingkat regional/provinsi':'regional','tingkat nasional/internasional':'nasional','tingkat fakultas':'fakultas','tingkat universitas':'universitas','belum memiliki prestasi':'tidak ada'},
 'C5':{'pengurus / koordinator divisi':'divisi','anggota pasif':'pasif','anggota aktif':'aktif','tidak mengikuti':'tidak ada','pengurus inti (ketua / wakil / sekretaris / bendahara)':'inti'},
}


def transform(code, raw, scales):
    value=norm(raw)
    matches=[]
    if code in CATEGORY:
        label=CATEGORY[code].get(value,value)
        matches=[s for s in scales if norm(s.deskripsi)==label]
    elif code=='C2' and value in INCOME:
        lo,hi=INCOME[value]
        matches=[s for s in scales if s.batas_bawah==(Decimal(lo) if lo else None) and s.batas_atas==(Decimal(hi) if hi else None) and not s.batas_atas_inklusif]
    else:
        if code=='C3':
            value={'1 orang atau kurang':'1','2 orang':'2','3 orang':'3','4 orang':'4','5 orang atau lebih':'5'}.get(value,value)
        value=number(value)
        if value is not None and value>=0:
            for s in scales:
                if s.batas_bawah is None and s.batas_atas is None:
                    continue
                if (s.batas_bawah is None or value>=s.batas_bawah) and (s.batas_atas is None or value<s.batas_atas or (s.batas_atas_inklusif and value==s.batas_atas)):
                    matches.append(s)
    return {'scale_id':matches[0].id_skala,'score':matches[0].skor} if len(matches)==1 else None


def clean_row(raw,version):
    data={key:text(raw.get(key)) for key in FIELDS}
    reasons=[]
    consent=norm(data['consent']) in {'ya','ya, saya bersedia','setuju','bersedia'}
    missing=[key for key in REQUIRED if not data[key]]
    semester=number(data['semester']);ipk=number(data['ipk'])
    if semester is None or semester!=semester.to_integral_value() or semester<=0: missing.append('semester_invalid')
    if ipk is None or not 0<=ipk<=4 or ipk!=ipk.quantize(Decimal('.01')): missing.append('ipk_invalid')
    if len(data['fakultas'])>100 or len(data['prodi'])>100: missing.append('profile_too_long')
    scholarship={'belum pernah menerima beasiswa':'belum','pernah menerima, tetapi sudah tidak menerima':'pernah','sedang menerima beasiswa':'sedang','belum':'belum','pernah':'pernah','sedang':'sedang'}.get(norm(data['status_beasiswa']))
    active={'ya':True,'aktif':True,'1':True,'tidak':False,'tidak aktif':False,'0':False}.get(norm(data['aktif']))
    group=norm(data['rumpun']) if norm(data['rumpun']) in {'saintek','soshum'} else None
    scores={weight.kriteria.kode:None for weight in version.bobot_periode}
    for weight in version.bobot_periode:
        code=weight.kriteria.kode
        field={'C1':'ipk','C2':'penghasilan','C3':'tanggungan','C4':'prestasi','C5':'organisasi'}.get(code)
        if field: scores[code]=transform(code,data[field],weight.skala_penilaian)
    if not consent: status='consent_rejected';reasons.append('consent_not_granted')
    elif missing: status='incomplete';reasons.extend(sorted(set(missing)))
    elif not 3<=semester<=7 or scholarship=='sedang' or active is False:
        status='excluded_administration';reasons.append('known_administrative_ineligibility')
    else:
        status='needs_verification'
        if active is None: reasons.append('active_unverified')
        if group is None: reasons.append('rumpun_unverified')
        if scholarship is None: reasons.append('scholarship_unverified')
        reasons.extend('unknown_'+code for code,value in scores.items() if value is None)
        if group and ipk < (version.ipk_saintek if group=='saintek' else version.ipk_soshum):
            status='excluded_administration';reasons.append('ipk_below_version_requirement')
        if not reasons: reasons.append('manual_administration_required')
    return {'status':status,'reasons':reasons,'scores':scores,'complete':not missing and all(value is not None for value in scores.values()),'consent':consent,
            'profile':{'fakultas':data['fakultas'],'prodi':data['prodi'],'semester':int(semester) if semester is not None and semester==semester.to_integral_value() else None,'ipk':str(ipk) if ipk is not None else None,'aktif':active,'rumpun':group,'status_beasiswa':scholarship}}
