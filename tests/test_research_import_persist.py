"""Synthetic-only research import tests; MariaDB fixture owns rollback."""
from types import SimpleNamespace
import pytest
from test_mariadb import app, user, login, token


@pytest.mark.parametrize('stamp', ['', 'not-a-timestamp', '01/02/2026 10:00:00'])
def test_missing_or_ambiguous_identity_blocks(app, stamp):
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research()
    result = confirm_research(make_manifest(version, (stamp,)), version, evaluator, set())
    assert result['state'] == 'research_blocked'
    assert result['alternative_ids'] == []
    assert result['rows'][0]['identity_status'] == 'identity_required'


def test_duplicate_answers_are_retained_after_explicit_review(app):
    from app.services.research_import_service import confirm_research, review_research
    version, evaluator = setup_research()
    manifest = make_manifest(version, ('2026-01-02T10:00:00', '2026-01-02T10:01:00'))
    result = confirm_research(manifest, version, evaluator, set())
    assert result['state'] == 'research_blocked'
    keys = {r['research_source_key'] for r in review_research(manifest, version)}
    result = confirm_research(manifest, version, evaluator, keys)
    assert result['counts']['created'] == 2
    assert len(set(result['alternative_ids'])) == 2


def test_conflicting_identity_never_overwrites(app):
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research()
    manifest = make_manifest(version)
    first = confirm_research(manifest, version, evaluator, set())
    manifest['rows'][0]['raw']['ipk'] = '3.60'
    result = confirm_research(manifest, version, evaluator, set())
    assert result['state'] == 'research_blocked'
    assert result['rows'][0]['identity_status'] == 'response_conflict'
    from app.extensions import db
    from app.models import Alternatif
    assert float(db.session.get(Alternatif, first['alternative_ids'][0]).ipk) == 3.5


def test_repeated_timestamp_in_file_blocks_all_rows(app):
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research()
    manifest = make_manifest(version, ('2026-01-02T10:00:00',) * 2)
    result = confirm_research(manifest, version, evaluator, set())
    assert result['state'] == 'research_blocked'
    assert all(r['identity_status'] == 'source_key_conflict' for r in result['rows'])


@pytest.mark.parametrize('change', ['approval', 'policy', 'closed', 'frozen', 'hash'])
def test_protocol_guards(app, change):
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research()
    manifest = make_manifest(version)
    if change == 'approval': version.protocol_reference = ''
    if change == 'policy': version.inclusion_policy = {'semester': 'false'}
    if change == 'closed': version.periode.status = 'ditutup'
    if change == 'frozen':
        version.kuota = 1
        version.status = 'disahkan'
    if change == 'hash': manifest['configuration_hash'] = 'changed'
    with pytest.raises(ValueError):
        confirm_research(manifest, version, evaluator, set())


def test_caller_can_rollback_import(app):
    from app.extensions import db
    from app.models import Alternatif
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research()
    manifest = make_manifest(version)
    nested = db.session.begin_nested()
    result = confirm_research(manifest, version, evaluator, set())
    identity = result['alternative_ids'][0]
    nested.rollback()
    assert db.session.get(Alternatif, identity) is None


def test_same_response_cross_upload_requires_review(app):
    from app.services.research_import_service import confirm_research, review_research
    version, evaluator = setup_research()
    confirm_research(make_manifest(version), version, evaluator, set())
    later = make_manifest(version, ('2026-01-03T10:00:00',))
    row = review_research(later, version)[0]
    assert row['duplicate_review_required']
    assert confirm_research(later, version, evaluator, set())['state'] == 'research_blocked'
    assert confirm_research(later, version, evaluator, {row['research_source_key']})['counts']['created'] == 1


@pytest.mark.parametrize('restrict', [False, True])
def test_research_policy_and_consent_are_enforced(app, restrict):
    from app.services.research_import_service import confirm_research
    version, evaluator = setup_research({'semester': restrict})
    manifest = make_manifest(version)
    manifest['rows'][0]['raw']['semester'] = '1'
    result = confirm_research(manifest, version, evaluator, set())
    assert result['counts']['excluded' if restrict else 'created'] == 1
    manifest['rows'][0]['raw']['consent'] = 'tidak'
    assert confirm_research(manifest, version, evaluator, set())['counts']['excluded'] == 1


def test_unprivileged_evaluator_rejected(app):
    from app.services.research_import_service import confirm_research
    version, _ = setup_research()
    student = user('mahasiswa', suffix='research-student')
    with pytest.raises(ValueError, match='berwenang'):
        confirm_research(make_manifest(version), version, student, set())


def test_template_renders_review_checkboxes(app):
    from flask import render_template
    from app.services.research_import_service import review_research
    version, _ = setup_research()
    manifest = make_manifest(version, ('2026-01-02T10:00:00', '2026-01-02T10:01:00'))
    rows = review_research(manifest, version)
    with app.test_request_context('/'):
        html = render_template('preprocessing/research_confirm.html', manifest=manifest, version=version, rows=rows)
    assert 'name="reviewed_keys"' in html
    assert rows[0]['research_source_key'] in html
    assert 'belum_diverifikasi' in html


def test_selection_mode_rejected():
    from app.services.research_import_service import review_research
    version = SimpleNamespace(periode=SimpleNamespace(mode='selection'))
    with pytest.raises(ValueError, match='research'):
        review_research({'rows': []}, version)


def setup_research(policy=None):
    from datetime import datetime, timezone
    from app.extensions import db
    from app.models import PeriodeSeleksi
    from app.services.configuration_service import create_initial_configuration
    approver = user('penilai', suffix='research-evaluator')
    period = PeriodeSeleksi(nama_periode='Synthetic research only', status='draft', mode='research')
    db.session.add(period)
    db.session.flush()
    version = create_initial_configuration(period)
    from app.services.research_protocol_service import approve_protocol
    admin=user('admin',suffix='research-approver')
    policy=policy or {}
    approve_protocol(version,admin,'TEST-PROTOCOL-ONLY',policy.get('semester',False),policy.get('scholarship',False))
    return version, approver


def make_manifest(version, stamps=('2026-01-02T10:00:00',)):
    from app.domain.preprocessing.cleaning import clean_row
    from app.services.preprocessing_service import configuration_hash
    raw = dict(consent='ya', fakultas='Synthetic', prodi='Synthetic', semester='3',
               status_beasiswa='belum', ipk='3.50', penghasilan='900000',
               tanggungan='3', prestasi='fakultas', organisasi='aktif')
    rows = [dict(source_row=i+2, raw=dict(raw), raw_cells=[stamp],
                 duplicate_of=2 if i else None, **clean_row(raw, version))
            for i, stamp in enumerate(stamps)]
    return dict(period_id=version.id_periode, version_id=version.id_versi,
                configuration_hash=configuration_hash(version), rows=rows)


def test_import_retains_unverified_and_is_idempotent(app):
    from sqlalchemy import select, func
    from app.extensions import db
    from app.models import Alternatif, Penilaian
    from app.services.research_import_service import review_research, confirm_research
    version, evaluator = setup_research()
    manifest = make_manifest(version)
    row = review_research(manifest, version)[0]
    assert row['identity_status'] == 'new'
    assert len(row['research_source_key']) == 64
    result = confirm_research(manifest, version, evaluator, reviewed_keys=set())
    assert result['state'] == 'research_applied'
    assert result['rows'][0]['import_status'] == 'created'
    alternative = db.session.get(Alternatif, result['alternative_ids'][0])
    assert alternative.kode_alternatif == 'R' + row['research_source_key'][:20]
    assert alternative.id_user is None and alternative.sumber == 'survei'
    assert alternative.aktif is None and alternative.rumpun is None
    assert alternative.status_administrasi == 'belum_diverifikasi'
    assert alternative.research_verified_by is None and alternative.research_verified_at is None
    assert db.session.scalar(select(func.count()).select_from(Penilaian)) == 0
    retry = confirm_research(manifest, version, evaluator, reviewed_keys=set())
    assert retry['alternative_ids'] == result['alternative_ids']
    assert retry['rows'][0]['import_status'] == 'skipped_existing'
    assert db.session.scalar(select(func.count()).select_from(Alternatif).where(Alternatif.id_periode == version.id_periode)) == 1
