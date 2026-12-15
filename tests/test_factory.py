def test_factory_serves_foundation_without_database():
    from app import create_app

    app = create_app('testing')
    response = app.test_client().get('/')
    assert response.status_code == 200
    assert b'BeaSelect' in response.data
    assert app.config['TESTING']
    assert set(['core', 'auth', 'admin', 'penilai', 'pimpinan', 'mahasiswa']) <= set(app.blueprints)
    with app.app_context():
        from app.extensions import db
        assert len(db.metadata.tables) == 16
