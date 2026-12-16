import pytest
from app import create_app
from app.extensions import db
from app.models import User


@pytest.mark.parametrize("target,expected", [
    ("//[invalid", "/user/"),
    ("https://example.test", "/user/"),
    ("/ml/prediksi", "/ml/prediksi"),
])
def test_authenticated_login_redirect(target, expected):
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        user = User(nama="Test User", email="redirect@example.test", role="user",
                    password_hash="unused", is_active=True)
        db.session.add(user)
        db.session.commit()
        user_id = user.id_user
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
    response = client.get("/auth/login", query_string={"next": target})
    assert response.status_code == 302
    assert response.location.endswith(expected)
