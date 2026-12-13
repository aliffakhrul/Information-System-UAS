"""Technical synthetic fixtures only; these labels are not WP outputs."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

ENGINE_PATH = Path(__file__).resolve().parents[1] / 'app/domain/ml/engine.py'


def engine():
    assert ENGINE_PATH.exists(), 'ML engine is not implemented'
    spec = importlib.util.spec_from_file_location('ml_engine_under_test', ENGINE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(n=40):
    features = [f'C{i}' for i in range(6)]
    records = [dict(code=f'TECH-{i:03}', scores={key: float(1 + i + j) for j, key in enumerate(features)}, label=i % 2) for i in range(n)]
    return features, records


class PrepareDatasetTests(unittest.TestCase):
    def test_dynamic_feature_order_preserves_codes_and_labels(self):
        features, records = fixture()
        X, y, codes = engine().prepare_dataset(features[::-1], records)
        self.assertEqual(X.shape, (40, 6))
        np.testing.assert_array_equal(X[0], [6, 5, 4, 3, 2, 1])
        np.testing.assert_array_equal(y, [record['label'] for record in records])
        self.assertEqual(codes, [record['code'] for record in records])

    def test_rejects_invalid_input_without_imputing_or_manufacturing_labels(self):
        from copy import deepcopy
        features, records = fixture()
        cases = [([], records), (features + [features[0]], records), (features, [])]
        for forbidden in ['code', 'kode', 'label', 'ranking', 'S', 'V', 'vektor_s', 'vektor_v', 'LABEL']:
            cases.append(([forbidden], [dict(code='a', scores={forbidden: 1}, label=0)]))
        for score in [0, -1, float('nan'), float('inf'), '3', True, None]:
            altered = deepcopy(records)
            altered[0]['scores'][features[0]] = score
            cases.append((features, altered))
        for label in [-1, 2, 0.5, '1', True, None]:
            altered = deepcopy(records)
            altered[0]['label'] = label
            cases.append((features, altered))
        for mutation in [lambda r: r[0]['scores'].pop(features[0]),
                         lambda r: r[0]['scores'].update(extra=1),
                         lambda r: r[1].update(code=r[0]['code']),
                         lambda r: r[0].update(code=''),
                         lambda r: r[0].pop('label')]:
            altered = deepcopy(records)
            mutation(altered)
            cases.append((features, altered))
        for order, rows in cases:
            with self.subTest(order=order, first=rows[:1]):
                with self.assertRaises(ValueError):
                    engine().prepare_dataset(order, rows)


class TrainScenariosTests(unittest.TestCase):
    def test_rejects_unstratifiable_data_instead_of_falling_back(self):
        features, records = fixture(8)
        for labels in [[0] * 8, [0] * 7 + [1], [0, 1, 0, 1]]:
            rows = [dict(record, label=label) for record, label in zip(records, labels)]
            with self.subTest(labels=labels), self.assertRaisesRegex(ValueError, 'stratif|class support'):
                engine().train_scenarios(features, rows)

    def test_small_cohorts_use_two_folds_or_explicitly_skip_validation(self):
        module = engine()
        for size, minority_count in [(6, 2), (10, 3)]:
            features, records = fixture(size)
            rows = [dict(record, label=int(i < minority_count)) for i, record in enumerate(records)]
            results = module.train_scenarios(features, rows)
            for result in results:
                labels = [row['label'] for row in rows if row['code'] in result['manifest']['train_codes']]
                minimum = min(labels.count(0), labels.count(1))
                if minimum < 2:
                    self.assertIsNone(result['validation_macro_f1'])
                    self.assertIn('class support', result['validation_reason'])
                else:
                    self.assertEqual(result['validation_folds'], minimum)
                    self.assertIsNone(result['validation_reason'])
                    self.assertIsInstance(result['validation_macro_f1'], float)

    def test_convergence_warnings_are_returned_with_messages(self):
        import warnings
        from unittest.mock import patch
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.neural_network import MLPClassifier
        original_fit = MLPClassifier.fit
        def noisy_fit(model, X, y):
            warnings.warn('technical convergence signal', ConvergenceWarning)
            return original_fit(model, X, y)
        features, records = fixture()
        with patch.object(MLPClassifier, 'fit', noisy_fit):
            results = engine().train_scenarios(features, records)
        for result in results:
            if result['algorithm'] == 'mlp':
                self.assertTrue(any('ConvergenceWarning: technical convergence signal' in w for w in result['warnings']))

    def test_holdout_scores_cannot_affect_training_or_validation(self):
        from copy import deepcopy
        features, records = fixture()
        module = engine()
        original = module.train_scenarios(features, records)
        heldout = set(original[0]['manifest']['test_codes'])
        changed = deepcopy(records)
        for row in changed:
            if row['code'] in heldout:
                row['scores'] = {key: value * 10000 for key, value in row['scores'].items()}
        rerun = module.train_scenarios(features, changed)
        for before, after in zip(original, rerun):
            if before['split'] == '70:30':
                self.assertEqual(before['validation_macro_f1'], after['validation_macro_f1'])
                if before['algorithm'] == 'mlp':
                    np.testing.assert_array_equal(before['pipeline'].named_steps['scaler'].mean_, after['pipeline'].named_steps['scaler'].mean_)

    def test_four_real_scenarios_share_reproducible_splits_and_train_only_scaling(self):
        import json
        from sklearn.metrics import classification_report, confusion_matrix
        from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
        from sklearn.base import clone
        features, records = fixture()
        module = engine()
        results = module.train_scenarios(features, records)
        repeat = module.train_scenarios(features, records)
        self.assertEqual(len(results), 4)
        X, y, codes = module.prepare_dataset(features, records)
        self.assertEqual({(r['algorithm'], r['split']) for r in results},
                         {(a, s) for a in ['mlp', 'decision_tree'] for s in ['70:30', '80:20']})
        for result, again in zip(results, repeat):
            manifest = result['manifest']
            self.assertEqual(manifest, again['manifest'])
            self.assertEqual(result['y_pred'], again['y_pred'])
            train, test = train_test_split(np.arange(len(y)), test_size={'70:30': .3, '80:20': .2}[result['split']], stratify=y, random_state=42)
            self.assertEqual(manifest['train_codes'], [codes[i] for i in train])
            self.assertEqual(manifest['test_codes'], [codes[i] for i in test])
            self.assertFalse(set(manifest['train_codes']) & set(manifest['test_codes']))
            self.assertEqual(manifest['feature_order'], features)
            self.assertTrue(manifest['stratified'])
            self.assertEqual(manifest['random_state'], 42)
            np.testing.assert_array_equal(result['y_true'], y[test])
            np.testing.assert_array_equal(result['y_pred'], result['pipeline'].predict(X[test]))
            expected_report = classification_report(result['y_true'], result['y_pred'], labels=[0, 1], output_dict=True, zero_division=0)
            self.assertEqual(result['metrics']['report'], expected_report)
            self.assertEqual(result['metrics']['labels'], [0, 1])
            self.assertEqual(result['metrics']['confusion_matrix'], confusion_matrix(y[test], result['y_pred'], labels=[0, 1]).tolist())
            self.assertEqual(result['metrics']['report']['weighted avg']['support'], len(test))
            self.assertGreaterEqual(result['training_seconds'], 0)
            self.assertIsInstance(result['warnings'], list)
            json.dumps({k: v for k, v in result.items() if k != 'pipeline'}, allow_nan=False)
            cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
            expected_cv = cross_val_score(clone(result['pipeline']), X[train], y[train], cv=cv, scoring='f1_macro').mean()
            self.assertAlmostEqual(result['validation_macro_f1'], expected_cv)
            if result['algorithm'] == 'mlp':
                scaler = result['pipeline'].named_steps['scaler']
                np.testing.assert_allclose(scaler.mean_, X[train].mean(axis=0))
                self.assertFalse(np.allclose(scaler.mean_, X.mean(axis=0)))
                params = result['pipeline'].named_steps['classifier'].get_params()
                self.assertEqual(params['hidden_layer_sizes'], (8,))
                self.assertEqual(params['solver'], 'lbfgs')
                self.assertEqual(params['activation'], 'relu')
                self.assertEqual(params['max_iter'], 1000)
            else:
                params = result['pipeline'].get_params()
                self.assertEqual(params['criterion'], 'gini')
                self.assertEqual(params['max_depth'], 4)
                self.assertEqual(params['min_samples_split'], 4)
                self.assertEqual(params['min_samples_leaf'], 2)


if __name__ == '__main__':
    unittest.main()
