from django.conf import settings
from django.db import models


class Announcement(models.Model):
    PRIORITY_CHOICES = [
        ('normal', 'Normal'),
        ('urgent', 'Acil'),
    ]

    TARGET_ROLE_CHOICES = [
        ('ALL', 'Tüm Sistem'),
        ('STUDENT', 'Sadece Öğrenciler'),
        ('INSTRUCTOR', 'Sadece Eğitmenler'),
    ]

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='announcements',
    )
    target_student = models.ForeignKey(
        'accounts.StudentProfile',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='personal_announcements',
    )
    title = models.CharField(max_length=255)
    content = models.TextField()
    is_system_wide = models.BooleanField(default=False, db_index=True)
    target_role = models.CharField(
        max_length=20,
        choices=TARGET_ROLE_CHOICES,
        default='STUDENT',
        db_index=True,
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default='normal',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
