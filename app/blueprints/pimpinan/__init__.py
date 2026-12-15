from flask import Blueprint, redirect, url_for
from app.services.access_service import roles_required

bp = Blueprint('pimpinan', __name__, url_prefix='/pimpinan')

@bp.get('/')
@roles_required('admin')
def index():
    return redirect(url_for('reports.index'))

