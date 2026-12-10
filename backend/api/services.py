from django.db import transaction

from .models import Aday


@transaction.atomic
def purge_legacy_candidate_records(*, identifiers):
    """
    Eski Aday / Kurs* / Sinav* başvuru tablolarındaki eşleşen kayıtları ve
    dosya referanslarını kalıcı olarak temizler.
    """
    cleaned = [str(item).strip() for item in (identifiers or []) if str(item or '').strip()]
    if not cleaned:
        return []

    files_to_delete = []
    candidates = list(Aday.objects.filter(tc_pasaport_no__in=cleaned))
    for candidate in candidates:
        for rel_name in (
            'kursyuzyuze_basvurulari',
            'kurscevrimici_basvurulari',
            'sinavyuzyuze_basvurulari',
            'sinavcevrimici_basvurulari',
        ):
            manager = getattr(candidate, rel_name, None)
            if manager is None:
                continue
            for app in manager.all():
                kimlik = getattr(app, 'kimlik_dosyasi', None)
                if kimlik and kimlik.name:
                    files_to_delete.append((kimlik.storage, kimlik.name))
                indirim = getattr(app, 'indirim_belgesi', None)
                if indirim and indirim.name:
                    files_to_delete.append((indirim.storage, indirim.name))

    if candidates:
        Aday.objects.filter(id__in=[c.id for c in candidates]).delete()

    return files_to_delete
