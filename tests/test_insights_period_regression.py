import csv
from io import StringIO

from app import create_app
from app.extensions import db
from app.models import PeriodeSeleksi, User


def test_insights_never_exports_wrong_period_for_explicit_invalid_id():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        admin = User(nama="Test Admin", email="period@example.test", role="admin",
                     password_hash="unused", is_active=True)
        first = PeriodeSeleksi(nama_periode="Test Active", status="aktif")
        second = PeriodeSeleksi(nama_periode="Test Draft", status="draft")
        db.session.add_all([admin, first, second])
        db.session.commit()
        admin_id, second_id = admin.id_user, second.id_periode
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(admin_id)
    for path in ("/admin/insights", "/admin/insights/export.csv"):
        for bad in ("not-an-id", "99999999"):
            assert client.get(path, query_string={"period_id": bad}).status_code == 404
    for query, expected in (({}, "Test Active"), ({"period_id": second_id}, "Test Draft")):
        response = client.get("/admin/insights/export.csv", query_string=query)
        assert response.status_code == 200
        rows = list(csv.reader(StringIO(response.data.decode("utf-8-sig"))))
        assert ["Periode", expected] in rows
