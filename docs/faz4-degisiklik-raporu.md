# TÖMER Uygulaması — Faz 4 Üretim Hazırlığı Teknik Değişiklik Raporu

**Kapsam:** Azure for Students ortamına (Azure App Service Linux B1 + Azure Database for PostgreSQL Flexible Server B1ms + Azure Blob Storage + Azure Static Web Apps + GHCR) sorunsuz dağıtım için yapılan tüm kod, altyapı, güvenlik, konteyner, CI/CD ve test değişiklikleri.  
**Mimari İlke:** Modüler Monolit sınırları (`views → serializers → services/selectors`) ve mevcut yerel geliştirme akışı korunmuştur.  
**Toplam Etki:** 11 değiştirilen dosya (`+254 / -5` satır), 10 yeni dosya — toplam **21 dosya**.

---

## 1. Özet Mimari Tablo

| Bileşen | Hedef Servis / Teknoloji | Plan / Boyut | Temel Yapılandırma ve Kapasite Hesabı |
|---|---|---|---|
| **Backend API** | Azure App Service (Linux Container) | **Basic B1** (1 vCore, 1.75 GB RAM) | `python:3.12-slim`, non-root `appuser`, Gunicorn `--workers 3 --threads 4 --timeout 120`, WhiteNoise statik dosya sunumu, `/api/health/` canlılık probu |
| **Veritabanı** | Azure Database for PostgreSQL Flexible Server | **Burstable B1ms** (1 vCore, 2 GiB RAM) | PostgreSQL 16, `DB_SSLMODE=require`, `CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`. **Bağlantı Bütçesi:** B1ms en fazla **35 kullanıcı bağlantısı** destekler; Gunicorn `3 worker × 4 thread = en fazla 12 eşzamanlı DB bağlantısı` kullanarak limitin güvenle altında kalır (ekstra havuz şişirmesi yapılmamıştır). |
| **Medya & Ses Depolama** | Azure Blob Storage (`django-storages[azure]`) | **Standard LRS** | `USE_AZURE_STORAGE` anahtarıyla yönetilir: `False` iken yerel `MEDIA_ROOT`, `True` iken `storages.backends.azure_storage.AzureStorage` devreye girer. `Question.audio_file` silme/güncelleme işlemlerinde `transaction.on_commit(...)` ile yetim dosya temizliği yapılır. |
| **Frontend SPA** | Azure Static Web Apps | **Free** | React + Vite üretim derlemesi (`dist/`), `VITE_API_BASE_URL` ile API yönlendirmesi, `frontend/public/staticwebapp.config.json` ile SPA `/index.html` fallback yönlendirmesi ve güvenlik başlıkları. |
| **Konteyner Kayıt Defteri** | GitHub Container Registry (**GHCR**) | **Ücretsiz** | Azure for Students (\$100 kredi) bütçesini korumak için ücretli Azure Container Registry (ACR) yerine ücretsiz `ghcr.io/<repo>/backend` kullanılır. |
| **CI/CD Otomasyonu** | GitHub Actions | **Ücretsiz** | `ci.yml` (`main` push/PR: PostgreSQL service container + `check --deploy` + `migrate` + `collectstatic` + `test` + Vite build) ve `deploy-azure.yml` (`workflow_dispatch` veya `vars.AZURE_DEPLOY_ENABLED == 'true'`). |

---

## 2. Dosya Bazlı Tam Değişiklik Dökümü

### 2.1. Backend Üretim Ayarları, Güvenlik, Storage & Sağlık Kontrolü

#### 1) `backend/requirements.txt` *(Değiştirildi: +4 satır)*
- **Neden değiştirildi:** Üretim WSGI sunucusu, statik dosya sunumu ve Azure Blob Storage desteği için gerekli paketler eklendi; projede aktif kullanılan `psycopg2-binary==2.9.11` korundu.
- **Eklenen paketler:**
  - `gunicorn>=23.0.0` (kurulan sürüm: `27.0.1`)
  - `whitenoise>=6.8.2` (kurulan sürüm: `6.12.0`)
  - `django-storages[azure]>=1.14.4` (kurulan sürüm: `1.14.6`)
  - `azure-storage-blob>=12.23.0` (kurulan sürüm: `12.31.1`)
- **Dikkat edilecek nokta:** `Django==6.0.2` ile tüm paketler uyumludur ve `backend/venv` içine kurulup doğrulanmıştır.

#### 2) `backend/tomer_core/settings.py` *(Değiştirildi: +56 / -1 satır)*
- **Neden değiştirildi:** Üretim HTTPS/HSTS/CSRF güvenliğini `.env` üzerinden yönetilebilir hale getirmek, WhiteNoise ile statik dosyaları servis etmek ve opsiyonel Azure Blob Storage entegrasyonunu yerel geliştirmeyi bozmadan eklemek.
- **Eklenen temel bloklar:**
  - **Üretim Güvenlik Bayrakları (`DEBUG=False` iken):**
    ```python
    CSRF_TRUSTED_ORIGINS = _get_list_env('CSRF_TRUSTED_ORIGINS', '')

    if not DEBUG:
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
        SESSION_COOKIE_SECURE = True
        CSRF_COOKIE_SECURE = True
        SECURE_SSL_REDIRECT = _get_bool_env('SECURE_SSL_REDIRECT', default=True)
        SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '31536000'))
        SECURE_HSTS_INCLUDE_SUBDOMAINS = _get_bool_env(
            'SECURE_HSTS_INCLUDE_SUBDOMAINS',
            default=True,
        )
        SECURE_CONTENT_TYPE_NOSNIFF = True
    ```
  - **WhiteNoise Middleware ve Statik Dosyalar:**
    - `MIDDLEWARE` içinde `django.middleware.security.SecurityMiddleware` hemen altına `'whitenoise.middleware.WhiteNoiseMiddleware'` eklendi.
    - `STATIC_URL = '/static/'` ve `STATIC_ROOT = BASE_DIR / 'staticfiles'` tanımlandı.
    - `STORAGES['staticfiles']` için `whitenoise.storage.CompressedManifestStaticFilesStorage` yapılandırıldı.
  - **Opsiyonel Azure Blob Storage:**
    - `USE_AZURE_STORAGE = _get_bool_env('USE_AZURE_STORAGE', default=False)` tanımlandı.
    - `False` iken `django.core.files.storage.FileSystemStorage` ve yerel `MEDIA_ROOT = BASE_DIR / 'media'` çalışır.
    - `True` iken `AZURE_ACCOUNT_NAME`, `AZURE_ACCOUNT_KEY`, `AZURE_CONTAINER` (varsayılan `media`) ve opsiyonel `AZURE_CUSTOM_DOMAIN` okunur; zorunlu kimlik bilgileri eksikse `ImproperlyConfigured` fırlatılır ve `STORAGES['default']` `storages.backends.azure_storage.AzureStorage` olarak atanır (`overwrite_files=False`).
  - **Veritabanı Bağlantısı:** Mevcut `CONN_MAX_AGE = int(os.getenv('DB_CONN_MAX_AGE', '60'))` ve `CONN_HEALTH_CHECKS = True` korundu.
- **Dikkat edilecek nokta:** Yerel Docker veya CI testlerinde HTTP üzerinden istek atılırken `DEBUG=False` kullanılıyorsa 301 yönlendirmesini önlemek için `SECURE_SSL_REDIRECT=False` verilmelidir (Azure üretim ortamında `True` bırakılır).

#### 3) `backend/exams/signals.py` *(Yeni Dosya)*
- **Neden oluşturuldu:** `exams.models.Question` modelindeki `audio_file` alanı silindiğinde veya başka bir ses dosyasıyla güncellendiğinde storage üzerinde (yerel disk veya Azure Blob) yetim dosya birikmesini engellemek.
- **Eklenen fonksiyonlar:**
  - `_delete_storage_file(storage, file_name)`: Dosya mevcutsa storage'dan siler; olası storage hatalarını `logger.warning` ile yakalar ve commit edilmiş DB işlemini bozmaz.
  - `track_previous_question_audio` (`pre_save` sinyali): Güncelleme öncesi veritabanındaki mevcut `audio_file` yolunu `instance._previous_audio_file` üzerinde geçici olarak saklar.
  - `cleanup_replaced_question_audio` (`post_save` sinyali): Güncelleme sonrası eski dosya adı değiştiyse `transaction.on_commit(...)` ile eski dosyayı temizler.
  - `cleanup_deleted_question_audio` (`post_delete` sinyali): Soru silindiğinde ilişkili `audio_file` dosyasını `transaction.on_commit(...)` ile temizler.
- **Dikkat edilecek nokta:** `transaction.on_commit` kullanımı sayesinde bir veritabanı işlemi hata alıp rollback olursa storage'daki dosya **silinmez**.

#### 4) `backend/exams/apps.py` *(Değiştirildi: +3 satır)*
- **Neden değiştirildi:** Django uygulaması başlatılırken `exams/signals.py` içindeki alıcıların kaydedilmesi sağlandı.
- **Eklenen kod:** `ExamsConfig.ready()` metodu içinde `import exams.signals`.

#### 5) `backend/api/views.py` *(Değiştirildi: +28 / -1 satır)*
- **Neden değiştirildi:** Azure App Service Health Check ve konteyner canlılık kontrolleri için hafif, veritabanı bağlantısını doğrulayan bir uç eklendi.
- **Eklenen fonksiyon:** `health_check(request)`
  - `@api_view(['GET'])`, `@permission_classes([AllowAny])`, `@throttle_classes([])` (sık sağlık yoklamalarının `AnonRateThrottle` limitine takılmaması için throttle hariç tutuldu).
  - `django.db.connection.cursor()` ile `SELECT 1` çalıştırır.
  - Başarılı durumda `200 OK` + `{"status": "ok", "database": "ok"}`, DB hatasında `503 Service Unavailable` + `{"status": "error", "database": "error"}` ve `Cache-Control: no-store` başlığı döner.

#### 6) `backend/api/urls.py` *(Değiştirildi: +3 satır)*
- **Neden değiştirildi:** `health_check` görünümünü `/api/health/` yoluna bağlamak için `path('health/', views.health_check, name='health-check')` eklendi.

#### 7) `backend/.env.example` *(Değiştirildi: +18 / -2 satır)*
- **Neden değiştirildi:** Tüm yeni üretim güvenlik (`CSRF_TRUSTED_ORIGINS`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`), PostgreSQL (`DB_SSLMODE`, `DB_CONN_MAX_AGE`, `DB_CONNECT_TIMEOUT`) ve Azure Blob Storage (`USE_AZURE_STORAGE`, `AZURE_*`) değişkenlerini şablon olarak belgelemek (gerçek gizli anahtar içermez).

#### 8) `.gitignore` *(Değiştirildi: +1 satır)*
- **Neden değiştirildi:** `python manage.py collectstatic --noinput` çıktısı olan `backend/staticfiles/` dizininin Git'e girmesini engellemek. `.env` kuralı mevcut haliyle korundu ve doğrulandı.

---

### 2.2. Docker, Gunicorn & Yerel Üretim Doğrulaması

#### 9) `backend/Dockerfile` *(Yeni Dosya)*
- **Neden oluşturuldu:** Backend'i Azure App Service Linux Container ve yerel Docker Compose için taşınabilir, güvenli bir imaj olarak paketlemek.
- **Temel özellikler:**
  - `FROM python:3.12-slim` (`PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, `PIP_NO_CACHE_DIR=1`).
  - `requirements.txt` kurulumu.
  - Non-root `appuser` / `appgroup` kullanıcısı oluşturma.
  - `sed -i 's/\r$//' /app/entrypoint.sh` ile Windows CRLF satır sonu temizliği ve `chmod +x`.
  - Build aşamasında geçici `SECRET_KEY` ile `python manage.py collectstatic --noinput` çalıştırma.
  - `USER appuser`, `EXPOSE 8000`, `ENTRYPOINT ["/app/entrypoint.sh"]`.

#### 10) `backend/entrypoint.sh` *(Yeni Dosya)*
- **Neden oluşturuldu:** Konteyner başlangıcında bekleyen migration'ları otomatik uygulamak ve Gunicorn'u B1 + B1ms kaynak dengesine uygun başlatmak.
- **Başlatma komutu:**
  ```sh
  #!/bin/sh
  set -e

  python manage.py migrate --noinput

  exec gunicorn tomer_core.wsgi:application \
      --bind 0.0.0.0:8000 \
      --workers 3 \
      --threads 4 \
      --timeout 120 \
      --access-logfile - \
      --error-logfile -
  ```

#### 11) `docker-compose.yml` *(Yeni Dosya)*
- **Neden oluşturuldu:** Kök dizinde tek komutla (`docker compose up --build`) PostgreSQL 16 (`postgres:16-alpine` + `pg_isready` healthcheck) ve backend konteynerini yerelde doğrulamak.
- **Dikkat edilecek nokta:** Yerel HTTP testi için varsayılan `SECURE_SSL_REDIRECT=False` ve kalıcı `postgres_data` / `backend_media` volume'ları tanımlanmıştır.

#### 12) `.dockerignore` ve `backend/.dockerignore` *(Yeni Dosyalar — 2 dosya)*
- **Neden oluşturuldu:** Konteyner imajına `.env`, `venv/`, `.venv/`, `node_modules/`, `media/`, `staticfiles/`, `__pycache__/`, geçici log/hata dosyalarının kopyalanmasını önlemek (hem kök dizin hem `./backend` build bağlamı için).

---

### 2.3. Frontend Üretim Yapılandırması

#### 13) `frontend/src/services/api.js` *(Değiştirildi: +3 / -1 satır)*
- **Neden değiştirildi:** Kod tabanında unutulmuş sabit `http://127.0.0.1:8000` / `localhost` adresi taraması sonucu yalnızca satır 3'teki fallback tespit edildi; üretim derlemesinde `localhost:8000` düşüşü kaldırıldı.
- **Güncel yapı:**
  ```js
  const configuredBaseUrl =
    import.meta.env.VITE_API_BASE_URL ||
    (import.meta.env.DEV ? 'http://localhost:8000/api/' : '/api/');
  ```
- **Dikkat edilecek nokta:** Yerel geliştirme (`npm run dev`) akışı aynen korunur; üretim derlemesinde (`npm run build`) yalnızca `VITE_API_BASE_URL` (tanımsızsa aynı origin `/api/`) kullanılır.

#### 14) `frontend/public/staticwebapp.config.json` *(Yeni Dosya)*
- **Neden oluşturuldu:** Azure Static Web Apps üzerinde React Router client-side rotalarının (`/login`, `/admin-login`, vb.) doğrudan açıldığında `404` yerine `/index.html`'e yönlendirilmesi.
- **Yapılandırma:** `navigationFallback` (`/index.html`, `/assets/*`, `/favicon.png`, `/vite.svg` ve statik dosya uzantıları hariç), `responseOverrides` (`404 → /index.html 200`) ve `globalHeaders` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).

#### 15) `frontend/.env.example` *(Değiştirildi: +4 satır)*
- **Neden değiştirildi:** Hem yerel geliştirme (`http://127.0.0.1:8000/api/`) hem Azure Static Web Apps üretim (`https://your-backend.azurewebsites.net/api/`) `VITE_API_BASE_URL` örneklerini belgelemek.

---

### 2.4. GitHub Actions CI/CD & Dağıtım Kılavuzu

#### 16) `.github/workflows/ci.yml` *(Yeni Dosya)*
- **Neden oluşturuldu:** `main` dalına her `push` ve `pull_request` olayında backend ve frontend kalitesini otomatik doğrulamak.
- **İşler:**
  - `backend`: `postgres:16-alpine` service container + Python `3.12` + `pip install -r backend/requirements.txt` + `python manage.py check --deploy` (`SECURE_SSL_REDIRECT=True`) + `migrate --noinput` + `collectstatic --noinput` + `python manage.py test` (`SECURE_SSL_REDIRECT=False`).
  - `frontend`: Node.js `20` + `npm ci` + `npm run build` (`VITE_API_BASE_URL` tanımlı).

#### 17) `.github/workflows/deploy-azure.yml` *(Yeni Dosya)*
- **Neden oluşturuldu:** Azure App Service Linux B1 ve Azure Static Web Apps için kullanıma hazır otomatik/manuel dağıtım şablonu sağlamak.
- **Güvenli tetikleme:** `workflow_dispatch` (manuel) veya repo değişkeni `vars.AZURE_DEPLOY_ENABLED == 'true'` iken `main` push ile çalışır; böylece Azure secret'ları girilmeden önce `main` push'ları kırmızıya düşmez.
- **İşler:**
  - `deploy-backend`: `backend/Dockerfile` imajını ücretsiz GHCR'ye (`ghcr.io/<repo>/backend:<sha>` ve `:latest`) push edip `azure/webapps-deploy@v3` ile Azure Web App'e yayınlar.
  - `deploy-frontend`: `Azure/static-web-apps-deploy@v1` ile `frontend/` uygulamasını build edip `dist` klasörünü Azure Static Web Apps'e yayınlar.

#### 18) `docs/azure-deploy-rehberi.md` *(Yeni Dosya)*
- **Neden oluşturuldu:** Azure for Students (\$100 kredi) için Resource Group, PostgreSQL B1ms, Azure Blob Storage, App Service Linux B1, Static Web Apps, GitHub Secrets/Variables ve canlı kontrol listesini adım adım Türkçe belgelemek.

---

### 2.5. Otomatik Birim Testleri

#### 19) `backend/api/tests.py` *(Değiştirildi: +23 satır)*
- **Eklenen test sınıfı:** `HealthCheckApiTests`
  1. `test_health_endpoint_allows_anonymous_and_returns_ok`: `GET /api/health/` isteğinin anonim kullanıcıya `200 OK`, `{"status": "ok", "database": "ok"}` ve `Cache-Control: no-store` döndüğünü doğrular.
  2. `test_health_endpoint_returns_503_when_database_fails`: `connection.cursor` hata fırlattığında `503 Service Unavailable` ve `{"status": "error", "database": "error"}` döndüğünü doğrular.

#### 20) `backend/exams/tests.py` *(Değiştirildi: +111 satır)*
- **Eklenen test sınıfı:** `QuestionAudioCleanupTests` (`tempfile.TemporaryDirectory` + `override_settings(MEDIA_ROOT=...)` + `captureOnCommitCallbacks(execute=True)`)
  1. `test_deleting_question_removes_audio_file_on_commit`: `DELETE /api/exams/admin/questions/<id>/` ile ses dosyası içeren soru silindiğinde commit sonrası dosyanın storage'dan silindiğini doğrular.
  2. `test_updating_question_audio_removes_old_file_and_keeps_new_file`: Sorunun `audio_file` alanı yeni dosyayla güncellendiğinde eski dosyanın silinip yeni dosyanın korunduğunu doğrular.
  3. `test_rolled_back_delete_preserves_audio_file`: `transaction.atomic()` içinde silme sonrası hata oluşup rollback olduğunda ses dosyasının silinmeden korunduğunu doğrular.

---

## 3. Ortam Değişkenleri & Gizli Anahtarlar Tablosu

### 3.1. Azure App Service (Backend) — Environment Variables

| Değişken Adı | Amaç | Örnek Değer |
|---|---|---|
| `WEBSITES_PORT` | Azure App Service'in konteynerin dinlediği portu bilmesi | `8000` |
| `SECRET_KEY` | Django kriptografik imzalama anahtarı (en az 50 karakter) | `uzun-rastgele-uretim-anahtari-...` |
| `DEBUG` | Hata ayıklama modu (üretimde mutlaka `False`) | `False` |
| `ALLOWED_HOSTS` | İzin verilen host adları (virgülle ayrılmış) | `tomer-api-prod.azurewebsites.net` |
| `CSRF_TRUSTED_ORIGINS` | Güvenilen HTTPS origin'ler | `https://tomer-api-prod.azurewebsites.net,https://tomer-web.azurestaticapps.net` |
| `CORS_ALLOWED_ORIGINS` | Frontend'den API erişimine izin verilen origin'ler | `https://tomer-web.azurestaticapps.net` |
| `SECURE_SSL_REDIRECT` | HTTP → HTTPS yönlendirmesi (`DEBUG=False` iken) | `True` |
| `SECURE_HSTS_SECONDS` | HSTS önbellek süresi (saniye, 1 yıl) | `31536000` |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | HSTS'nin alt alan adlarını kapsaması | `True` |
| `DB_NAME` | PostgreSQL veritabanı adı | `tomer_db` |
| `DB_USER` | PostgreSQL kullanıcı adı | `tomeradmin` |
| `DB_PASSWORD` | PostgreSQL parolası | `GucluParola123!` |
| `DB_HOST` | Azure PostgreSQL sunucu adresi | `tomer-pg-prod.postgres.database.azure.com` |
| `DB_PORT` | PostgreSQL portu | `5432` |
| `DB_SSLMODE` | Azure PostgreSQL zorunlu TLS bağlantısı | `require` |
| `DB_CONN_MAX_AGE` | Kalıcı bağlantı ömrü (saniye) | `60` |
| `DB_CONNECT_TIMEOUT` | Veritabanı bağlantı zaman aşımı (saniye) | `10` |
| `USE_AZURE_STORAGE` | Medya için Azure Blob Storage anahtarı | `True` *(yerelde `False`)* |
| `AZURE_ACCOUNT_NAME` | Azure Storage Account adı | `tomerstorageprod` |
| `AZURE_ACCOUNT_KEY` | Azure Storage erişim anahtarı (Key 1 / Key 2) | `<storage-access-key>` |
| `AZURE_CONTAINER` | Medya dosyalarının saklanacağı Blob container | `media` |
| `AZURE_CUSTOM_DOMAIN` | Opsiyonel özel CDN / alan adı | *(boş bırakılabilir)* |

### 3.2. GitHub Actions — Repository Secrets & Variables

| Tür | Ad | Amaç | Örnek Değer |
|---|---|---|---|
| **Secret** | `AZURE_WEBAPP_NAME` | Hedef Azure App Service adı | `tomer-api-prod` |
| **Secret** | `AZURE_WEBAPP_PUBLISH_PROFILE` | App Service `.PublishSettings` XML içeriği | `<publishData>...</publishData>` |
| **Secret** | `AZURE_STATIC_WEB_APPS_API_TOKEN` | Azure Static Web Apps dağıtım token'ı | `<swa-deployment-token>` |
| **Variable** | `VITE_API_BASE_URL` | Frontend derlemesinde kullanılacak canlı API taban URL'si | `https://tomer-api-prod.azurewebsites.net/api/` |
| **Variable** | `AZURE_DEPLOY_ENABLED` | `main` push sonrası otomatik Azure dağıtımını etkinleştirme anahtarı | `true` *(hazır olana kadar tanımsız/`false`)* |

---

## 4. Test & Doğrulama Çıktıları

Faz 4 değişiklikleri tamamlandıktan sonra çalıştırılan tüm doğrulama komutlarının gerçek sonuçları:

| Doğrulama Adımı | Çalıştırılan Komut | Durum | Gerçek Çıktı Özeti |
|---|---|---|---|
| **Django Birim Testleri** | `backend\venv\Scripts\python.exe manage.py test` | **BAŞARILI** | `Ran 89 tests in 87.570s — OK` (`HealthCheckApiTests` 2 test + `QuestionAudioCleanupTests` 3 test dahil, 0 hata) |
| **Statik Dosya Toplama** | `backend\venv\Scripts\python.exe manage.py collectstatic --noinput` | **BAŞARILI** | `166 static files copied to '.../backend/staticfiles', 478 post-processed.` (WhiteNoise `CompressedManifestStaticFilesStorage`) |
| **Üretim Güvenlik Kontrolü** | `DEBUG=False ALLOWED_HOSTS=example.com SECURE_SSL_REDIRECT=True python manage.py check --deploy` | **BAŞARILI** | Kritik güvenlik uyarısı yok; yalnızca opsiyonel `security.W021` (`SECURE_HSTS_PRELOAD` bilgilendirmesi, exit code `0`) |
| **Frontend Üretim Derlemesi** | `cd frontend && npm run build` | **BAŞARILI** | `vite v5.4.21` — `1861 modules transformed`, `built in 4.92s`; `dist/staticwebapp.config.json` kopyalandı; `dist/assets/*.js` içinde sabit `localhost:8000` / `127.0.0.1:8000` **bulunmadı** |
| **Git & Gizli Anahtar Kontrolü** | `git check-ignore -v backend\.env backend\staticfiles` ve `git ls-files "*.env"` | **BAŞARILI** | `backend/.env` (`.gitignore:6`) ve `backend/staticfiles` (`.gitignore:3`) yok sayılıyor; Git'te izlenen `.env` dosyası veya gerçek anahtar **yok** |
