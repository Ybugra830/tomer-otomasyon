from django.utils import timezone

from .models import StudentExamResult, StudentExamSession


def exam_sessions_completed_today_count():
    """Bugün tamamlanan sınav oturumu sayısını salt-okunur olarak döndürür."""
    today = timezone.now().date()
    return StudentExamSession.objects.filter(
        is_completed=True,
        started_at__date=today,
    ).count()


def student_has_exam_result(*, user):
    """Öğrencinin kesinleşmiş sınav sonucu olup olmadığını salt-okunur kontrol eder."""
    return StudentExamResult.objects.filter(user=user).exists()
