from django.urls import path

from .views import AdminExperimentEventListView, ExperimentEventCreateView


urlpatterns = [
    path('events/', ExperimentEventCreateView.as_view(), name='experiment-event-create'),
    path('admin/events/', AdminExperimentEventListView.as_view(), name='admin-experiment-event-list'),
]
