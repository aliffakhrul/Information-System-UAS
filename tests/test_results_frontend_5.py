"""Technical UI fixtures only; persisted records are transaction-rolled back."""
import json
import re
from test_mariadb import app, login
from test_wp_persistence_3 import cohort
from app.services.wp_service import run_wp


def payload(html, ident):
    return json.loads(re.search(r'<script[^>]*id="'+ident+r'"[^>]*>(.*?)</script>', html, re.S).group(1))


def test_wp_server_chart_data_and_blind_boundary(app, tmp_path):
    app.config['WP_SNAPSHOT_ROOT'] = str(tmp_path)
    evaluator, _, version, _ = cohort()
    version.status = 'disahkan'
    version.kuota = 2
    from app.extensions import db
    db.session.commit()
    output = run_wp(version.id_versi, evaluator, persist=True)
    client = app.test_client()
    login(client, evaluator)
    response = client.get(f"/penilai/wp/proses/{output['process_id']}")
    assert response.status_code == 200
    data = payload(response.text, 'wp-chart-data')
    assert len(data['ranking']) == 5
    assert sum(data['distribution']) == 5
    assert abs(sum(r['v'] for r in data['ranking'])-1) < 1e-12
    assert len(data['weights']) == 5
    assert 'aria-describedby="wp-ranking-table"' in response.text
    from app.models import ProsesWP
    process = db.session.get(ProsesWP, output['process_id'])
    blind = client.get(f'/penilai/wp/hasil/{process.hasil_wp[0].id_hasil}/validasi').text
    blind = blind.split('<main', 1)[-1].split('</main>', 1)[0]
    for forbidden in ['wp-chart-data', 'vektor_s', 'vektor_v', 'Ranking', 'Label WP']:
        assert forbidden not in blind
    assert 'csrf_token' in blind


def test_ml_actual_metrics_and_detail(app, tmp_path):
    from test_ml_persistence_4 import test_full_internal_training_and_prediction
    # Reuse real four-scenario training fixture (no synthetic metric payloads).
    test_full_internal_training_and_prediction(app, tmp_path)
    from app.models import EksperimenML
    from app.extensions import db
    from sqlalchemy import select
    from flask import g
    from test_mariadb import user
    g.pop('_login_user', None)
    client = app.test_client()
    login(client, user('penilai', suffix='chart-review'))
    experiments = db.session.scalars(select(EksperimenML)).all()
    response = client.get('/ml/')
    data = payload(response.text, 'ml-chart-data')
    assert len(data) == len(experiments) == 4
    for actual, stored in zip(data, sorted(experiments, key=lambda e:e.id_eksperimen, reverse=True)):
        assert actual['precision'] == stored.metrik['report']['macro avg']['precision']
        assert actual['recall'] == stored.metrik['report']['macro avg']['recall']
    experiment = experiments[0]
    detail = client.get(f'/ml/eksperimen/{experiment.id_eksperimen}')
    assert detail.status_code == 200
    values = payload(detail.text, 'ml-detail-data')
    assert values['split'] == [experiment.metrik['metadata']['train_count'], experiment.metrik['metadata']['test_count']]
    assert values['support'] == [experiment.metrik['report'][str(i)]['support'] for i in (0,1)]
    assert 'results-heatmap' in detail.text and '<details' in detail.text


def test_chart_scripts_use_server_payloads_and_scoped_responsive_css():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    css = (root/'app/static/css/results.css').read_text()
    assert '.results-page' in css and 'min-width: 0' in css
    assert 'overflow-x: auto' in css
    for name in ['results-charts.js','ml-chart.js']:
        script = (root/'app/static/js'/name).read_text()
        assert 'JSON.parse' in script and 'new Chart' in script
        assert 'prefers-reduced-motion' in script
    ml = (root/'app/static/js/ml-chart.js').read_text()
    assert all(metric in ml for metric in ['precision','recall','accuracy','f1'])
