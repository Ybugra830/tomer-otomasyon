from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole, IsPasswordChangeCompleted, _is_admin
from tomer_core.pagination import AdminStandardPagination

from .selectors import experiment_event_list_for_admin
from .serializers import ExperimentEventCreateSerializer, ExperimentEventLogSerializer
from .services import experiment_event_log_create


STUDENT_ALLOWED_TASK_CODES = {'', 'G1', 'G2', 'G3'}
STAFF_ONLY_ACTION_TYPES = {
    'EXAM_ASSIGN',
    'WRITING_GRADE',
    'LEVEL_UP',
    'LEVEL_EVALUATION_SAVE',
    'CERTIFICATE_ASSIGN',
}
STAFF_ONLY_ACTION_PREFIXES = ('ADMIN_', 'INSTRUCTOR_')


class ExperimentEventCreateView(APIView):
    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def post(self, request):
        raw_task_code = str(request.data.get('task_code') or '').strip().upper()
        raw_action_type = str(request.data.get('action_type') or '').strip().upper()
        is_admin = _is_admin(request.user)
        user_type = str(getattr(request.user, 'user_type', '') or '').strip().upper()

        if not is_admin:
            if raw_task_code == 'ADMIN' or raw_action_type.startswith('ADMIN_'):
                return Response(
                    {'error': 'Yönetici olay kodları yalnızca ADMIN kullanıcıları tarafından kaydedilebilir.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if user_type != 'INSTRUCTOR':
                if (
                    raw_task_code not in STUDENT_ALLOWED_TASK_CODES
                    or raw_action_type in STAFF_ONLY_ACTION_TYPES
                    or raw_action_type.startswith(STAFF_ONLY_ACTION_PREFIXES)
                ):
                    return Response(
                        {'error': 'Bu görev kodu veya olay türü yalnızca yetkili personel tarafından kaydedilebilir.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )

        serializer = ExperimentEventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        validated = serializer.validated_data
        event = experiment_event_log_create(
            actor=request.user,
            **validated,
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
