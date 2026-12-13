from flask import Blueprint, render_template
from app.services.foundation_service import MODULES

core = Blueprint('core', __name__)

@core.get('/')
def index():
    return render_template('public/landing.html')

@core.get('/health')
def health():
    return {'status': 'ok', 'scope': 'application', 'database': 'not_checked'}


def register_blueprints(app):
    from app.blueprints.auth import bp as auth
    from app.blueprints.admin import bp as admin
    from app.blueprints.penilai import bp as penilai
    from app.blueprints.pimpinan import bp as pimpinan
    from app.blueprints.mahasiswa import bp as mahasiswa
    from app.blueprints.registration import bp as registration
    from app.blueprints.configuration import bp as configuration
    from app.blueprints.evaluation import bp as evaluation
    from app.blueprints.wp import bp as wp
    from app.blueprints.preprocessing import bp as preprocessing
    from app.blueprints.ml import bp as ml
    from app.blueprints.reports import bp as reports
    from app.blueprints.research import bp as research
    for blueprint in (core, auth, admin, penilai, pimpinan, mahasiswa, registration, configuration, evaluation, wp, preprocessing, ml, reports, research):
        app.register_blueprint(blueprint)
