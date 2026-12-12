from flask import Blueprint, render_template, abort
from flask_login import login_required
from app.services.foundation_service import MODULES

core = Blueprint('core', __name__)
auth = Blueprint('auth', __name__, url_prefix='/auth')

@core.get('/')
def index():
    return render_template('core/index.html', modules=MODULES)

@core.get('/health')
def health():
    return {'status': 'ok', 'scope': 'application', 'database': 'not_checked'}

@auth.get('/login')
def login():
    return render_template('core/pending.html', title='Autentikasi belum tersedia'), 503


def register_blueprints(app):
    app.register_blueprint(core)
    app.register_blueprint(auth)
    for name, title, description in MODULES:
        blueprint = Blueprint(name, __name__, url_prefix=f'/{name}')
        # Fail closed until backend implements identity AND role/ownership checks.
        def pending():
            abort(503)
        blueprint.add_url_rule('/', endpoint='index', view_func=login_required(pending))
        app.register_blueprint(blueprint)
