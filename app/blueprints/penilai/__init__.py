from flask import Blueprint, render_template
from app.services.access_service import roles_required

bp = Blueprint('penilai', __name__, url_prefix='/penilai')

@bp.get('/')
@roles_required('penilai')
def index():
    from app.services.dashboard_service import dashboard_stats
    return render_template('core/dashboard.html',dashboard_stats=dashboard_stats())

