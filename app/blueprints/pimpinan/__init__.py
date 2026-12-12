from flask import Blueprint, abort
from flask_login import login_required

bp = Blueprint('pimpinan', __name__, url_prefix='/pimpinan')

@bp.get('/')
@login_required
def index():
    # Fail closed until role and ownership checks are implemented.
    abort(503)

