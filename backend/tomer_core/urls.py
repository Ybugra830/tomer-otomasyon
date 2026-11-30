from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.core.exceptions import ObjectDoesNotExist
from django.urls import include, path
from rest_framework import status
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class ThrottledTokenObtainPairView(TokenObtainPairView):
    throttle_scope = 'auth'


class SafeTokenRefreshView(TokenRefreshView):
    """
    ROTATE_REFRESH_TOKENS=True durumunda silinmiş/bulunamayan kullanıcıya ait
    refresh token geldiğinde 500 DoesNotExist yerine temiz 401 döner.
    """

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except ObjectDoesNotExist:
            return Response(
                {
                    'detail': 'Token is invalid or user not found.',
                    'code': 'token_not_valid',
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    path('api/accounts/', include('accounts.urls')),
    path('api/exams/', include('exams.urls')),
    path('api/education/', include('education.urls')),
    path('api/communications/', include('communications.urls')),
    path('api/analytics/', include('analytics.urls')),
    path('api/token/', ThrottledTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', SafeTokenRefreshView.as_view(), name='token_refresh'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
