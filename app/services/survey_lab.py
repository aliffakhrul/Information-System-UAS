"""Read-only coursework simulation using the project's survey, scoring and ML code."""

from collections import Counter
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl.utils.exceptions import InvalidFileException

from openpyxl import load_workbook
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from app.domain.ml.engine import model_spec
from app.domain.preprocessing.cleaning import REQUIRED, clean_row
from app.domain.preprocessing.presentation import recommend
from app.domain.wp.engine import calculate
from app.services.configuration_service import INITIAL_CRITERIA

SHEET = 'Jawaban Formulir 1'
QUOTA = 40
SEED = 82
MIN_IPK = Decimal('2.75')
CRITERIA = [
    {'id': code, 'code': code, 'name': name, 'kind': kind, 'weight': weight}
    for code, name, kind, weight, _ in INITIAL_CRITERIA
]
FEATURES = [criterion['code'] for criterion in CRITERIA]
OPTIONS = (
    ('< 2,75', '2,75–< 3,00', '3,00–< 3,25', '3,25–< 3,50', '3,50–4,00'),
    ('< Rp1 juta', 'Rp1–<2 juta', 'Rp2–<3 juta', 'Rp3–<4 juta', '≥ Rp4 juta'),
    ('1 orang atau kurang', '2 orang', '3 orang', '4 orang', '≥ 5 orang'),
    ('Tidak ada', 'Fakultas', 'Universitas', 'Regional', 'Nasional/internasional'),
    ('Tidak mengikuti', 'Anggota pasif', 'Anggota aktif', 'Pengurus divisi', 'Pengurus inti'),
)


def survey_version():
    weights = []
    for code, _, _, _, scales in INITIAL_CRITERIA:
        rules = [
            SimpleNamespace(
                id_skala=score, skor=score, deskripsi=label,
                batas_bawah=Decimal(low) if low else None,
                batas_atas=Decimal(high) if high else None,
                batas_atas_inklusif=inclusive,
            )
            for score, (label, low, high, inclusive) in enumerate(scales, 1)
        ]
        weights.append(SimpleNamespace(
            kriteria=SimpleNamespace(kode=code), skala_penilaian=rules,
        ))
    return SimpleNamespace(
        bobot_periode=weights, ipk_saintek=MIN_IPK, ipk_soshum=Decimal('3.00'),
    )


def read_cohort(source):
    try:
        workbook = load_workbook(BytesIO(source), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, InvalidFileException, ParseError, KeyError) as error:
        raise ValueError('Dataset bukan workbook Excel yang valid atau berkas rusak.') from error
    counts = Counter()
    rows = []
    version = survey_version()
    try:
        if SHEET not in workbook.sheetnames:
            raise ValueError(f'Lembar {SHEET} tidak ditemukan.')
        values = workbook[SHEET].values
        mapping = recommend(next(values, ()))
        if not set(REQUIRED) <= mapping.keys():
            raise ValueError('Kolom survei yang wajib belum lengkap atau ambigu.')
        for index, cells in enumerate(values, 2):
            if not any(value is not None for value in cells):
                continue
            counts['total'] += 1
            raw = {field: cells[i] if i < len(cells) else None for field, i in mapping.items()}
            row = clean_row(raw, version)
            if not row['consent']:
                continue
            counts['consented'] += 1
            if not row['complete']:
                counts['incomplete'] += 1
                continue
            counts['complete'] += 1
            profile = row['profile']
            if (not 3 <= profile['semester'] <= 7
                    or profile['status_beasiswa'] not in {'belum', 'pernah'}
                    or profile['aktif'] is False
                    or Decimal(profile['ipk']) < (version.ipk_soshum if profile['rumpun'] == 'soshum' else MIN_IPK)):
                counts['screened_out'] += 1
                continue
            counts['unverified'] += int(profile['aktif'] is None or profile['rumpun'] is None)
            rows.append(dict(id=index, code=f'BS-{index - 1:03}',
                             scores={code: row['scores'][code]['score'] for code in FEATURES}))
    except (BadZipFile, InvalidFileException, ParseError) as error:
        raise ValueError('Dataset Excel tidak dapat dibaca karena berkas rusak.') from error
    finally:
        workbook.close()
    return rows, dict(counts, included=len(rows))


def label_key(row):
    scores = row['scores']
    return row['log_s'], -scores['C2'], scores['C3']


def evaluate(ranking):
    experiments = []
    model = None
    rows = sorted(ranking, key=lambda row: row['id'])
    for split, test_fraction in [('70:30', .30), ('80:20', .20)]:
        train, test = train_test_split(rows, test_size=test_fraction, random_state=SEED)
        train_rank = sorted(train, key=label_key, reverse=True)
        quota = len(train) * QUOTA // 100
        if quota == 0:
            raise ValueError('Jumlah kandidat belum cukup untuk eksperimen.')
        threshold = label_key(train_rank[quota - 1])
        labels = [[int(label_key(row) >= threshold) for row in partition]
                  for partition in (train, test)]
        if any(len(set(partition)) != 2 for partition in labels):
            raise ValueError(f'Dua kelas diperlukan pada data latih dan data uji {split}.')
        features = [[[row['scores'][code] for code in FEATURES] for row in partition]
                    for partition in (train, test)]
        for name, algorithm in [('MLP', 'mlp'), ('Decision Tree', 'decision_tree')]:
            estimator, _ = model_spec(algorithm, SEED)
            estimator.fit(features[0], labels[0])
            predicted = estimator.predict(features[1])
            report = classification_report(labels[1], predicted, labels=[0, 1],
                                           output_dict=True, zero_division=0)
            experiments.append(dict(
                model=name, split=split, train=len(train), test=len(test),
                threshold=train_rank[quota - 1]['vektor_s'], train_positive=sum(labels[0]),
                accuracy=accuracy_score(labels[1], predicted), f1=report['macro avg']['f1-score'],
                classes=[report[str(label)] for label in (0, 1)],
                matrix=confusion_matrix(labels[1], predicted, labels=[0, 1]).tolist(),
            ))
            if split == '70:30' and algorithm == 'mlp':
                model = estimator
    return experiments, model


@lru_cache(maxsize=1)
def analyze(source):
    alternatives, counts = read_cohort(source)
    if len(alternatives) < 5:
        raise ValueError('Jumlah kandidat belum cukup untuk eksperimen.')
    result = calculate(CRITERIA, alternatives, QUOTA)
    experiments, model = evaluate(result['results'])
    return dict(counts=counts, wp=result, experiments=experiments, model=model,
                sha256=sha256(source).hexdigest())
