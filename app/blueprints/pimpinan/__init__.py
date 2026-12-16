from flask import Blueprint, render_template, url_for
from app.services.access_service import roles_required

bp = Blueprint('pimpinan', __name__, url_prefix='/pimpinan')


@bp.get('/')
@roles_required('admin', 'pimpinan')
def index():
    entries = [('Analitik periode', 'admin.insights'), ('Laporan dan validasi', 'reports.index'), ('Evaluasi Machine Learning', 'ml.index'), ('Peringkat simulasi', 'survey_lab.ranking')]
    return render_template('core/staff_dashboard.html', title='Dashboard Pimpinan',
                           entries=[(label, url_for(endpoint)) for label, endpoint in entries])
