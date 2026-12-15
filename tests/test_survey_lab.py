import csv
from io import StringIO
from pathlib import Path
import re
import unittest

from app import create_app
from app.extensions import db
from app.models import User
from app.services.survey_lab import FEATURES, analyze


DATASET = Path(__file__).resolve().parents[1] / 'data' / 'raw' / 'dataset_beasiswa.xlsx'


class SurveyLabTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.client = self.app.test_client()

    def test_actual_cohort_and_labels(self):
        result = analyze(DATASET.read_bytes())
        self.assertEqual(result['counts'], dict(total=62, consented=60, complete=58,
                         unverified=37, screened_out=21, incomplete=2, included=37))
        rows = result['wp']['results']
        self.assertEqual(sum(row['label'] for row in rows), 14)
        self.assertAlmostEqual(sum(row['vektor_v'] for row in rows), 1)
        self.assertEqual(len(result['experiments']), 4)
        for run in result['experiments']:
            self.assertEqual(run['train'] + run['test'], 37)
            self.assertEqual(sum(map(sum, run['matrix'])), run['test'])

    def test_public_prediction_requires_csrf_and_valid_scores(self):
        page = self.client.get('/simulasi/')
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('BS-058', page.text)
        token = re.search(r'name="csrf_token"[^>]+value="([^"]+)"', page.text)[1]
        answers = dict.fromkeys(FEATURES, '4')
        self.assertEqual(self.client.post('/simulasi/', data=answers).status_code, 400)
        response = self.client.post('/simulasi/', data=dict(answers, csrf_token=token))
        self.assertEqual(response.status_code, 200)
        self.assertIn('Prediksi MLP 70:30', response.text)
        self.assertEqual(self.client.post(
            '/simulasi/', data=dict(answers, C2='0', csrf_token=token),
        ).status_code, 422)

    def test_ranking_export_requires_admin(self):
        paths = ['/simulasi/peringkat', '/simulasi/peringkat.csv']
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 302)
        with self.app.app_context():
            db.create_all()
            for role in ['user', 'admin']:
                db.session.add(User(nama=role, email=f'{role}@example.test', role=role,
                                    password_hash='unused', is_active=True))
            db.session.commit()
        with self.client.session_transaction() as session:
            session['_user_id'] = '1'
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 403)
        with self.client.session_transaction() as session:
            session['_user_id'] = '2'
        self.assertEqual(self.client.get(paths[0]).status_code, 200)
        response = self.client.get(paths[1])
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(StringIO(response.data.decode('utf-8-sig'))))
        self.assertEqual(rows[0], ['Peringkat', 'Kode', 'S', 'V', 'Label simulasi'])
        self.assertEqual(len(rows), 38)
