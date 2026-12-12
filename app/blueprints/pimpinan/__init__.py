from flask import Blueprint, render_template
from app.services.access_service import roles_required

bp = Blueprint('pimpinan', __name__, url_prefix='/pimpinan')

@bp.get('/')
@roles_required('pimpinan')
def index():
    from app.services.dashboard_service import dashboard_stats
    return render_template('core/dashboard.html',dashboard_stats=dashboard_stats())

