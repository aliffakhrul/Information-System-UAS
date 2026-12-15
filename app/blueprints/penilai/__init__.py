from flask import Blueprint, redirect, url_for
from app.services.access_service import roles_required

bp = Blueprint('penilai', __name__, url_prefix='/penilai')

@bp.get('/')
@roles_required('admin')
def index():
    return redirect(url_for('admin.index'))

