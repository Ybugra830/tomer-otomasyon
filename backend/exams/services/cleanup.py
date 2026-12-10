from django.db import transaction
from django.db.models import Q

from ..models import (
    StudentAdaptiveAnswer,
    StudentAnswer,
    StudentExamAssignment,
    StudentExamResult,
    StudentExamSession,
    StudentLevelEvaluation,
    StudentWritingSubmission,
)


@transaction.atomic
def purge_user_exam_records(*, user):
    """
    Kullanıcıya bağlı tüm sınav, atama, oturum, cevap, sonuç ve kur değerlendirme
    kayıtlarını (on_delete=PROTECT dahil) kalıcı olarak siler.
    Eğitmenin başka öğrencilere yaptığı sınav atamalarında assigned_by alanı NULL yapılır.
    """
    StudentLevelEvaluation.objects.filter(
        Q(student=user) | Q(instructor=user)
    ).delete()
    StudentAnswer.objects.filter(student=user).delete()
    StudentWritingSubmission.objects.filter(student=user).delete()
    StudentExamResult.objects.filter(user=user).delete()
    StudentAdaptiveAnswer.objects.filter(session__student=user).delete()
    StudentExamSession.objects.filter(student=user).delete()
    StudentExamAssignment.objects.filter(student=user).delete()
    StudentExamAssignment.objects.filter(assigned_by=user).update(assigned_by=None)
    return []
