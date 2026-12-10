import json

from rest_framework import serializers

from .models import ExperimentEventLog


RESERVED_PARTICIPANT_CODES = {
    'ADMIN',
    'ADMINISTRATOR',
    'ROOT',
    'SUPERUSER',
    'SYSTEM',
    'STAFF',
    'INSTRUCTOR',
    'YONETICI',
    'YÖNETİCİ',
}
RESERVED_PARTICIPANT_PREFIXES = ('ADMIN_', 'ADMIN-', 'SYSTEM_', 'SYSTEM-', 'ROOT_')


class ExperimentEventCreateSerializer(serializers.Serializer):
    participant_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    task_code = serializers.ChoiceField(
        choices=[choice[0] for choice in ExperimentEventLog.TASK_CODE_CHOICES] + [''],
        required=False,
        allow_blank=True,
        default='',
    )
    condition = serializers.ChoiceField(
        choices=[choice[0] for choice in ExperimentEventLog.CONDITION_CHOICES],
        required=False,
        default='B',
    )
    task_set = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')
    action_type = serializers.CharField(max_length=100)
    target_type = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    target_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    started_at = serializers.DateTimeField(required=False, allow_null=True)
    finished_at = serializers.DateTimeField(required=False, allow_null=True)
    duration_seconds = serializers.FloatField(required=False, allow_null=True, min_value=0.0)
    is_success = serializers.BooleanField(required=False, default=True)
    error_type = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    is_technical_interruption = serializers.BooleanField(required=False, default=False)
    metadata = serializers.JSONField(required=False, default=dict)

    def validate_participant_code(self, value):
        cleaned = str(value or '').strip()
        upper = cleaned.upper()
        if upper in RESERVED_PARTICIPANT_CODES or upper.startswith(RESERVED_PARTICIPANT_PREFIXES):
            raise serializers.ValidationError(
                'Rezerve edilmiş sistem veya rol kodları participant_code olarak kullanılamaz.'
            )
        return cleaned

    def validate_metadata(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError('metadata alanı bir JSON nesnesi olmalıdır.')
        if len(json.dumps(value, ensure_ascii=False)) > 8192:
            raise serializers.ValidationError('metadata boyutu 8192 karakteri aşamaz.')
        return value

    def validate(self, attrs):
        started_at = attrs.get('started_at')
        finished_at = attrs.get('finished_at')
        if started_at and finished_at and started_at > finished_at:
            raise serializers.ValidationError({'finished_at': 'Bitiş zamanı başlangıç zamanından önce olamaz.'})
        return attrs


class ExperimentEventLogSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(source='actor.id', read_only=True, allow_null=True)
    actor_username = serializers.CharField(source='actor.username', read_only=True, allow_null=True)

    class Meta:
        model = ExperimentEventLog
        fields = [
            'id',
            'participant_code',
            'task_code',
            'condition',
            'task_set',
            'action_type',
            'actor_id',
            'actor_username',
            'target_type',
            'target_id',
            'started_at',
            'finished_at',
            'duration_seconds',
            'is_success',
            'error_type',
            'is_technical_interruption',
            'metadata',
            'created_at',
        ]
