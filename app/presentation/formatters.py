from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext


def number(value, places=2):
    if value is None:
        return '—'

    try:
        decimal_value = Decimal(str(value))
        if not decimal_value.is_finite():
            return '—'

        places = int(places)
        integer_digits = max(decimal_value.adjusted() + 1, 1)
        with localcontext() as context:
            context.prec = max(context.prec, integer_digits + abs(places) + 2)
            decimal_value = decimal_value.quantize(
                Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
            )
        rendered = f'{decimal_value:,.{places}f}'
        if '.' in rendered:
            rendered = rendered.rstrip('0').rstrip('.')
        return rendered.replace(',', '~').replace('.', ',').replace('~', '.')
    except (InvalidOperation, ValueError, TypeError):
        return '—'


def percent(value, places=2):
    result = number(value, places)
    return result + '%' if result != '—' else result


def metric(value, places=2):
    if value is None:
        return '—'

    try:
        return percent(Decimal(str(value)) * 100, places)
    except (InvalidOperation, ValueError, TypeError):
        return '—'


def rupiah(value):
    result = number(value, 0)
    return 'Rp' + result if result != '—' else result


def status_label(value):
    labels = {
        'research_candidate': 'Kandidat penelitian (simulasi)',
        'research_excluded': 'Dikecualikan dari simulasi',
        'draft': 'Rancangan',
        'aktif': 'Aktif',
        'active': 'Aktif',
        'ditutup': 'Ditutup',
        'closed': 'Ditutup',
        'disahkan': 'Disahkan',
        'approved': 'Disahkan',
        'belum_diverifikasi': 'Belum diverifikasi',
        'perlu_perbaikan': 'Perlu perbaikan',
        'lolos': 'Lolos administrasi',
        'tidak_lolos': 'Tidak lolos administrasi',
        'valid': 'Valid',
        'tidak_valid': 'Perlu perbaikan',
        'nonaktif': 'Nonaktif',
        'benefit': 'Benefit (Semakin tinggi semakin baik)',
        'cost': 'Cost (Semakin rendah semakin baik)',
        'needs_verification': 'Perlu verifikasi',
        'consent_rejected': 'Tidak memberikan persetujuan',
        'excluded_administration': 'Tidak memenuhi administrasi',
        'incomplete': 'Belum lengkap',
    }
    return labels.get(str(value), str(value).replace('_', ' ').capitalize())


NAMES = {
    'C1': 'IPK',
    'C2': 'Penghasilan Orang Tua',
    'C3': 'Jumlah Tanggungan Keluarga',
    'C4': 'Prestasi',
    'C5': 'Keaktifan Organisasi',
}
SCALES = {
    'C4': [
        'Belum memiliki prestasi',
        'Tingkat fakultas',
        'Tingkat universitas',
        'Tingkat regional',
        'Tingkat nasional/internasional',
    ],
    'C5': [
        'Tidak mengikuti organisasi',
        'Anggota pasif',
        'Anggota aktif',
        'Pengurus/Koordinator Divisi',
        'Pengurus inti',
    ],
}


def criterion_name(criterion):
    return NAMES.get(criterion.kode, criterion.nama)


def scale_label(scale):
    code = scale.bobot.kriteria.kode
    # Only translate known baseline aliases, not arbitrary revised descriptions.
    if code in SCALES:
        aliases = {
            'C4': {
                'tidak ada', 'belum memiliki prestasi', 'fakultas',
                'tingkat fakultas', 'universitas', 'tingkat universitas',
                'regional', 'tingkat regional', 'nasional',
                'tingkat nasional/internasional',
            },
            'C5': {
                'tidak ada', 'tidak mengikuti', 'tidak mengikuti organisasi',
                'pasif', 'anggota pasif', 'aktif', 'anggota aktif', 'divisi',
                'pengurus/koordinator divisi', 'inti', 'pengurus inti',
            },
        }
        if (
            scale.deskripsi.strip().casefold() in aliases[code]
            and 1 <= scale.skor <= 5
        ):
            return SCALES[code][scale.skor - 1]
    return scale.deskripsi


def bound(value, code):
    if value is None:
        return 'Terbuka'
    if code == 'C2':
        return rupiah(value)
    if code == 'C3':
        return number(value, 0) + ' orang'
    return number(value, 2)


def register(app):
    filters = {
        'num': number,
        'percent': percent,
        'metric': metric,
        'rupiah': rupiah,
        'status_label': status_label,
        'criterion_name': criterion_name,
        'scale_label': scale_label,
        'bound': bound,
    }
    for name, formatter in filters.items():
        app.jinja_env.filters[name] = formatter
