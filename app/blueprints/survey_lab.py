"""Public aggregate results and anonymous input. Row-level results require a staff role."""

import csv
from io import StringIO
from pathlib import Path
from zipfile import BadZipFile

from flask import Blueprint, Response, current_app, render_template, request
from flask_wtf import FlaskForm
from openpyxl.utils.exceptions import InvalidFileException

from app.services.access_service import roles_required
from app.services.survey_lab import CRITERIA, FEATURES, OPTIONS, QUOTA, SEED, analyze

bp = Blueprint('survey_lab', __name__, url_prefix='/simulasi')


def study():
    root = Path(current_app.root_path).parent
    path = root / 'data' / 'raw' / 'dataset_beasiswa.xlsx'
    try:
        return analyze(path.read_bytes())
    except (OSError, BadZipFile, ValueError, InvalidFileException, KeyError) as error:
        current_app.logger.warning('Simulasi dataset gagal (%s).', type(error).__name__)
        return None


@bp.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.route('/', methods=['GET', 'POST'])
def index():
    data = study()
    form = FlaskForm()
    values = {}
    prediction = None
    error = None
    if form.validate_on_submit():
        values = {code: request.form.get(code, '') for code in FEATURES}
        if not all(value in {'1', '2', '3', '4', '5'} for value in values.values()):
            error = 'Pilih satu kategori untuk setiap kriteria.'
        elif data:
            prediction = int(data['model'].predict([[int(values[code]) for code in FEATURES]])[0])
    return render_template(
        'lab/index.html', data=data, form=form, values=values, prediction=prediction,
        error=error, fields=list(zip(CRITERIA, OPTIONS)), quota=QUOTA, seed=SEED,
    ), (503 if data is None else 422 if error else 200)


@bp.get('/peringkat')
@roles_required('admin', 'penilai', 'pimpinan')
def ranking():
    data = study()
    return render_template('lab/ranking.html', data=data, quota=QUOTA), (200 if data else 503)


@bp.get('/peringkat.csv')
@roles_required('admin', 'penilai', 'pimpinan')
def export():
    """Download the current simulation ranking as a CSV file."""
    simulation = study()
    if not simulation:
        return ranking()

    csv_buffer = StringIO()
    csv_writer = csv.writer(csv_buffer)
    csv_writer.writerow(['Peringkat', 'Kode', 'S', 'V', 'Label simulasi'])

    for result in simulation['wp']['results']:
        csv_writer.writerow([
            result['ranking'],
            result['code'],
            result['vektor_s'],
            result['vektor_v'],
            result['label'],
        ])

    return Response(
        '\ufeff' + csv_buffer.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename=beaselect-peringkat.csv',
        },
    )
