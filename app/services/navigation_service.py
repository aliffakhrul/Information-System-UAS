from flask import url_for
from flask_login import current_user


ADMIN_NAVIGATION = (
    ('Dashboard', 'admin.index', 'layout-dashboard'),
    ('Analitik periode', 'admin.insights', 'chart-no-axes-column-increasing'),
    ('Pengguna', 'admin.users', 'users'),
    ('Periode seleksi', 'admin.periods', 'calendar'),
    ('Kriteria dan bobot', 'configuration.index', 'sliders-horizontal'),
    ('Data alternatif', 'evaluation.index', 'users'),
    ('Impor dan pembersihan data', 'preprocessing.index', 'upload'),
    ('Verifikasi berkas', 'registration.queue', 'clipboard-check'),
    ('Weighted Product', 'wp.index', 'calculator'),
    ('Machine Learning', 'ml.index', 'brain-circuit'),
    ('Laporan dan validasi', 'reports.index', 'download'),
    ('Peringkat simulasi', 'survey_lab.ranking', 'list-ordered'),
)

USER_NAVIGATION = (
    ('Dashboard', 'user.index', 'layout-dashboard'),
    ('Pendaftaran dan berkas', 'registration.index', 'file-text'),
    ('Riwayat pendaftaran', 'user.applications', 'history'),
    ('Eksperimen individual', 'user.individual_experiment', 'brain-circuit'),
    ('Prediksi kelayakan', 'ml.prediction', 'sparkles'),
    ('Simulasi', 'survey_lab.index', 'calculator'),
)


PENILAI_NAVIGATION = (
    ('Dashboard', 'penilai.index', 'layout-dashboard'),
    ('Data alternatif', 'evaluation.index', 'users'),
    ('Verifikasi berkas', 'registration.queue', 'clipboard-check'),
    ('Weighted Product', 'wp.index', 'calculator'),
    ('Machine Learning', 'ml.index', 'brain-circuit'),
    ('Laporan dan validasi', 'reports.index', 'download'),
    ('Peringkat simulasi', 'survey_lab.ranking', 'list-ordered'),
)

PIMPINAN_NAVIGATION = (
    ('Dashboard', 'pimpinan.index', 'layout-dashboard'),
    ('Analitik periode', 'admin.insights', 'chart-no-axes-column-increasing'),
    ('Laporan dan validasi', 'reports.index', 'download'),
    ('Machine Learning', 'ml.index', 'brain-circuit'),
    ('Peringkat simulasi', 'survey_lab.ranking', 'list-ordered'),
)

ROLE_NAVIGATION = {
    'admin': ADMIN_NAVIGATION, 'user': USER_NAVIGATION,
    'penilai': PENILAI_NAVIGATION, 'pimpinan': PIMPINAN_NAVIGATION,
}


def navigation():
    if not current_user.is_authenticated:
        return []
    entries = ROLE_NAVIGATION.get(current_user.role, ())
    return [(label, url_for(endpoint), icon) for label, endpoint, icon in entries]
