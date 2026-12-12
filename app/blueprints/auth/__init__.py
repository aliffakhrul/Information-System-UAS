from flask import Blueprint, render_template

bp = Blueprint('auth', __name__, url_prefix='/auth')

@bp.get('/login')
def login():
    return render_template('core/pending.html', title='Autentikasi belum tersedia'), 503

