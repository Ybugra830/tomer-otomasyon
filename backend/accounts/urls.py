from django.urls import path
from .views import (
    AdminStudentDeleteView,
    CurrentUserMeView,
    ForcePasswordChangeView,
    InstructorCreateView,
    InstructorDetailUpdateDeleteView,
    InstructorListView,
    InstructorLoginView,
    InstructorResetPasswordView,
    LogoutView,
    StudentDocumentDownloadView,
    StudentLoginView,
    StudentProfileDetailView,
    StudentProfileUpdateView,
    StudentRegisterView,
)

urlpatterns = [
    path('login/student/', StudentLoginView.as_view(), name='student-login'),
    path('login/instructor/', InstructorLoginView.as_view(), name='instructor-login'),
    path('logout/', LogoutView.as_view(), name='account-logout'),
    path('register/student/', StudentRegisterView.as_view(), name='student-register'),
    path('me/', CurrentUserMeView.as_view(), name='current-user-me'),
    path('profile/', StudentProfileDetailView.as_view(), name='student-profile'),
    path('profile/update/', StudentProfileUpdateView.as_view(), name='student-profile-update'),
    path('documents/<int:student_id>/<str:doc_type>/', StudentDocumentDownloadView.as_view(), name='student-document-download'),
    path('student/<int:student_id>/', AdminStudentDeleteView.as_view(), name='admin-student-delete'),
    path('instructor/create/', InstructorCreateView.as_view(), name='instructor-create'),
    path('instructor/list/', InstructorListView.as_view(), name='instructor-list'),
    path('instructor/change-password/', ForcePasswordChangeView.as_view(), name='instructor-change-password'),
    path('instructor/<int:instructor_id>/reset-password/', InstructorResetPasswordView.as_view(), name='instructor-reset-password'),
    path('instructor/<int:instructor_id>/', InstructorDetailUpdateDeleteView.as_view(), name='instructor-detail'),
]
