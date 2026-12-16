from flask import Blueprint,render_template
from sqlalchemy import select
from app.extensions import db
from app.models import ProsesWP
from app.services.access_service import roles_required

bp=Blueprint('reports',__name__,url_prefix='/laporan')

@bp.get('/validasi')
@bp.get('/')
@roles_required('admin', 'penilai', 'pimpinan')
def index():
    processes=db.session.scalars(select(ProsesWP).order_by(ProsesWP.id_proses.desc())).all()
    return render_template('reports/index.html',processes=processes)
