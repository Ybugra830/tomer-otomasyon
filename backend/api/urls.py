from django.urls import path
from . import views

urlpatterns = [
    # Sağlık Kontrolü
    path('health/', views.health_check, name='health-check'),

    # Get İstekleri (Listeleme)
    path('uyruklar/', views.getUyruklar, name='uyruklar'),
    path('diller/', views.getDiller, name='diller'),
    path('seviyeler/', views.getSeviyeler, name='seviyeler'),
    path('subeler/', views.getSubeler, name='subeler'),
    path('indirimler/', views.getIndirimler, name='indirimler'),
    path('sinav-turleri/', views.getSinavTurleri, name='sinav-turleri'),

    # Post İstekleri (Kayıt Olma)
    path('basvuru-yap/', views.process_application, name='basvuru-yap'),

    # Admin Paneli Endpoints
    path('admin/dashboard-stats/', views.get_dashboard_stats, name='dashboard-stats'),
    path('admin-dashboard-bekleyenler/', views.get_admin_dashboard_data, name='admin-dashboard-bekleyenler'),
    path('basvuru-detay/<str:tc_no>/', views.get_application_detail, name='basvuru-detay'),
    path('basvuru-incele/<str:user_id>/', views.review_student_application, name='basvuru-incele'),
    path('instructor-dashboard-summary/', views.InstructorDashboardSummaryView.as_view(), name='instructor-dashboard-summary'),
]
