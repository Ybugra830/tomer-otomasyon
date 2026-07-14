import re
import unicodedata
from functools import lru_cache

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q

from .models import InstructorProfile


def normalize_language_text(value):
    normalized = unicodedata.normalize('NFKD', str(value or '').strip().casefold())
    return ''.join(
        character for character in normalized
        if not unicodedata.combining(character)
    ).replace('ı', 'i')


def _short_display_name(display_name):
    """Departman etiketindeki ilk dil adını döndürür."""
    first_word = str(display_name or '').strip().split(maxsplit=1)[0]
    return re.sub(r'^[^\wÇĞİÖŞÜçğıöşü]+|[^\wÇĞİÖŞÜçğıöşü]+$', '', first_word)


@lru_cache(maxsize=1)
def get_language_catalog():
    """Tek doğruluk kaynağı olarak modeldeki departman seçeneklerini kullanır."""
    return tuple(
        {
            'key': key,
            'display': display_name,
            'short_display': _short_display_name(display_name),
        }
        for key, display_name in InstructorProfile.DEPARTMENT_CHOICES
    )


def get_language_aliases():
    return {
        item['key']: list(dict.fromkeys(filter(None, (
            item['key'],
            item['short_display'],
            item['display'],
        ))))
        for item in get_language_catalog()
    }


def canonicalize_language(value):
    normalized_value = normalize_language_text(value)
    if not normalized_value:
        return ''

    for item in get_language_catalog():
        candidates = (
            item['key'],
            item['short_display'],
            item['display'],
        )
        if any(
            normalize_language_text(candidate) == normalized_value
            for candidate in candidates
            if candidate
        ):
            return item['key']

    for item in get_language_catalog():
        key = normalize_language_text(item['key'])
        short_display = normalize_language_text(item['short_display'])
        if (
            (key and key in normalized_value) or
            (short_display and short_display in normalized_value)
        ):
            return item['key']

    return ''


def get_language_display(value):
    canonical = canonicalize_language(value)
    for item in get_language_catalog():
        if item['key'] == canonical:
            return item['short_display'] or item['display']
    return str(value or '')


def language_query(field_name, value):
    canonical = canonicalize_language(value)
    aliases = get_language_aliases().get(canonical, [])
    if not aliases:
        return Q(pk__in=[])

    query = Q()
    for alias in aliases:
        query |= Q(**{f'{field_name}__iexact': alias})
        query |= Q(**{f'{field_name}__icontains': alias})
    return query


def filter_profiles_by_language(queryset, value):
    return queryset.filter(language_query('language', value))


def get_instructor_language(user):
    try:
        return canonicalize_language(user.instructor_profile.department)
    except (AttributeError, ObjectDoesNotExist):
        return ''


def get_student_language(user):
    try:
        return canonicalize_language(user.student_profile.language)
    except (AttributeError, ObjectDoesNotExist):
        return ''
