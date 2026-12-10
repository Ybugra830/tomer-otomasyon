from django.urls import path

from .views import (
    AdminAnnouncementDeleteView,
    AdminAnnouncementListCreateView,
    InstructorAnnouncementDeleteView,
    InstructorAnnouncementView,
    StudentAnnouncementView,
    StudentNotificationCountView,
)


urlpatterns = [
    path('admin/announcements/', AdminAnnouncementListCreateView.as_view(), name='admin-announcements'),
    path(
        'admin/announcements/<int:announcement_id>/',
        AdminAnnouncementDeleteView.as_view(),
        name='admin-announcement-delete',
    ),
    path('instructor/announcements/', InstructorAnnouncementView.as_view(), name='instructor-announcements'),
    path(
        'instructor/announcements/<int:announcement_id>/',
        InstructorAnnouncementDeleteView.as_view(),
        name='instructor-announcement-delete',
    ),
    path('student/announcements/', StudentAnnouncementView.as_view(), name='student-announcements'),
    path('student/announcements/unread/', StudentNotificationCountView.as_view(), name='student-announcements-unread'),
]
