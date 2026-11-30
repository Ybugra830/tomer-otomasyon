from rest_framework.pagination import PageNumberPagination


class AdminStandardPagination(PageNumberPagination):
    """Admin listeleme uçları için standart sayfalama yapılandırması."""

    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
