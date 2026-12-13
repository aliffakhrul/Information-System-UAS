def test_display_formatters():
    from app.presentation.formatters import percent,number,rupiah,metric
    assert percent(20)=='20%'
    assert percent('40.0000')=='40%'
    assert metric(.85)=='85%'
    assert number('2.00')=='2'
    assert rupiah(2000000)=='Rp2.000.000'


def test_lucide_sprite_and_inline_shapes():
    from pathlib import Path
    from xml.etree import ElementTree as ET
    from app import create_app
    from flask import render_template_string
    root=ET.parse('app/static/vendor/lucide/sprite.svg').getroot()
    assert len(root)==23
    app=create_app('testing')
    with app.test_request_context():
        html=render_template_string("{% from 'components/icons.html' import icon %}{{ icon('panel-left') }}{{ icon('log-out') }}")
        assert 'viewBox="0 0 24 24"' in html and '<use' not in html
        assert '<path' in html or '<rect' in html

