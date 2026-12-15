"""Pure score-only experiment engine, independent of Flask and persistence."""
from numbers import Integral, Real
from time import perf_counter
import warnings

from sklearn.base import clone
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

import numpy as np


def prepare_dataset(feature_order: list[str], records: list[dict]):
    """Return a score matrix, externally supplied binary labels, and row codes."""
    forbidden = {'code', 'kode', 'label', 'ranking', 's', 'v', 'vektor_s', 'vektor_v'}
    if not isinstance(feature_order, list) or not feature_order:
        raise ValueError('feature_order must be a non-empty list')
    if any(not isinstance(key, str) or not key.strip() or key.strip().casefold() in forbidden for key in feature_order):
        raise ValueError('Invalid or forbidden feature name')
    if len(set(feature_order)) != len(feature_order):
        raise ValueError('Duplicate feature names')
    if not isinstance(records, list) or not records:
        raise ValueError('records must be a non-empty list')
    seen = set()
    for record in records:
        if not isinstance(record, dict) or not {'code', 'scores', 'label'} <= record.keys():
            raise ValueError('Every record requires code, scores, and label')
        code, scores, label = record['code'], record['scores'], record['label']
        if not isinstance(code, str) or not code.strip() or code in seen:
            raise ValueError('Record codes must be non-empty and unique')
        seen.add(code)
        if not isinstance(scores, dict) or set(scores) != set(feature_order):
            raise ValueError('Score keys must exactly match feature_order')
        for score in scores.values():
            if isinstance(score, (bool, np.bool_)) or not isinstance(score, Real) or not np.isfinite(score) or score <= 0:
                raise ValueError('Scores must be finite positive numbers')
        if isinstance(label, (bool, np.bool_)) or not isinstance(label, Integral) or label not in (0, 1):
            raise ValueError('Labels must be integers 0 or 1')
    return (np.asarray([[record['scores'][key] for key in feature_order] for record in records], dtype=float),
            np.asarray([record['label'] for record in records], dtype=int),
            [record['code'] for record in records])


def model_spec(algorithm, random_state):
    if algorithm == 'mlp':
        parameters = dict(hidden_layer_sizes=(8,), activation='relu', solver='lbfgs',
                          max_iter=1000, random_state=random_state)
        return Pipeline([('scaler', StandardScaler()),
                         ('classifier', MLPClassifier(**parameters))]), parameters
    if algorithm == 'decision_tree':
        parameters = dict(criterion='gini', max_depth=4, min_samples_split=4,
                          min_samples_leaf=2, random_state=random_state)
        return DecisionTreeClassifier(**parameters), parameters
    raise ValueError('Unknown algorithm')


def train_scenarios(feature_order: list[str], records: list[dict], random_state=42):
    """Fit four fixed experiments; validation sees training rows only.

    Labels are supplied by the caller; no labels, quotas, ranking, selection or
    hyperparameter tuning are computed here. The returned estimators are fitted
    on each holdout's training partition, not on the full dataset.
    """
    X, y, codes = prepare_dataset(feature_order, records)
    if isinstance(random_state, (bool, np.bool_)) or not isinstance(random_state, Integral) or not 0 <= random_state <= 2**32 - 1:
        raise ValueError('random_state must be an integer between 0 and 2**32 - 1')
    random_state = int(random_state)
    if np.unique(y).tolist() != [0, 1] or np.bincount(y, minlength=2).min() < 2:
        raise ValueError('Insufficient class support for stratified splits: both labels need at least two rows')
    # Validate all requested holdouts before fitting anything; never silently fall back.
    splits = []
    for split, test_size in [('70:30', .3), ('80:20', .2)]:
        try:
            train, test = train_test_split(np.arange(len(y)), test_size=test_size,
                                          random_state=random_state, stratify=y)
        except ValueError as exc:
            raise ValueError(f'Cannot stratify {split}: {exc}') from exc
        if len(np.unique(y[train])) != 2 or len(np.unique(y[test])) != 2:
            raise ValueError(f'Insufficient class support to stratify {split} into both labels')
        splits.append((split, train, test))
    results = []
    for split, train, test in splits:
        folds = min(3, int(np.bincount(y[train], minlength=2).min()))
        reason = None if folds >= 2 else 'Insufficient training class support for stratified CV (minimum per class is 2)'
        for algorithm in ['mlp', 'decision_tree']:
            estimator, parameters = model_spec(algorithm, random_state)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always', ConvergenceWarning)
                validation = None
                if folds >= 2:
                    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=random_state)
                    validation = float(cross_val_score(clone(estimator), X[train], y[train],
                                                       cv=cv, scoring='f1_macro', error_score='raise').mean())
                started = perf_counter()
                estimator.fit(X[train], y[train])
                training_seconds = perf_counter() - started
            predicted = estimator.predict(X[test])
            results.append(dict(
                algorithm=algorithm, split=split, pipeline=estimator,
                metrics=dict(accuracy=float(accuracy_score(y[test], predicted)),
                             report=classification_report(y[test], predicted, labels=[0, 1],
                                                          output_dict=True, zero_division=0),
                             confusion_matrix=confusion_matrix(y[test], predicted, labels=[0, 1]).tolist(),
                             labels=[0, 1]),
                training_seconds=training_seconds, parameters=parameters,
                warnings=[f'{item.category.__name__}: {item.message}' for item in caught],
                manifest=dict(train_codes=[codes[i] for i in train], test_codes=[codes[i] for i in test],
                              feature_order=list(feature_order), random_state=random_state, stratified=True),
                y_true=y[test].tolist(), y_pred=predicted.tolist(), validation_macro_f1=validation,
                validation_folds=folds if folds >= 2 else None, validation_reason=reason))
    return results
