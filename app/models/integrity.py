"""Cross-parent invariants not expressible by the source ERD's simple FKs."""
from sqlalchemy import event
from sqlalchemy.orm import Session
from app.models.entities import (Alternatif, Persyaratan, DokumenPendaftaran,
    Penilaian, SkalaPenilaian, BobotPeriode, VersiKonfigurasi, ProsesWP,
    DetailProsesWP, HasilWP, ValidasiNarasumber)


def parent(session, obj, relation, cls, key):
    related = getattr(obj, relation, None)
    if related is not None:
        return related
    value = getattr(obj, key)
    return session.get(cls, value) if value is not None else None


@event.listens_for(Session, 'before_flush')
def check_periods(session, context, instances):
    from sqlalchemy import inspect
    with session.no_autoflush:
        for obj in set(session.dirty) | set(session.deleted):
            state = inspect(obj)
            if not state.persistent:
                continue
            if isinstance(obj, VersiKonfigurasi):
                persisted=session.execute(__import__('sqlalchemy').select(VersiKonfigurasi.protocol_approved_at).where(VersiKonfigurasi.id_versi==obj.id_versi)).scalar_one_or_none()
                if persisted and any(state.attrs[key].history.has_changes() for key in ['inclusion_policy','protocol_reference','protocol_approved_by','protocol_approved_at']):
                    raise ValueError('Protokol disahkan tidak dapat diubah; klon versi baru.')
            if isinstance(obj, (ProsesWP, DetailProsesWP, HasilWP, Penilaian, ValidasiNarasumber)):
                changed = obj in session.deleted or session.is_modified(obj, include_collections=False)
                if changed:
                    raise ValueError('Riwayat proses, hasil dan penilaian tidak dapat ditimpa atau dilepas.')
            if isinstance(obj, __import__('app.models.entities',fromlist=['PeriodeSeleksi']).PeriodeSeleksi) and state.attrs.mode.history.has_changes():
                raise ValueError('Mode periode tidak dapat diubah; buat periode terpisah.')
            for key in ('id_periode', 'id_versi', 'id_bobot', 'id_kriteria'):
                if key in state.attrs and state.attrs[key].history.has_changes():
                    raise ValueError('Referensi induk tersimpan tidak dapat dipindahkan.')
            for relation in state.mapper.relationships:
                if relation.direction.name == 'MANYTOONE' and state.attrs[relation.key].history.has_changes():
                    raise ValueError('Relasi induk tersimpan tidak dapat dipindahkan.')
        for obj in set(session.new) | set(session.dirty):
            if isinstance(obj, DokumenPendaftaran):
                a = parent(session,obj,'alternatif',Alternatif,'id_alternatif')
                s = parent(session,obj,'syarat',Persyaratan,'id_syarat')
                if a and s and a.id_periode != s.id_periode:
                    raise ValueError('Dokumen dan persyaratan harus dalam periode yang sama.')
            elif isinstance(obj, Penilaian):
                a = parent(session,obj,'alternatif',Alternatif,'id_alternatif')
                scale = parent(session,obj,'skala',SkalaPenilaian,'id_skala')
                weight = parent(session,scale,'bobot',BobotPeriode,'id_bobot') if scale else None
                version = parent(session,weight,'versi',VersiKonfigurasi,'id_versi') if weight else None
                if a and version and a.id_periode != version.id_periode:
                    raise ValueError('Penilaian dan skala harus dalam periode yang sama.')
            elif isinstance(obj, HasilWP):
                a = parent(session,obj,'alternatif',Alternatif,'id_alternatif')
                process = parent(session,obj,'proses',ProsesWP,'id_proses')
                version = parent(session,process,'versi',VersiKonfigurasi,'id_versi') if process else None
                if a and version and a.id_periode != version.id_periode:
                    raise ValueError('Hasil dan alternatif harus dalam periode yang sama.')
            elif isinstance(obj, DetailProsesWP):
                process = parent(session,obj,'proses',ProsesWP,'id_proses')
                assessment = parent(session,obj,'penilaian',Penilaian,'id_nilai')
                scale = parent(session,assessment,'skala',SkalaPenilaian,'id_skala') if assessment else None
                weight = parent(session,scale,'bobot',BobotPeriode,'id_bobot') if scale else None
                if process and weight and process.id_versi != weight.id_versi:
                    raise ValueError('Detail WP harus menggunakan skala versi proses yang sama.')
