import logging
import mimetypes
from pathlib import Path

from django.http import FileResponse
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsInstructorRole, IsPasswordChangeCompleted, IsStudentRole
from tomer_core.datetime_utils import format_tr_datetime, format_tr_datetime_verbose

from .selectors import (
    course_material_for_download_get,
    course_materials_for_student,
    instructor_active_live_class_get,
    instructor_archive_querysets,
    instructor_students_queryset,
    instructor_task_for_download_get,
    student_active_live_class_get,
    student_certificate_for_download_get,
    student_certificates_queryset,
    student_note_get,
    student_pending_tasks_queryset,
)
from .serializers import (
    InstructorStudentSerializer,
    StudentCertificateSerializer,
    StudentTaskSerializer,
    serialize_grouped_course_materials,
    serialize_instructor_archive,
)
from .services import (
    MAX_CERTIFICATE_FILE_SIZE,
    MAX_TASK_FILE_SIZE,
    EducationServiceError,
    course_material_access_log,
    instructor_certificate_assign,
    instructor_live_class_create,
    instructor_live_class_end,
    instructor_material_delete,
    instructor_material_or_task_upload,
    instructor_task_delete,
    student_note_upsert,
    student_task_completion_update,
)

logger = logging.getLogger(__name__)


class CourseMaterialListView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        profile, student_lang, categories, materials = course_materials_for_student(
            student=request.user,
        )
        if profile is None:
            return Response(
                {'error': 'Öğrenci profili bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        course_material_access_log(
            student=request.user,
            canonical_language=student_lang,
            material_count=len(materials),
        )
        grouped = serialize_grouped_course_materials(
            categories=categories,
            materials=materials,
            request=request,
        )
        return Response(grouped, status=status.HTTP_200_OK)


class StudentNoteView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        material_id = request.query_params.get('material_id')
        if not material_id:
            return Response({'error': 'material_id gerekli.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            note = student_note_get(student=request.user, material_id=material_id)
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        if note:
            return Response({
                'note_text': note.note_text,
                'updated_at': format_tr_datetime(note.updated_at, default=None),
            }, status=status.HTTP_200_OK)
        return Response({'note_text': ''}, status=status.HTTP_200_OK)

    def post(self, request):
        try:
            note = student_note_upsert(
                student=request.user,
                material_id=request.data.get('material_id'),
                note_text=request.data.get('note_text', ''),
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Not başarıyla kaydedildi!',
            'note_text': note.note_text,
            'updated_at': format_tr_datetime(note.updated_at, default=None),
        }, status=status.HTTP_200_OK)


class InstructorMaterialUploadView(APIView):
    permission_classes = [IsInstructorRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        material_type_name = (
            request.data.get('type')
            or request.data.get('materialType')
            or request.data.get('task_type')
            or 'Genel'
        )
        try:
            result = instructor_material_or_task_upload(
                instructor=request.user,
                title=request.data.get('title'),
                target=request.data.get('target') or request.data.get('targetType') or '',
                material_type_name=material_type_name,
                uploaded_file=request.FILES.get('file'),
                level=request.data.get('level', 'B1'),
                student_id=request.data.get('student_id'),
                message=request.data.get('message', ''),
                max_task_file_size=MAX_TASK_FILE_SIZE,
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)
        except Exception:
            logger.exception('Materyal/görev yüklenirken beklenmeyen hata oluştu.')
            return Response(
                {'error': 'Materyal yüklenirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(result['payload'], status=result['status_code'])


class InstructorArchiveView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request):
        materials, tasks = instructor_archive_querysets(instructor=request.user)
        archive = serialize_instructor_archive(
            materials=materials,
            tasks=tasks,
            request=request,
        )
        return Response(archive, status=status.HTTP_200_OK)


class InstructorMaterialDeleteView(APIView):
    permission_classes = [IsInstructorRole]

    def delete(self, request, material_id):
        try:
            instructor_material_delete(instructor=request.user, material_id=material_id)
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InstructorTaskDeleteView(APIView):
    permission_classes = [IsInstructorRole]

    def delete(self, request, task_id):
        try:
            instructor_task_delete(instructor=request.user, task_id=task_id)
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InstructorStudentListView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request):
        students = instructor_students_queryset(instructor=request.user)
        serializer = InstructorStudentSerializer(students, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentMyTasksView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        tasks = student_pending_tasks_queryset(student=request.user)
        serializer = StudentTaskSerializer(tasks, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        try:
            task = student_task_completion_update(
                student=request.user,
                task_id=request.data.get('task_id'),
                is_completed=request.data.get('is_completed'),
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Görev durumu güncellendi.',
            'is_completed': task.is_completed,
        }, status=status.HTTP_200_OK)


class InstructorAssignCertificateView(APIView):
    permission_classes = [IsInstructorRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            certificate, created = instructor_certificate_assign(
                instructor=request.user,
                student_id=request.data.get('student_id'),
                level=request.data.get('level'),
                uploaded_file=request.FILES.get('certificate_file'),
                max_certificate_file_size=MAX_CERTIFICATE_FILE_SIZE,
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response(
            {
                'id': certificate.id,
                'level': certificate.level,
                'created': created,
                'message': 'Sertifika başarıyla yüklendi.' if created else 'Sertifika başarıyla güncellendi.',
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class StudentCertificateListView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        certificates = student_certificates_queryset(student=request.user)
        serializer = StudentCertificateSerializer(
            certificates,
            many=True,
            context={'request': request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentCertificateDownloadView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request, certificate_id):
        certificate = student_certificate_for_download_get(
            student=request.user,
            certificate_id=certificate_id,
        )
        if certificate is None:
            return Response({'error': 'Sertifika bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)
        if not certificate.certificate_file:
            return Response({'error': 'Sertifika dosyası bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            file_handle = certificate.certificate_file.open('rb')
        except (FileNotFoundError, OSError):
            return Response(
                {'error': 'Sertifika dosyası depolama alanında bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=f'TOMER_{certificate.level}_Sertifika.pdf',
            content_type='application/pdf',
        )


def _stream_protected_file(file_field, *, fallback_name):
    if not file_field or not file_field.name:
        return Response({'error': 'Dosya bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)
    try:
        file_handle = file_field.open('rb')
    except (FileNotFoundError, OSError):
        return Response(
            {'error': 'Dosya depolama alanında bulunamadı.'},
            status=status.HTTP_404_NOT_FOUND,
        )

    filename = Path(file_field.name).name or fallback_name
    content_type, _ = mimetypes.guess_type(filename)
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=filename,
        content_type=content_type or 'application/octet-stream',
    )


class CourseMaterialDownloadView(APIView):
    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def get(self, request, material_id):
        try:
            material = course_material_for_download_get(
                user=request.user,
                material_id=material_id,
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return _stream_protected_file(
            material.file,
            fallback_name=f'material_{material.id}',
        )


class InstructorTaskDownloadView(APIView):
    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def get(self, request, task_id):
        try:
            task = instructor_task_for_download_get(
                user=request.user,
                task_id=task_id,
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return _stream_protected_file(
            task.file,
            fallback_name=f'task_{task.id}',
        )


class InstructorLiveClassView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request):
        active = instructor_active_live_class_get(instructor=request.user)
        if active:
            return Response({
                'id': active.id,
                'meet_link': active.meet_link,
                'is_active': True,
                'created_at': format_tr_datetime_verbose(active.created_at),
            })
        return Response({'is_active': False, 'meet_link': None})

    def post(self, request):
        try:
            live = instructor_live_class_create(
                instructor=request.user,
                meet_link=request.data.get('meet_link', ''),
            )
        except EducationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Canlı ders linki başarıyla paylaşıldı.',
            'id': live.id,
            'meet_link': live.meet_link,
            'is_active': True,
        }, status=status.HTTP_201_CREATED)

    def patch(self, request):
        count = instructor_live_class_end(instructor=request.user)
        return Response({
            'message': f'{count} yayin sonlandirildi.',
            'is_active': False,
        })


class StudentLiveClassView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        student_lang, active_live = student_active_live_class_get(student=request.user)
        if not student_lang:
            return Response({
                'is_active': False,
                'meet_link': None,
                'message': 'Dil bilginiz bulunamadi.',
            })

        if active_live:
            return Response({
                'is_active': True,
                'meet_link': active_live.meet_link,
                'instructor_name': f'{active_live.instructor.first_name} {active_live.instructor.last_name}',
                'created_at': format_tr_datetime_verbose(active_live.created_at),
            })

        return Response({
            'is_active': False,
            'meet_link': None,
            'message': 'Su an aktif bir canli yayin bulunmuyor.',
        })
