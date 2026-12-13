"""Research imports: flush only; caller owns commit/rollback and private audit."""
import copy
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from sqlalchemy import select
from app.extensions import db
from app.models import Alternatif, PeriodeSeleksi, VersiKonfigurasi, User
from app.domain.preprocessing.cleaning import clean_row, text
from app.domain.preprocessing.presentation import view_manifest
from app.services.preprocessing_service import configuration_hash


def _protocol(manifest, version):
    if getattr(version.periode, 'mode', None) != 'research':
        raise ValueError('Impor hanya untuk periode research.')
    if version.periode.status == 'ditutup' or version.status != 'draft':
        raise ValueError('Periode harus terbuka dan versi research harus draft.')
    if not (version.protocol_approved_by and version.protocol_approved_at and text(version.protocol_reference)):
        raise ValueError('Protokol research belum disetujui secara lengkap.')
    rules = version.inclusion_policy
    if not isinstance(rules, dict) or set(rules) - {'semester', 'scholarship','consent','complete_criteria','duplicate_review'} or any(type(v) is not bool for v in rules.values()) or any(rules.get(k) is not True for k in ['consent','complete_criteria','duplicate_review']):
        raise ValueError('Kebijakan inklusi protokol tidak valid.')
    if manifest.get('period_id') != version.id_periode or manifest.get('version_id') != version.id_versi:
        raise ValueError('Periode/versi manifest tidak sesuai.')
    if manifest.get('configuration_hash') != configuration_hash(version):
        raise ValueError('Konfigurasi berubah; buat pratinjau ulang.')
    return {key:rules.get(key,False) for key in ['semester','scholarship']}


def _timestamp(value):
    value = text(value)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if 'T' not in value and ' ' not in value:
            return None
    except ValueError:
        possibilities = set()
        for fmt in ('%d/%m/%Y %H:%M:%S', '%m/%d/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%m/%d/%Y %H:%M'):
            try:
                possibilities.add(datetime.strptime(value, fmt))
            except ValueError:
                pass
        if len(possibilities) != 1:
            return None
        parsed = possibilities.pop()
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.isoformat(timespec='microseconds')


def _response_hash(raw):
    normalized = {str(k): text(v) for k, v in raw.items()}
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def review_research(manifest, version):
    """Read-only copied rows with identity_status and duplicate_review_required."""
    if getattr(version.periode, 'mode', None) != 'research':
        raise ValueError('Impor hanya untuk periode research.')
    with db.session.no_autoflush:
        return _review_rows(manifest, version, locking=False)


def _review_rows(manifest, version, locking=False):
    rules = _protocol(manifest, version)
    prepared = copy.deepcopy(manifest)
    for row in prepared['rows']:
        row.update(clean_row(row['raw'], version))
        row.setdefault('duplicate_of', None)
    rows = view_manifest(prepared, mode='research', rules=rules)['rows']
    statement = select(Alternatif).where(Alternatif.id_periode == version.id_periode)
    if locking:
        # Current read, not an older MariaDB REPEATABLE READ snapshot.
        statement = statement.with_for_update().execution_options(populate_existing=True)
    existing = db.session.scalars(statement).all()
    by_key = {a.research_source_key: a for a in existing if a.research_source_key}
    by_code = {a.kode_alternatif: a for a in existing}
    by_response = {}
    for alternative in existing:
        if alternative.research_response_hash:
            by_response.setdefault(alternative.research_response_hash, []).append(alternative)
    for row in rows:
        cells = row.get('raw_cells') or []
        stamp = _timestamp(cells[0]) if cells else None
        row['research_source_key'] = hashlib.sha256(stamp.encode()).hexdigest() if stamp else None
        row['research_response_hash'] = _response_hash(row['raw'])
    keys = Counter(r['research_source_key'] for r in rows if r['research_source_key'])
    responses = Counter(r['research_response_hash'] for r in rows)
    for row in rows:
        key, response = row['research_source_key'], row['research_response_hash']
        alternative = by_key.get(key)
        row['alternative_id'] = alternative.id_alternatif if alternative else None
        if key is None:
            identity = 'identity_required'
        elif keys[key] > 1:
            identity = 'source_key_conflict'
        elif alternative:
            identity = 'existing' if alternative.research_response_hash == response else 'response_conflict'
            if alternative.sumber != 'survei' or alternative.id_user is not None:
                identity = 'response_conflict'
        elif 'R' + key[:20] in by_code:
            identity = 'code_conflict'
        else:
            identity = 'new'
        similar = any(a.research_source_key != key for a in by_response.get(response, []))
        duplicate = bool(row.get('duplicate_of') is not None or responses[response] > 1 or similar)
        row.update(identity_status=identity, duplicate_status='review_required' if duplicate else 'none', duplicate_review_required=duplicate)
    return rows


def confirm_research(manifest, version, evaluator, reviewed_keys: set[str]):
    """Flush only. Unresolved conflicts block whole batch before writes.

    reviewed_keys = source-key hashes acknowledging distinct similar responses.
    Returned state research_applied is NOT a committed audit. Caller must rollback
    exceptions and only publish result after commit. No automatic scores/approval.
    """
    if not isinstance(reviewed_keys, set) or any(not isinstance(k, str) for k in reviewed_keys):
        raise ValueError('reviewed_keys harus berupa set identitas sumber.')
    period = db.session.scalar(select(PeriodeSeleksi).where(PeriodeSeleksi.id_periode == version.id_periode).with_for_update().execution_options(populate_existing=True))
    locked = db.session.scalar(select(VersiKonfigurasi).where(VersiKonfigurasi.id_versi == version.id_versi).with_for_update().execution_options(populate_existing=True))
    from app.services.assessment_service import assert_period_mutable
    assert_period_mutable(version.id_periode)
    if period is None or locked is None:
        raise ValueError('Periode/versi tidak ditemukan.')
    actor_id = getattr(evaluator, 'id_user', None)
    actor = db.session.get(User, actor_id) if actor_id else None
    if actor is None or not actor.is_active or actor.role not in {'admin', 'penilai'}:
        raise ValueError('Evaluator research tidak berwenang.')
    rows = _review_rows(manifest, locked, locking=True)
    result = copy.deepcopy(manifest)
    result.update(rows=rows, mode='research', alternative_ids=[], conflicts=[], reviewed_keys=sorted(reviewed_keys), state='research_blocked')
    for row in rows:
        if row['status'] != 'research_candidate':
            row['import_status'] = 'excluded'
            continue
        if row['identity_status'] not in {'new', 'existing'}:
            row['import_status'] = 'conflict'
        elif row['duplicate_review_required'] and row['research_source_key'] not in reviewed_keys and row['identity_status'] != 'existing':
            row['import_status'] = 'duplicate_review_required'
        else:
            row['import_status'] = 'pending'
        if row['import_status'] in {'conflict', 'duplicate_review_required'}:
            result['conflicts'].append(dict(source_row=row['source_row'], research_source_key=row['research_source_key'], reason=row['identity_status'] if row['import_status'] == 'conflict' else 'duplicate_review_required'))
    if result['conflicts']:
        result['counts'] = dict(Counter(r['import_status'] for r in rows))
        return result
    for row in rows:
        if row['import_status'] != 'pending':
            continue
        if row['identity_status'] == 'existing':
            row['import_status'] = 'skipped_existing'
        else:
            alternative = Alternatif(id_periode=locked.id_periode, kode_alternatif='R' + row['research_source_key'][:20], research_source_key=row['research_source_key'], research_response_hash=row['research_response_hash'], research_verified_by=None, research_verified_at=None, sumber='survei', id_user=None, status_administrasi='belum_diverifikasi', **row['profile'])
            db.session.add(alternative)
            db.session.flush()
            row['alternative_id'] = alternative.id_alternatif
            row['import_status'] = 'created'
        result['alternative_ids'].append(row['alternative_id'])
    result['state'] = 'research_applied'
    result['counts'] = dict(Counter(r['import_status'] for r in rows))
    return result

