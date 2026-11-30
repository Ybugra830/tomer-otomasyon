# SPEC-01: Güvenlik, Yetkilendirme ve Ortam İzolasyonu (Faz 1)

## 1. Amaç ve Kapsam
Bu şartname, TÖMER Otomasyon projesindeki kritik güvenlik açıklarını kapatır, gizli yapılandırmaları koddan ayırır, merkezi rol tabanlı yetkilendirme (RBAC) katmanı kurar, tüm hassas uçlarda rol/branş/kayıt sahipliği kontrollerini zorunlu kılar ve Frontend isteklerini tek bir API istemcisinde toplar.

### Kapsam Dışı (Bu Fazda DOKUNULMAYACAK)
- Admin paneli yeni UI sayfaları (`SystemAnnouncements` işlevselliği, yeni eğitmen düzenleme UI) -> Faz 2.
- `exams/views.py` ve `education/views.py` büyük mimari parçalama -> Faz 3.
- `ExperimentEventLog` olay günlüğü modeli -> Faz 2.
- Docker / Azure dosyaları -> Faz 4.

---

## 2. Ortam Değişkenleri ve Django Güvenlik Ayarları (`backend/tomer_core/settings.py`)
1. `python-dotenv` kullanarak aşağıdaki değerler `backend/.env` dosyasından okunacak:
   - `SECRET_KEY` (varsayılan hardcoded key tamamen silinecek; üretimde (`DEBUG=False`) boşsa başlangıçta hata fırlatacak)
   - `DEBUG` (boolean, varsayılan `False`)
   - `ALLOWED_HOSTS` (virgülle ayrılmış liste)
   - `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
   - `CORS_ALLOWED_ORIGINS` (virgülle ayrılmış liste; `CORS_ALLOW_ALL_ORIGINS = True` tamamen kaldırılacak)
2. `backend/.env.example` şablon dosyası ve `backend/requirements.txt` bağımlılık dosyası eklenecek; `.env` dosyasının `.gitignore` içinde olduğu doğrulanacak.
3. `REST_FRAMEWORK` ayarlarına şunlar eklenecek:
   - `DEFAULT_PERMISSION_CLASSES`: `['rest_framework.permissions.IsAuthenticated']` (kamuya açık uçlar açıkça `AllowAny` belirtecek)
   - `DEFAULT_THROTTLE_CLASSES`: `AnonRateThrottle`, `UserRateThrottle`, `ScopedRateThrottle`
   - `DEFAULT_THROTTLE_RATES`: `anon: '60/min'`, `user: '300/min'`, `auth: '10/min'`
4. `SIMPLE_JWT` ayarları sıkılaştırılacak:
   - `ACCESS_TOKEN_LIFETIME = timedelta(minutes=30)`
   - `REFRESH_TOKEN_LIFETIME = timedelta(days=7)`
   - `ROTATE_REFRESH_TOKENS = True`
   - `BLACKLIST_AFTER_ROTATION = True`
   - `INSTALLED_APPS` içine `rest_framework_simplejwt.token_blacklist` eklenecek ve migration uygulanacak.
5. `backend/tomer_core/urls.py` içindeki `/api/token/` ucuna `auth` throttle kapsamı uygulanacak.

---

## 3. Merkezi Yetkilendirme Katmanı (`backend/accounts/permissions.py`)
Aşağıdaki yeniden kullanılabilir DRF permission sınıfları oluşturulacak:
- `IsAdminRole`: `user.is_authenticated and (user.is_staff or user.is_superuser or user.user_type == 'ADMIN')`
- `IsInstructorRole`: `user.is_authenticated and user.user_type == 'INSTRUCTOR'`
- `IsStudentRole`: `user.is_authenticated and user.user_type == 'STUDENT'`
- `IsAdminOrInstructorRole`: `IsAdminRole` veya `IsInstructorRole`

---

## 4. Kapatılacak Açık Endpoint'ler ve İş Kuralları
1. **`backend/accounts/views.py`**:
   - `InstructorCreateView` -> `permission_classes = [IsAdminRole]` (eski `AllowAny` kaldırılacak).
   - `InstructorListView` -> `permission_classes = [IsAdminRole]` (eski `AllowAny` kaldırılacak).
   - `StudentLoginView`, `InstructorLoginView`, `StudentRegisterView` -> `permission_classes = [AllowAny]` ve `throttle_scope = 'auth'` eklenecek.
   - `StudentProfileDetailView` -> `permission_classes = [IsAuthenticated]` (yalnızca `request.user`'ın kendi profil/oturum kaydını döner; 500 `str(e)` hata sızıntısı `logger.exception` + güvenli genel mesajla değiştirilir).
   - `StudentProfileUpdateView` -> `permission_classes = [IsStudentRole]` (öğrenci dışındaki roller `403 Forbidden` alır).
   - Tüm 500/400 `except Exception` bloklarında `str(e)` sızıntısı yerine `logger.exception` + güvenli genel hata mesajı dönülecek.
2. **`backend/api/views.py` ve `backend/api/urls.py`**:
   - `get_dashboard_stats`, `get_admin_dashboard_data`, `get_application_detail`, `review_student_application` -> `@permission_classes([IsAdminRole])` ile korunacak.
   - Eski ve güvensiz `ogrenci_login` view'ı ve `ogrenci-login/` URL rotası tamamen kaldırılacak.
   - `getUyruklar`, `getDiller`, `getSeviyeler`, `getSubeler`, `getIndirimler`, `getSinavTurleri` -> açıkça `@permission_classes([AllowAny])` olarak işaretlenecek.
   - `process_application` -> açıkça `@permission_classes([AllowAny])` ve throttle koruması ile işaretlenecek.
   - View'larda `{"error": str(e)}` ve `traceback.print_exc()` ile iç hata mesajı sızdıran 500/400 dönüşleri genel güvenli hata mesajıyla değiştirilecek (detaylar `logger.exception` ile sunucu loguna yazılacak).
3. **`backend/exams/views.py`**:
   - `GetStaticExamQuestionsView`:
     - `LevelExam.objects.first()` fallback'i tamamen kaldırılacak; sınav yoksa `404 Not Found` dönecek.
     - `ADMIN` tüm sınavları önizleyebilir; `INSTRUCTOR` yalnızca kendi branşındaki sınavları görebilir (farklı branş `403 Forbidden`).
     - `STUDENT` için: sınav `is_published=True` olmalı VE öğrenciye ait aktif (`BEKLIYOR`/`BASLATILDI`) bir `StudentExamAssignment` kaydı bulunmalıdır; aksi halde `403 Forbidden` dönülecek.
   - `AdminAssignExamView`:
     - `permission_classes = [IsAdminOrInstructorRole]` olacak.
     - `INSTRUCTOR` yalnızca kendi branşındaki öğrenciye ve kendi branşındaki sınava atama yapabilecek; farklı branşta `403 Forbidden` dönecek.
   - `InstructorSubmitGradeView`:
     - `permission_classes = [IsInstructorRole]` olacak.
     - Eğitmenin branşı ile sınav dili ve öğrenci dili eşleşmiyorsa `403 Forbidden` dönecek.
     - 500 hata dönüşlerinde `str(e)` / `traceback.print_exc()` yerine `logger.exception` + güvenli genel hata mesajı kullanılacak.
   - `InstructorLevelUpStudentView`:
     - `permission_classes = [IsInstructorRole]` kullanılacak.
     - Eğitmenin branş/dil bilgisi ile öğrencinin hedef dili eşleşmiyorsa `403 Forbidden` dönecek.
     - Öğrencinin ilgili kur için hem `StudentLevelEvaluation` kaydı hem de dolu `writing_score` alanı yoksa seviye yükseltme reddedilecek (`400 Bad Request`).
   - `StudentPendingExamsView`:
     - `permission_classes = [IsStudentRole]` kullanılacak.
4. **`backend/education/views.py`**:
   - `StudentNoteView` -> `permission_classes = [IsStudentRole]` kullanılacak.

---

## 5. Frontend Merkezi API ve Rota Koruması (`frontend/src/`)
1. Sabit `http://127.0.0.1:8000`, `http://localhost:8000` veya doğrudan `axios` kullanan tüm dosyalar (`TomerApi.js`, `RegistrationPage.jsx`, `LoginPage.jsx`, `LiveClasses.jsx`, `ForcePasswordChange.jsx`, `CourseMaterials.jsx`, `AdminLogin.jsx`, `AdminDashboard.jsx`, `StudentAnnouncements.jsx`, `RegistrationComplete.jsx`, `StudentManagement.jsx`, `AddInstructor.jsx`) merkezi `src/services/api.js` instance'ını kullanacak şekilde güncellenecek (`RegistrationPage.jsx` kayıt isteğinde eski `Authorization` başlığını temizleyecek).
2. `frontend/.env.example` dosyasına `VITE_API_BASE_URL=http://127.0.0.1:8000/api/` eklenecek.
3. `frontend/src/components/ProtectedRoute.jsx` oluşturulacak:
   - Oturum yoksa: admin rotalarında `/admin-login`, diğerlerinde `/login` adresine yönlendirecek.
   - Rol yetkisizse: kullanıcının kendi paneline (`/ogrenci-panel`, `/egitmen-panel`, `/admin-panel`) yönlendirecek.
4. `frontend/src/App.jsx` içindeki tüm korumalı öğrenci, eğitmen ve admin rotaları rollerine göre `ProtectedRoute` ile sarmalanacak (`/egitmen-sinavlar` ortak `['ADMIN', 'INSTRUCTOR']`).

---

## 6. Kabul Kriterleri (Otomatik Doğrulama Testleri)
Aşağıdaki pozitif ve negatif (`401` / `403` / `404` / `400`) testler `backend/accounts/tests.py`, `backend/api/tests.py` ve `backend/exams/tests.py` içinde yazılıp çalıştırılacak ve tamamı yeşil geçecek:
1. Girişsiz kullanıcı `POST /api/accounts/instructor/create/`, `GET /api/accounts/instructor/list/`, `POST /api/accounts/profile/update/`, admin dashboard/başvuru uçları ve korumalı sınav/not uçlarında `401` alır.
2. Öğrenci token'ı ile eğitmen oluşturma/listeleme, admin dashboard/istatistik, `GET /api/basvuru-detay/<tc>/`, `POST /api/basvuru-incele/<tc>/`, `POST /api/exams/admin/assign/`, `POST /api/exams/instructor/submit-grade/` ve `POST /api/exams/instructor/level-up/` uçlarına atılan istekler `403` döner.
3. Eğitmen/Admin token'ı ile `POST /api/accounts/profile/update/`, `GET /api/exams/my-assignments/` ve `GET/POST /api/education/notes/` uçlarına atılan istekler `403` döner.
4. Admin token'ı ile eğitmen listeleme/oluşturma, dashboard istatistikleri, başvuru detay ve onay uçları `200/201` döner; kaldırılan `/api/ogrenci-login/` ucu `404` döner; lookup uçları girişsiz `200` döner.
5. `GET /api/exams/student/get-exam-questions/<id>/`: olmayan sınavda `404` döner (asla `first()` fallback yapmaz); öğrenci için `is_published=False` veya atamasız sınavda `403`, yayında ve atanmış sınavda `200` döner; eğitmen için farklı branşta `403`, kendi branşında `200` döner.
6. `POST /api/exams/admin/assign/`: farklı branştaki eğitmen için `403`, kendi branşı için `201`, admin için `201` döner.
7. `POST /api/exams/instructor/submit-grade/`: farklı branştaki eğitmen için `403`, kendi branşındaki eğitmen için `200` döner.
8. `POST /api/exams/instructor/level-up/`: farklı branştaki eğitmen için `403`; `StudentLevelEvaluation` kaydı veya `writing_score` eksikse `400`; değerlendirme ve `writing_score` tam ise `200` döner.
9. Frontend'de `npm run build` hatasız tamamlanır ve `frontend/src/` içinde `api.js` dışında hiçbir yerde `127.0.0.1:8000`, `localhost:8000` veya doğrudan `axios` import'u kalmaz.
