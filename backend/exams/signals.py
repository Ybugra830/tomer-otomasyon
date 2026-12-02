import logging

from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Question


logger = logging.getLogger(__name__)


def _delete_storage_file(storage, file_name):
    if not storage or not file_name:
        return
    try:
        if storage.exists(file_name):
            storage.delete(file_name)
    except Exception:
        logger.warning(
            'Yetim ses dosyası storage üzerinden silinemedi: %s',
            file_name,
            exc_info=True,
        )


@receiver(pre_save, sender=Question)
def track_previous_question_audio(sender, instance, **kwargs):
    """Güncelleme öncesi mevcut audio_file yolunu geçici olarak saklar."""
    if not instance.pk:
        instance._previous_audio_file = None
        return

    previous_name = (
        Question.objects.filter(pk=instance.pk)
        .values_list('audio_file', flat=True)
        .first()
    )
    instance._previous_audio_file = previous_name or None


@receiver(post_save, sender=Question)
def cleanup_replaced_question_audio(sender, instance, created, **kwargs):
    """Soru güncellendiğinde eski audio_file değiştiyse commit sonrası temizler."""
    previous_name = getattr(instance, '_previous_audio_file', None)
    instance._previous_audio_file = None

    if created or not previous_name:
        return

    current_name = instance.audio_file.name if instance.audio_file else ''
    if previous_name != current_name:
        storage = instance.audio_file.storage
        transaction.on_commit(
            lambda s=storage, name=previous_name: _delete_storage_file(s, name)
        )


@receiver(post_delete, sender=Question)
def cleanup_deleted_question_audio(sender, instance, **kwargs):
    """Soru silindiğinde ilişkili audio_file dosyasını commit sonrası temizler."""
    if not instance.audio_file or not instance.audio_file.name:
        return

    storage = instance.audio_file.storage
    file_name = instance.audio_file.name
    transaction.on_commit(
        lambda s=storage, name=file_name: _delete_storage_file(s, name)
    )
