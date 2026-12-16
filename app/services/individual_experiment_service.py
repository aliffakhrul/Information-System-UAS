"""Personal WP labels and matching model comparison for each student's NIM."""

from collections import Counter
from hashlib import sha256
from decimal import Decimal

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from app.domain.ml.engine import model_spec
from app.domain.wp.engine import calculate
from app.services.survey_lab import CRITERIA, FEATURES, QUOTA, read_cohort


def parameters_for(nim):
    if not isinstance(nim, str) or len(nim) != 12 or not nim.isascii() or not nim.isdigit():
        raise ValueError('NIM harus terdiri dari 12 digit angka.')
    digits = [int(digit) for digit in nim[-4:]]
    k = int(nim[-2:])
    weights = [digits[0] + 1, digits[1] + 1, digits[2] + 1, digits[3] + 1, k % 5 + 1]
    split = '70:30' if digits[3] % 2 == 0 else '80:20'
    return {'nim': nim, 'weights': weights, 'random_state': int(nim[-3:]), 'split': split}


def run(nim, source):
    parameter = parameters_for(nim)
    alternatives, counts = read_cohort(source)
    criteria = [dict(criterion, weight=weight) for criterion, weight in zip(CRITERIA, parameter['weights'])]
    ranking = calculate(criteria, alternatives, QUOTA)['results']
    test_size = 0.30 if parameter['split'] == '70:30' else 0.20
    train, test = train_test_split(
        sorted(ranking, key=lambda row: row['id']), test_size=test_size,
        random_state=parameter['random_state'],
    )
    scores = [row['vektor_s'] for row in train]
    threshold = float(Decimal(str(sorted(scores)[len(scores) // 2])))
    y_train = [int(row['vektor_s'] >= threshold) for row in train]
    y_test = [int(row['vektor_s'] >= threshold) for row in test]
    if set(y_train) != {0, 1} or set(y_test) != {0, 1}:
        raise ValueError('Split ini belum menghasilkan kelas 0 dan 1 pada data latih serta data uji.')
    x_train = [[row['scores'][code] for code in FEATURES] for row in train]
    x_test = [[row['scores'][code] for code in FEATURES] for row in test]
    models = []
    for name, algorithm in [('Decision Tree', 'decision_tree'), ('MLP', 'mlp')]:
        estimator, _ = model_spec(algorithm, parameter['random_state'])
        estimator.fit(x_train, y_train)
        prediction = estimator.predict(x_test)
        report = classification_report(y_test, prediction, labels=[0, 1], output_dict=True, zero_division=0)
        models.append({
            'name': name,
            'accuracy': float(accuracy_score(y_test, prediction)),
            'report': report,
            'confusion_matrix': confusion_matrix(y_test, prediction, labels=[0, 1]).tolist(),
            'correct': int(sum(actual == predicted for actual, predicted in zip(y_test, prediction))),
        })
    return parameter, {
        'counts': counts,
        'train_count': len(train),
        'test_count': len(test),
        'train_classes': dict(Counter(y_train)),
        'test_classes': dict(Counter(y_test)),
        'threshold': threshold,
        'models': models,
    }, sha256(source).hexdigest()
