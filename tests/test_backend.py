import pytest
from app import create_app


def test_register_form_available():
    app = create_app('testing')
    assert app.test_client().get('/auth/register').status_code == 200
