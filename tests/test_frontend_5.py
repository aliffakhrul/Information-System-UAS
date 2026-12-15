from test_mariadb import app,user,login


def test_prediction_next_is_local_and_role_safe(app):
    u=user('mahasiswa');c=app.test_client()
    from test_mariadb import token
    response=c.post('/auth/login?next=/ml/prediksi',data={'csrf_token':token(c,'/auth/login?next=/ml/prediksi'),'email':u.email,'password':'Password-test-123'})
    assert response.location=='/ml/prediksi'
    with c.session_transaction() as session:session.clear()
    from flask import g
    g.pop('_login_user',None)
    response=c.post('/auth/login?next=https://example.org',data={'csrf_token':token(c,'/auth/login'),'email':u.email,'password':'Password-test-123'})
    assert response.location.endswith('/mahasiswa/')


def test_report_hub_and_navigation_destinations(app):
    for role in ['admin','penilai','pimpinan','mahasiswa']:
        c=app.test_client();login(c,user(role,suffix='nav-'+role))
        response=c.get('/'+role+'/')
        assert response.status_code==200
        import re
        hrefs=re.findall(r'<a href="([^"]+)" title="[^"]+"',response.text)
        assert hrefs
        for href in hrefs:
            result=c.get(href.split('#')[0])
            assert result.status_code==200,(role,href,result.status_code)
        assert c.get('/laporan/').status_code==(200 if role in ['penilai','pimpinan'] else 403)


def test_role_navigation_has_real_destinations(app):
    c=app.test_client();login(c,user('penilai'))
    page=c.get('/penilai/')
    assert 'Ringkasan fondasi' not in page.text
    assert 'Data cleaning' in page.text
    assert 'aria-current="page"' in page.text
