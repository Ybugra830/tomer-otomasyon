from django.urls import path
from .views import (
    CourseMaterialListView, StudentNoteView,
    InstructorMaterialUploadView, InstructorArchiveView, InstructorStudentListView,
    StudentMyTasksView,
    InstructorAssignCertificateView, StudentCertificateListView,
    StudentCertificateDownloadView,
    InstructorLiveClassView, StudentLiveClassView,
)

urlpatterns = [
    path('materials/', CourseMaterialListView.as_view(), name='material-list'),
    path('notes/', StudentNoteView.as_view(), name='student-notes'),
    path('instructor/upload/', InstructorMaterialUploadView.as_view(), name='instructor-upload'),
    path('instructor/archive/', InstructorArchiveView.as_view(), name='instructor-archive'),
    path('instructor/students/', InstructorStudentListView.as_view(), name='instructor-students'),
    path('student/tasks/', StudentMyTasksView.as_view(), name='student-tasks'),
    path('instructor/assign-certificate/', InstructorAssignCertificateView.as_view(), name='instructor-assign-certificate'),
    path('student/certificates/', StudentCertificateListView.as_view(), name='student-certificates'),
    path('student/certificates/<int:certificate_id>/download/', StudentCertificateDownloadView.as_view(), name='student-certificate-download'),
    path('instructor/live-class/', InstructorLiveClassView.as_view(), name='instructor-live-class'),
    path('student/live-class/', StudentLiveClassView.as_view(), name='student-live-class'),
]
