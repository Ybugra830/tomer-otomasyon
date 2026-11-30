from django.conf import settings
from django.db import models
from django.utils import timezone


class ExperimentEventLog(models.Model):
    TASK_CODE_CHOICES = [
        ('G1', 'G1 — Başvuru ve Kayıt Tamamlama'),
        ('G2', 'G2 — Atanmış Sınavı Çözme ve Gönderme'),
        ('G3', 'G3 — Ders Materyali ve Kesinleşmiş Kur Erişimi'),
        ('G4', 'G4 — Başvuru İnceleme ve Sınav Atama'),
        ('G5', 'G5 — Yazma Becerisi Değerlendirme'),
        ('G6', 'G6 — Kur Yerleştirme Kararı ve Geçmiş Doğrulama'),
        ('ADMIN', 'ADMIN — Yönetim Paneli İşlemi'),
    ]

    CONDITION_CHOICES = [
        ('A', 'A — Ayrı Form/Çizelge Düzeni'),
        ('B', 'B — Bütünleşik Web Otomasyonu'),
    ]

    participant_code = models.CharField(
        max_length=64,
        blank=True,
        default='',
        db_index=True,
    )
    task_code = models.CharField(
        max_length=16,
        choices=TASK_CODE_CHOICES,
        blank=True,
        default='',
        db_index=True,
    )
    condition = models.CharField(
        max_length=8,
        choices=CONDITION_CHOICES,
        default='B',
        db_index=True,
    )
    task_set = models.CharField(max_length=32, blank=True, default='')
    action_type = models.CharField(max_length=100, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='experiment_event_logs',
    )
    target_type = models.CharField(max_length=64, blank=True, default='')
    target_id = models.CharField(max_length=64, blank=True, default='')
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.FloatField(null=True, blank=True)
    is_success = models.BooleanField(default=True)
    error_type = models.CharField(max_length=100, blank=True, default='')
    is_technical_interruption = models.BooleanField(default=False, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['participant_code', 'task_code']),
            models.Index(fields=['condition', 'task_code']),
            models.Index(fields=['action_type', 'created_at']),
        ]

    def __str__(self):
        code = self.participant_code or (self.actor.username if self.actor_id else 'SYSTEM')
        return f'{code} | {self.task_code or "-"} | {self.action_type}'
