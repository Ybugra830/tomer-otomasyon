from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from tomer_core.pagination import AdminStandardPagination

from .selectors import experiment_event_list_for_admin
from .serializers import ExperimentEventCreateSerializer, ExperimentEventLogSerializer
from .services import experiment_event_log_create


class ExperimentEventCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ExperimentEventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        event = experiment_event_log_create(
            actor=request.user,
            **serializer.validated_data,
        )
        output = ExperimentEventLogSerializer(event)
        return Response(output.data, status=status.HTTP_201_CREATED)


class AdminExperimentEventListView(APIView):
    permission_classes = [IsAdminRole]
    pagination_class = AdminStandardPagination

    def get(self, request):
        queryset = experiment_event_list_for_admin(
            participant_code=request.query_params.get('participant_code'),
            task_code=request.query_params.get('task_code'),
            condition=request.query_params.get('condition'),
            is_technical_interruption=request.query_params.get('is_technical_interruption'),
            action_type=request.query_params.get('action_type'),
        )
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ExperimentEventLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
