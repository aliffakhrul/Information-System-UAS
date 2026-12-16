from flask import Blueprint, render_template, url_for
from app.services.access_service import roles_required

bp = Blueprint('penilai', __name__, url_prefix='/penilai')


@bp.get('/')
@roles_required('admin', 'penilai')
def index():
    entries = [('Data alternatif', 'evaluation.index'), ('Verifikasi berkas', 'registration.queue'), ('Weighted Product', 'wp.index'), ('Machine Learning', 'ml.index'), ('Laporan dan validasi', 'reports.index')]
    return render_template('core/staff_dashboard.html', title='Dashboard Penilai',
                           entries=[(label, url_for(endpoint)) for label, endpoint in entries])
