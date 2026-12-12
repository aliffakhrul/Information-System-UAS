from flask import Blueprint, abort
from flask_login import login_required

bp = Blueprint('admin', __name__, url_prefix='/admin')

@bp.get('/')
@login_required
def index():
    # Fail closed until role and ownership checks are implemented.
    abort(503)

