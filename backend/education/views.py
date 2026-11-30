from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from pathlib import Path
from django.db import transaction
from django.http import FileResponse
from django.urls import reverse
from django.utils import timezone
from .models import (
    CEFR_LEVEL_CHOICES, CourseMaterial, InstructorTask, LiveClass,
    MaterialCategory, StudentCertificate, StudentNote,
)
from accounts.models import StudentProfile, CustomUser
from accounts.permissions import IsStudentRole
from accounts.language_utils import (
    canonicalize_language,
    filter_profiles_by_language,
    get_instructor_language,
    get_language_aliases,
    get_language_display,
    get_student_language,
)
from exams.level_rules import get_student_level_status


# ==============================================================================
# YARDIMCI: Dil eşleştirme fonksiyonu (Tüm view'larda tutarlılık sağlar)
# InstructorProfile.department 'turkce','ingilizce','almanca' gibi
# StudentProfile.language 'Türkçe','İngilizce','Almanca' gibi
# CourseMaterial.language 'turkce','ingilizce','almanca' gibi
# ==============================================================================

LANGUAGE_ALIASES = get_language_aliases()

MAX_TASK_FILE_SIZE = 50 * 1024 * 1024
TASK_FILE_KINDS = {
    '.pdf': 'pdf',
    '.mp3': 'audio',
    '.wav': 'audio',
    '.ogg': 'audio',
    '.m4a': 'audio',
    '.mp4': 'video',
    '.webm': 'video',
    '.doc': 'document',
    '.docx': 'document',
    '.jpg': 'image',
    '.jpeg': 'image',
    '.png': 'image',
    '.gif': 'image',
    '.webp': 'image',
}
MAX_CERTIFICATE_FILE_SIZE = 10 * 1024 * 1024
CEFR_LEVEL_ORDER = [value for value, _label in CEFR_LEVEL_CHOICES]


def _normalize_language(raw_value):
    return canonicalize_language(raw_value)


def _get_display_language(canonical_key):
    return get_language_display(canonical_key)


def _get_instructor_language(user):
    return get_instructor_language(user)


def _get_student_language(user):
    return get_student_language(user)


def _filter_students_by_language(instructor_canonical_lang):
    return filter_profiles_by_language(
        StudentProfile.objects.select_related('user'),
        instructor_canonical_lang,
    )


def _get_task_file_kind(file_name):
    return TASK_FILE_KINDS.get(Path(file_name or '').suffix.lower())


def _validate_task_file(uploaded_file):
    if not uploaded_file:
        return 'Görev dosyası zorunludur.'
    if uploaded_file.size > MAX_TASK_FILE_SIZE:
        return 'Dosya boyutu en fazla 50 MB olabilir.'
    if not _get_task_file_kind(uploaded_file.name):
        return (
            'Desteklenmeyen dosya türü. PDF, ses, video, Word belgesi '
            'veya görsel yükleyebilirsiniz.'
        )
    return None


def _validate_certificate_file(uploaded_file):
    if not uploaded_file:
        return 'Sertifika PDF dosyası zorunludur.'
    if uploaded_file.size > MAX_CERTIFICATE_FILE_SIZE:
        return 'Sertifika dosyası en fazla 10 MB olabilir.'
    if Path(uploaded_file.name or '').suffix.lower() != '.pdf':
        return 'Sertifika yalnızca PDF formatında yüklenebilir.'
    if (uploaded_file.content_type or '').lower() not in ('application/pdf', 'application/octet-stream'):
        return 'Geçersiz PDF içerik türü.'

    signature = uploaded_file.read(5)
    uploaded_file.seek(0)
    if signature != b'%PDF-':
        return 'Yüklenen dosya geçerli bir PDF değil.'
    return None


# ==============================================================================
# 1) ÖĞRENCİ DERS MATERYALLERİ LİSTESİ (Madde 6 Backend)
# ==============================================================================
class CourseMaterialListView(APIView):
    """
    Öğrenci paneli: Sadece öğrencinin diline ait materyalleri getirir.
    Kategoriye göre gruplar (Gramer, Dinleme, Okuma vb.)
    Her materyal objesinde 'material_type' alanı frontend'de PDF/Ses/Video
    ayırımını yapabilmesi için icon_type olarak döner.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if not user.user_type or str(user.user_type).strip().upper() != 'STUDENT':
            return Response({'error': 'Bu sayfayı sadece öğrenciler görebilir.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            profile = user.student_profile
        except Exception:
            return Response({'error': 'Öğrenci profili bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        # Normalize edip canonical key olarak al (Örn: 'Türkçe' → 'turkce')
        student_lang = _normalize_language(profile.language)

        # ÖNEMLİ: icontains ile esnek eşleşme – 'turkce' keyword'ü 'turkce' alanıyla eşleşir
        if student_lang:
            materials = CourseMaterial.objects.filter(
                language__icontains=student_lang
            ).select_related('category')
        else:
            materials = CourseMaterial.objects.none()

        grouped_materials = {}
        for cat in MaterialCategory.objects.all():
            grouped_materials[cat.name] = []

        for mat in materials:
            cat_name = mat.category.name if mat.category else 'Genel'
            if cat_name not in grouped_materials:
                grouped_materials[cat_name] = []

            grouped_materials[cat_name].append({
                'id': mat.id,
                'title': mat.title,
                'file_url': request.build_absolute_uri(mat.file.url) if mat.file else None,
                'file_size': mat.file_size,
                'material_type': mat.category.icon_type if mat.category else 'pdf',
                'icon_type': mat.category.icon_type if mat.category else 'pdf',
                'language': mat.language,
                'level': mat.level,
                'created_at': mat.created_at.strftime("%d.%m.%Y"),
            })

        return Response(grouped_materials, status=status.HTTP_200_OK)


# ==============================================================================
# 2) ÖĞRENCİ NOT SİSTEMİ (Madde 6 Backend - GET/POST)
# ==============================================================================
class StudentNoteView(APIView):
    """
    GET ?material_id=X → Öğrencinin o materyale ait varsa notunu getirir.
    POST {material_id, note_text} → Notu kaydeder (varsa günceller, yoksa oluşturur).
    """
    permission_classes = [IsStudentRole]

    def get(self, request):
        material_id = request.query_params.get('material_id')
        if not material_id:
            return Response({'error': 'material_id gerekli.'}, status=status.HTTP_400_BAD_REQUEST)

        note = StudentNote.objects.filter(student=request.user, material_id=material_id).first()
        if note:
            return Response({
                'note_text': note.note_text,
                'updated_at': note.updated_at.strftime("%d.%m.%Y %H:%M") if note.updated_at else None
            }, status=status.HTTP_200_OK)
        return Response({'note_text': ''}, status=status.HTTP_200_OK)

    def post(self, request):
        material_id = request.data.get('material_id')
        note_text = request.data.get('note_text', '')

        if not material_id:
            return Response({'error': 'material_id gerekli.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            material = CourseMaterial.objects.get(id=material_id)
        except CourseMaterial.DoesNotExist:
            return Response({'error': 'Materyal bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        note, created = StudentNote.objects.update_or_create(
            student=request.user,
            material=material,
            defaults={'note_text': note_text}
        )

        return Response({
            'message': 'Not başarıyla kaydedildi!',
            'note_text': note.note_text,
            'updated_at': note.updated_at.strftime("%d.%m.%Y %H:%M") if note.updated_at else None
        }, status=status.HTTP_200_OK)


# ==============================================================================
# 3) EĞİTMEN MATERYAL YÜKLEME (Madde 3 - uploaded_by fix + Madde 2 uyumu)
# ==============================================================================
class InstructorMaterialUploadView(APIView):
    """
    Eğitmen materyal yükleme:
    - target='all_class' veya 'Tüm Sınıfa Gönder' → CourseMaterial oluştur (uploaded_by=user KESİNLİKLE SET EDİLİR)
    - target='individual' veya 'Bireysel Öğrenciye Gönder' → InstructorTask oluştur
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Sadece eğitmenler materyal yükleyebilir.'}, status=403)

        try:
            title = request.data.get('title')
            # Frontend'den gelen farklı key isimlerini tolere et
            target = request.data.get('target') or request.data.get('targetType') or ''
            material_type_name = (
                request.data.get('type')
                or request.data.get('materialType')
                or request.data.get('task_type')
                or 'Genel'
            )
            file = request.FILES.get('file')

            if not file or not title:
                return Response({'error': 'Başlık ve dosya zorunludur!'}, status=400)

            # Kategori metin olarak geliyorsa veritabanında bul veya oluştur
            # icon_type otomatik belirle: dosya uzantısına göre
            file_ext = file.name.rsplit('.', 1)[-1].lower() if '.' in file.name else ''
            if file_ext in ('mp3', 'wav', 'ogg', 'm4a'):
                auto_icon = 'audio'
            elif file_ext in ('mp4', 'avi', 'mkv', 'mov', 'webm'):
                auto_icon = 'video'
            else:
                auto_icon = 'pdf'

            category, _ = MaterialCategory.objects.get_or_create(
                name=material_type_name,
                defaults={'icon_type': auto_icon}
            )

            # Eğitmenin branşını canonical key olarak al
            instructor_lang = _get_instructor_language(user)

            # Frontend'den gelen target değerini normalize et
            target_normalized = target.strip().lower()

            # ----- TÜM SINIFA GÖNDER -----
            if target_normalized in ['all_class', 'tüm sınıfa gönder', 'all', 'tum_sinifa']:
                material = CourseMaterial.objects.create(
                    title=title,
                    category=category,
                    language=instructor_lang,  # canonical key: 'turkce', 'ingilizce' vb.
                    level=request.data.get('level', 'B1'),
                    file=file,
                    file_size=f"{file.size / (1024*1024):.1f} MB",
                    uploaded_by=user,  # ★ KRİTİK FIX (Madde 3): Arşive düşmesi için ZORUNLU
                )
                return Response({'message': 'Materyal tüm sınıfa başarıyla eklendi!'}, status=200)

            # ----- BİREYSEL ÖĞRENCİYE GÖNDER -----
            elif target_normalized in ['individual', 'bireysel öğrenciye gönder', 'bireysel', 'individual_student']:
                student_id = request.data.get('student_id')
                if not student_id:
                    return Response({'error': 'Lütfen bir öğrenci seçin!'}, status=400)

                file_error = _validate_task_file(file)
                if file_error:
                    return Response({'error': file_error}, status=status.HTTP_400_BAD_REQUEST)

                try:
                    student = CustomUser.objects.get(id=student_id, user_type__iexact='STUDENT')
                except CustomUser.DoesNotExist:
                    return Response({'error': 'Seçilen öğrenci bulunamadı!'}, status=404)

                student_lang = _get_student_language(student)
                if not instructor_lang or not student_lang or instructor_lang != student_lang:
                    return Response(
                        {'error': 'Yalnızca kendi branşınızdaki öğrencilere görev atayabilirsiniz.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                task = InstructorTask.objects.create(
                    instructor=user,
                    student=student,
                    title=title,
                    task_type=material_type_name,
                    message=request.data.get('message', ''),
                    file=file
                )
                return Response({
                    'id': task.id,
                    'message': f'Görev {student.first_name} adlı öğrenciye atandı!',
                }, status=status.HTTP_201_CREATED)

            else:
                return Response({'error': f'Geçersiz hedef türü: {target}'}, status=400)

        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({'error': f'SUNUCU HATASI: {str(e)}'}, status=500)


# ==============================================================================
# 4) EĞİTMEN ARŞİV GÖRÜNÜMÜ (Madde 5 - Öğrenci dil bilgisi eklendi)
# ==============================================================================
class InstructorArchiveView(APIView):
    """
    Eğitmenin gönderdiği tüm materyalleri (CourseMaterial + InstructorTask) listeler.
    ★ Madde 5 Fix: Her InstructorTask kaydında öğrencinin öğrendiği dil de döndürülür.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        archive = []

        # 1) Hocanın yüklediği CourseMaterial'ler (Tüm Sınıf)
        for mat in CourseMaterial.objects.filter(uploaded_by=user).order_by('-created_at'):
            archive.append({
                'id': f'mat_{mat.id}',
                'title': mat.title,
                'type': mat.category.icon_type if mat.category else 'pdf',
                'target': 'Tüm Sınıf',
                'target_language': _get_display_language(mat.language),  # ★ Madde 5: Dil bilgisi
                'file_url': request.build_absolute_uri(mat.file.url) if mat.file else None,
                'date': mat.created_at.strftime("%d %B %Y"),
                'timestamp': mat.created_at.timestamp(),
            })

        # 2) Hocanın gönderdiği InstructorTask'ler (Bireysel)
        for task in InstructorTask.objects.filter(instructor=user).select_related('student').order_by('-created_at'):
            # ★ Madde 5: Öğrencinin öğrendiği dili profil üzerinden al
            student_lang_display = ''
            try:
                sp = task.student.student_profile
                student_lang_display = _get_display_language(_normalize_language(sp.language))
            except Exception:
                student_lang_display = ''

            student_full = f'{task.student.first_name} {task.student.last_name}'
            if student_lang_display:
                student_full += f' - {student_lang_display}'

            archive.append({
                'id': f'task_{task.id}',
                'title': task.title or task.task_type,
                'type': task.task_type,
                'target': student_full,  # ★ Madde 5: "Berat Taha - İngilizce" formatı
                'target_language': student_lang_display,
                'file_url': request.build_absolute_uri(task.file.url) if task.file else None,
                'date': task.created_at.strftime("%d %B %Y"),
                'timestamp': task.created_at.timestamp(),
            })

        # Tarih sırasına göre sırala (en yeni önce)
        archive.sort(key=lambda x: x['timestamp'], reverse=True)

        return Response(archive, status=status.HTTP_200_OK)


# ==============================================================================
# 5) EĞİTMEN ÖĞRENCİ LİSTESİ (Madde 4 - Esnek dil eşleşmesi)
# ==============================================================================
class InstructorStudentListView(APIView):
    """
    Eğitmenin branşındaki öğrencileri dropdown için döndürür.
    ★ Madde 4 Fix: __iexact yerine LANGUAGE_ALIASES üzerinden icontains OR sorgusu.
    ★ Madde 5 Fix: Her öğrenciye language alanı da eklendi.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        instructor_lang = _get_instructor_language(user)

        # ★ Madde 4: Esnek filtreleme – tüm dil varyasyonlarını yakala
        students = _filter_students_by_language(instructor_lang)

        data = []
        for sp in students:
            u = sp.user
            lang_display = _get_display_language(_normalize_language(sp.language))
            data.append({
                'id': u.id,
                'full_name': f'{u.first_name} {u.last_name}',
                'language': lang_display,  # ★ Madde 5: Dropdown'da ve arşivde dil bilgisi
                'level': sp.level,
            })
        return Response(data, status=status.HTTP_200_OK)


# ==============================================================================
# 6) ÖĞRENCİ EĞİTMEN GÖREVLERİ (GET / PATCH)
# Tam URL: /api/education/student/tasks/
# ==============================================================================
class StudentMyTasksView(APIView):
    """
    GET  → Öğrenciye atanmış tamamlanmamış InstructorTask'ları listeler.
    PATCH → Öğrenci kendi görevinin is_completed durumunu değiştirir.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'STUDENT':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        tasks = InstructorTask.objects.filter(
            student=user,
            is_completed=False,
        ).select_related('instructor').order_by('-created_at')

        data = []
        for task in tasks:
            # Hocanın adı ve maili
            if task.instructor:
                instructor_name = f"{task.instructor.first_name} {task.instructor.last_name} Hoca"
                instructor_email = task.instructor.email
            else:
                instructor_name = "Eğitmen"
                instructor_email = None

            # Başlık: boşsa message'ın ilk 30 karakteri
            title = task.title
            if not title:
                if task.message and len(task.message) > 30:
                    title = task.message[:30] + '...'
                elif task.message:
                    title = task.message
                else:
                    title = "İsimsiz Görev"

            # Görev tipi normalize
            task_type_raw = (task.task_type or 'pdf').strip().lower()
            file_name = Path(task.file.name).name if task.file else None

            data.append({
                'id': task.id,
                'instructor_name': instructor_name,
                'instructor_email': instructor_email,
                'title': title,
                'task_type': task_type_raw,
                'message': task.message or '',
                'file_url': request.build_absolute_uri(task.file.url) if task.file else None,
                'file_name': file_name,
                'file_kind': _get_task_file_kind(file_name),
                'is_completed': task.is_completed,
                'created_at': task.created_at.strftime("%d %B %Y"),
            })

        return Response(data, status=status.HTTP_200_OK)

    def patch(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'STUDENT':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        task_id = request.data.get('task_id')
        is_completed = request.data.get('is_completed')

        if task_id is None or is_completed is None:
            return Response(
                {'error': 'task_id ve is_completed zorunludur.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            task = InstructorTask.objects.get(id=task_id, student=user)
            task.is_completed = bool(is_completed)
            task.save()
            return Response({
                'message': 'Görev durumu güncellendi.',
                'is_completed': task.is_completed
            }, status=status.HTTP_200_OK)
        except InstructorTask.DoesNotExist:
            return Response(
                {'error': 'Görev bulunamadı veya yetkiniz yok.'},
                status=status.HTTP_404_NOT_FOUND
            )


# ============================================================================
# 7) SERTİFİKA YÖNETİMİ
# ============================================================================
class InstructorAssignCertificateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        user = request.user
        if str(getattr(user, 'user_type', '')).strip().upper() != 'INSTRUCTOR':
            return Response(
                {'error': 'Yalnızca eğitmenler sertifika yükleyebilir.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        student_id = request.data.get('student_id')
        level = str(request.data.get('level') or '').strip().upper()
        uploaded_file = request.FILES.get('certificate_file')

        if not student_id:
            return Response({'error': 'Öğrenci seçimi zorunludur.'}, status=status.HTTP_400_BAD_REQUEST)
        if level not in CEFR_LEVEL_ORDER:
            return Response({'error': 'Geçerli bir sertifika seviyesi seçin.'}, status=status.HTTP_400_BAD_REQUEST)

        file_error = _validate_certificate_file(uploaded_file)
        if file_error:
            return Response({'error': file_error}, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = CustomUser.objects.select_related('student_profile').get(
                id=student_id,
                user_type__iexact='STUDENT',
            )
        except CustomUser.DoesNotExist:
            return Response({'error': 'Öğrenci bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        instructor_language = _get_instructor_language(user)
        student_language = _get_student_language(student)
        if not instructor_language or instructor_language != student_language:
            return Response(
                {'error': 'Yalnızca kendi branşınızdaki öğrencilere sertifika atayabilirsiniz.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        level_status = get_student_level_status(student.student_profile)
        confirmed_level = level_status['confirmed_level']
        if not confirmed_level:
            return Response(
                {'error': 'Öğrencinin kesinleşmiş seviyesi bulunmuyor.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if CEFR_LEVEL_ORDER.index(level) > CEFR_LEVEL_ORDER.index(confirmed_level):
            return Response(
                {'error': f'{confirmed_level} seviyesinin üzerinde sertifika atanamaz.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_file_name = None
        with transaction.atomic():
            certificate = (
                StudentCertificate.objects.select_for_update()
                .filter(student=student, level=level)
                .first()
            )
            created = certificate is None
            if created:
                certificate = StudentCertificate(
                    student=student,
                    instructor=user,
                    level=level,
                )
            else:
                old_file_name = certificate.certificate_file.name
                certificate.instructor = user
                certificate.created_at = timezone.now()

            certificate.certificate_file = uploaded_file
            certificate.full_clean()
            certificate.save()

            if old_file_name and old_file_name != certificate.certificate_file.name:
                storage = certificate.certificate_file.storage
                transaction.on_commit(
                    lambda name=old_file_name, file_storage=storage: file_storage.delete(name)
                )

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
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if str(getattr(user, 'user_type', '')).strip().upper() != 'STUDENT':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        certificates = StudentCertificate.objects.filter(student=user).select_related('instructor')
        data = [
            {
                'id': certificate.id,
                'level': certificate.level,
                'created_at': certificate.created_at.isoformat(),
                'instructor_name': (
                    f'{certificate.instructor.first_name} {certificate.instructor.last_name}'.strip()
                    or certificate.instructor.username
                ),
                'download_url': request.build_absolute_uri(
                    reverse('student-certificate-download', kwargs={'certificate_id': certificate.id})
                ),
            }
            for certificate in certificates
        ]
        return Response(data, status=status.HTTP_200_OK)


class StudentCertificateDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, certificate_id):
        user = request.user
        if str(getattr(user, 'user_type', '')).strip().upper() != 'STUDENT':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            certificate = StudentCertificate.objects.get(id=certificate_id, student=user)
        except StudentCertificate.DoesNotExist:
            return Response({'error': 'Sertifika bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        if not certificate.certificate_file:
            return Response({'error': 'Sertifika dosyası bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        return FileResponse(
            certificate.certificate_file.open('rb'),
            as_attachment=True,
            filename=f'TOMER_{certificate.level}_Sertifika.pdf',
            content_type='application/pdf',
        )


# ==============================================================================
# 8) CANLI DERS - EĞİTMEN (GET / POST / PATCH)
# ==============================================================================
class InstructorLiveClassView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        active = LiveClass.objects.filter(instructor=user, is_active=True).order_by('-created_at').first()
        if active:
            return Response({
                'id': active.id,
                'meet_link': active.meet_link,
                'is_active': True,
                'created_at': active.created_at.strftime("%d %B %Y - %H:%M"),
            })
        return Response({'is_active': False, 'meet_link': None})

    def post(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        meet_link = request.data.get('meet_link', '').strip()
        if not meet_link:
            return Response({'error': 'meet_link zorunludur.'}, status=status.HTTP_400_BAD_REQUEST)

        # Önceki aktif linkleri pasif yap
        LiveClass.objects.filter(instructor=user, is_active=True).update(is_active=False)

        # Yeni aktif link oluştur
        live = LiveClass.objects.create(instructor=user, meet_link=meet_link, is_active=True)
        return Response({
            'message': 'Canlı ders linki başarıyla paylaşıldı.',
            'id': live.id,
            'meet_link': live.meet_link,
            'is_active': True,
        }, status=status.HTTP_201_CREATED)

    def patch(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'INSTRUCTOR':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        count = LiveClass.objects.filter(instructor=user, is_active=True).update(is_active=False)
        return Response({
            'message': f'{count} yayin sonlandirildi.',
            'is_active': False,
        })


# ==============================================================================
# 8) CANLI DERS - ÖĞRENCİ (GET)
# ==============================================================================
class StudentLiveClassView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.user_type or str(user.user_type).strip().upper() != 'STUDENT':
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        student_canonical_lang = _get_student_language(user)
        if not student_canonical_lang:
            return Response({'is_active': False, 'meet_link': None, 'message': 'Dil bilginiz bulunamadi.'})

        from accounts.models import InstructorProfile
        from django.db.models import Q

        aliases = LANGUAGE_ALIASES.get(student_canonical_lang, [student_canonical_lang])
        q = Q()
        for alias in aliases:
            q |= Q(department__icontains=alias)

        matching_instructor_ids = InstructorProfile.objects.filter(q).values_list('user_id', flat=True)

        active_live = LiveClass.objects.filter(
            instructor_id__in=matching_instructor_ids,
            is_active=True
        ).select_related('instructor').order_by('-created_at').first()

        if active_live:
            return Response({
                'is_active': True,
                'meet_link': active_live.meet_link,
                'instructor_name': f"{active_live.instructor.first_name} {active_live.instructor.last_name}",
                'created_at': active_live.created_at.strftime("%d %B %Y - %H:%M"),
            })

        return Response({
            'is_active': False,
            'meet_link': None,
            'message': 'Su an aktif bir canli yayin bulunmuyor.'
        })
