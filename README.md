# LANGUAGE & EXAM CORE — Bütünleşik Dil & Sınav Merkezi

**LANGUAGE & EXAM CORE (TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi)**; dil öğretim merkezlerindeki öğrenci başvurusu, onay/ret incelemesi, seviye tespit ve kur sınavı ataması, yazma becerisi puanlaması, kur yerleştirme kararı, ders materyali/canlı ders paylaşımı ve sertifika süreçlerini tek bir güvenli web platformunda birleştiren bütünleşik bir otomasyon sistemidir.

> **Araştırma Projesi Bağlantısı:** Bu sistem, **TÜBİTAK 2209-A (2026 Yılı 1. Dönem)** *"Dil Öğretim Merkezlerinde Bütünleşik Öğrenci ve Sınav Yönetim Sisteminin Geliştirilmesi ve Kullanılabilirliğinin Değerlendirilmesi"* araştırma projesi kapsamında geliştirilmiştir.  
> **Proje Yürütücüsü:** Zeynel Demirdağ · **Akademik Danışman:** Arş. Gör. Hande Yüksel

---

## Temel Yetenekler ve Rol Akışları

- **Çok Dilli ve Tam CEFR Kapsamı:** **Türkçe** (`turkce`), **İngilizce** (`ingilizce`) ve **Almanca** (`almanca`) dillerinde **`A1 → A2 → B1 → B2 → C1 → C2`** kesintisiz sınav, değerlendirme ve kur ilerleme akışı.
- **Sunucu Taraflı Rol ve Branş İzolasyonu (RBAC):**
  - **Öğrenci (`STUDENT`):** Kayıt ve belge yükleme (**G1**), yalnızca kendisine atanmış ve yayında (`is_published=True`) olan sınavları çözme ve gönderme (**G2**), kendi sınav sonuçlarını/kur geçmişini izleme, kesinleşmiş kur seviyesine ve diline uygun ders materyallerini, görevleri, canlı dersleri ve PDF sertifikalarını görüntüleme/indirme (**G3**).
  - **Eğitmen (`INSTRUCTOR`):** Yalnızca kendi dil branşı (`InstructorProfile.department`) sınırları içinde uygun sınav atama (**G4**), yazma yanıtlarını puanlama ve geri bildirim yazma (**G5**), kur yerleştirme kararını kaydedip geçmişi doğrulama (**G6**), branşına ait ders materyali, görev, canlı ders, sertifika ve duyuruları yönetme.
  - **Yönetici (`ADMIN`):** Eğitmen yaşam döngüsü yönetimi (oluşturma, geçici şifre, pasife alma, silme), öğrenci başvurularının onay/ret incelemesi, genel sınav/soru havuzu denetimi, sistem geneli duyuru yayınlama ve deney olay günlüğü (`ExperimentEventLog`) raporlama.

---

## Mimari Tasarım (Hafif Modüler Monolit)

Sistem, **100+ eşzamanlı kullanıcı** hedefini düşük operasyonel karmaşıklıkla karşılamak üzere **Modüler Monolit (Modular Monolith)** mimarisinde tasarlanmıştır. Tüm iş kuralları ve erişim denetimleri sunucu tarafında uygulanır:

```text
[React 18 + Vite + Redux Toolkit + Tailwind CSS]
                     │  (Tek merkez: frontend/src/services/api.js — Axios + Bearer JWT)
                     ▼
[Django 6 + DRF + SimpleJWT]  (/api/*, /api/accounts/*, /api/exams/*, /api/education/*, /api/communications/*, /api/analytics/*)
   ├── views.py / views/       → İnce HTTP katmanı (istek doğrulama, permission, yanıt)
   ├── serializers.py          → Veri doğrulama ve serileştirme
   ├── services.py / services/ → Atomik iş kuralları (transaction.atomic), durum geçişleri, olay günlüğü
   └── selectors.py            → Salt-okunur, N+1 korumalı (select_related / prefetch_related) sorgular
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
  [PostgreSQL 16]      [Azure Blob Storage (Opsiyonel)]
  (Ana İlişkisel VT)   (USE_AZURE_STORAGE=True ise medya/belgeler)
```

### Backend Modülleri (`backend/`)

| Modül | Sorumluluk Alanı | Temel Bileşenler |
| :--- | :--- | :--- |
| **`accounts`** | Kimlik doğrulama (JWT), rol yönetimi (`ADMIN`, `INSTRUCTOR`, `STUDENT`), profil yönetimi ve dil/branş kanonikleştirme. | `CustomUser`, `StudentProfile`, `InstructorProfile`, `permissions.py`, `language_utils.py`, `services.py`, `selectors.py` |
| **`api`** | Başvuru sözlük/lookup verileri (`AllowAny`), sağlık kontrolü (`/api/health/`) ve admin başvuru onay/ret ile istatistik akışı. | `Uyruk`, `Dil`, `Seviye`, `SinavTuru`, `IndirimTuru`, `Sube`, `views.py`, `serializers.py` |
| **`exams`** | Sınav ve soru havuzu, sınav ataması, uyarlanabilir ve statik sınav oturumları, yazma puanlama ve kur değerlendirme kararları. | `LevelExam`, `Question`, `StudentExamAssignment`, `StudentExamSession`, `StudentAnswer`, `StudentWritingSubmission`, `StudentLevelEvaluation`, `level_rules.py`, `services/`, `views/`, `selectors.py` |
| **`education`** | Ders materyalleri, öğrenci notları, eğitmen görevleri, canlı ders bağlantıları ve yetkili PDF sertifika indirme. | `MaterialCategory`, `CourseMaterial`, `StudentNote`, `InstructorTask`, `StudentCertificate`, `LiveClass`, `services.py`, `selectors.py` |
| **`communications`** | Sistem geneli duyurular, branş duyuruları ve yalnızca hedef öğrenciye görünen kişisel değerlendirme notları. | `Announcement`, `services.py`, `selectors.py` |
| **`analytics`** | TÜBİTAK 2209-A kullanılabilirlik deneyleri (G1–G6) için zaman damgalı olay günlüğü ve sentetik yük testi komutları. | `ExperimentEventLog`, `services.py`, `selectors.py`, `management/commands/seed_load_test.py`, `cleanup_load_test.py` |

### Mimari İlkeler ve İzolasyon Kuralları

- **Tek Gerçeklik Kaynağı (Single Source of Truth):** Aktif öğrenci kimliği, başvuru durumu (`BEKLIYOR`, `ONAYLANDI`, `REDDEDILDI`), hedef dil ve tahmini/kesinleşmiş kur bilgisi tek merkez olan `CustomUser` + `StudentProfile` üzerinden yürütülür.
- **Modüller Arası Tek Sahiplik ve İzolasyon:** Bir modül başka bir modülün veritabanı tablosuna doğrudan yazmaz; ilgili modülün `services` arayüzünü çağırır. Tüm okuma sorguları `selectors.py` içinde tutulur.
- **Zaman Damgalı Olay Günlüğü (`ExperimentEventLog`):** G1–G6 görev akışları için `participant_code`, `task_code`, `condition`, `task_set`, `action_type`, `started_at`, `finished_at`, `is_success` ve `error_type` alanlarını kaydeder; görev süresinde **300 saniye üst sınırını** uygular ve teknik kesintileri kullanıcı hatasından ayırır.

---

## Teknoloji Yığını

| Katman | Teknolojiler |
| :--- | :--- |
| **Backend** | Python `3.12`, Django `6.0.2`, Django REST Framework `3.16.1`, SimpleJWT `5.5.1`, `django-cors-headers`, `python-dotenv` |
| **Veritabanı & Depolama** | PostgreSQL `16` (`psycopg2-binary`), WhiteNoise (`>=6.8.2`, statik dosyalar), `django-storages[azure]` & `azure-storage-blob` (opsiyonel Azure Blob Storage) |
| **WSGI Sunucuları** | Gunicorn (`>=23.0.0`, Docker/Linux üretim), Waitress (`>=3.0.0`, `requirements-dev.txt`, Windows yerel yük testi) |
| **Frontend** | React `18.3`, Vite `5.4`, Tailwind CSS `4.2`, Redux Toolkit `2.11`, React Router `7`, Axios `1.13`, Lucide React |
| **Altyapı & Test** | Docker, Docker Compose, GitHub Actions CI/CD (`ci.yml`, `deploy-azure.yml`), Django Test Suite (`92` test), Locust (`>=2.32.0`) |

---

## Proje Dizin Yapısı

```text
TOMER__app/
├── .github/
│   └── workflows/
│       ├── ci.yml                 # Otomatik CI: PostgreSQL 16 + deploy check + 92 test + Vite build
│       └── deploy-azure.yml       # GHCR -> Azure App Service (Linux B1) & Azure Static Web Apps
├── backend/
│   ├── accounts/                  # Kimlik doğrulama, RBAC, öğrenci/eğitmen profilleri, dil kanonikleştirme
│   ├── analytics/                 # ExperimentEventLog ve seed_load_test / cleanup_load_test komutları
│   ├── api/                       # Lookup sözlükleri, /api/health/ ve admin başvuru yönetimi
│   ├── communications/            # Sistem, branş ve kişisel değerlendirme duyuruları
│   ├── education/                 # Ders materyalleri, görevler, canlı dersler, PDF sertifikalar
│   ├── exams/                     # Sınav/soru havuzu, atama, statik/uyarlanabilir sınav, yazma & kur kararı
│   ├── tomer_core/                # Django ayarları (settings.py), kök URL yönlendirme, WSGI/ASGI
│   ├── .env.example               # Örnek backend ortam değişkenleri (gizli değer içermez)
│   ├── Dockerfile                 # python:3.12-slim, non-root appuser, build-time collectstatic
│   ├── entrypoint.sh              # migrate + Gunicorn (3 worker × 4 thread, timeout 120s)
│   ├── manage.py
│   ├── requirements.txt           # Üretim bağımlılıkları
│   └── requirements-dev.txt       # Yük testi & geliştirme bağımlılıkları (locust, waitress)
├── frontend/
│   ├── public/                    # Statik dosyalar ve SPA yönlendirme yapılandırması
│   ├── src/
│   │   ├── components/            # Tekrar kullanılabilir arayüz bileşenleri
│   │   ├── context/               # Yardımcı React context yapıları
│   │   ├── hooks/                 # Özel React hook'ları
│   │   ├── pages/                 # Öğrenci, Eğitmen ve Admin panel sayfaları
│   │   ├── services/              # Tek HTTP istemcisi (api.js) ve domain servis çağrıları
│   │   ├── store/                 # Redux Toolkit store ve slice tanımları
│   │   └── utils/                 # Yardımcı fonksiyonlar
│   ├── .env.example               # Örnek frontend ortam değişkenleri (VITE_API_BASE_URL)
│   ├── package.json
│   └── vite.config.js
├── load_tests/
│   ├── locustfile.py              # 100+ eşzamanlı öğrenci yük testi senaryosu
│   └── results_*.csv              # Faz 5 ölçüm çıktıları
├── docs/
│   ├── adr/                       # Mimari Karar Kayıtları (ADR-001 .. ADR-004)
│   ├── azure-deploy-rehberi.md    # Azure for Students sıfırdan dağıtım rehberi
│   ├── faz4-degisiklik-raporu.md  # Faz 4 üretim hazırlığı değişiklik raporu
│   ├── faz5-degisiklik-raporu.md  # Faz 5 doğrulama ve yük testi değişiklik raporu
│   ├── faz5-dogrulama-matrisi.md  # 50 Teknik Doğrulama Senaryosu (30 işlevsel + 20 olumsuz)
│   ├── faz5-yuk-testi-raporu.md   # 100 eşzamanlı kullanıcı Locust performans raporu
│   └── tam-sistem-test-raporu.md  # Türkçe, İngilizce, Almanca A1-C2 E2E test raporu
├── ARCHITECTURE.md                # Sistem mimarisi ve Türkçe↔İngilizce terim sözlüğü
├── ROADMAP.md                     # Faz 1–5 geliştirme yol haritası
├── SPEC.md                        # TÜBİTAK 2209-A ürün şartnamesi ve RBAC matrisi
└── docker-compose.yml             # PostgreSQL 16 + Gunicorn backend yerel üretim doğrulama yığını
```

---

## Yerel Kurulum ve Çalıştırma

### Ön Koşullar

- **Python 3.12+**
- **Node.js 20+** ve **npm**
- **PostgreSQL 16** (yerel kurulum veya Docker)

### Adım 1: Ortam Dosyalarını Hazırlama

Örnek şablonları kopyalayarak kendi yerel `.env` dosyalarınızı oluşturun (gerçek `.env` dosyaları `.gitignore` ile hariç tutulmuştur ve hiçbir zaman Git'e eklenmez):

```powershell
# PowerShell (Windows)
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

```bash
# Bash (Linux / macOS)
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

`backend/.env` içindeki başlıca değişkenler (`backend/.env.example` referansı):

- **Django Core & Güvenlik:** `SECRET_KEY`, `DEBUG` (yerel geliştirmede `True`), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `CORS_ALLOWED_ORIGINS`
- **PostgreSQL:** `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE`, `DB_CONN_MAX_AGE`, `DB_CONNECT_TIMEOUT`
- **Opsiyonel Azure Blob Storage:** `USE_AZURE_STORAGE` (yerelde `False`), `AZURE_ACCOUNT_NAME`, `AZURE_ACCOUNT_KEY`, `AZURE_CONTAINER`, `AZURE_CUSTOM_DOMAIN`

`frontend/.env` içindeki değişken (`frontend/.env.example` referansı):

- `VITE_API_BASE_URL=http://127.0.0.1:8000/api/`

### Adım 2: Backend Kurulumu ve Çalıştırma

```powershell
cd backend
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# Linux / macOS: source venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Backend varsayılan olarak `http://127.0.0.1:8000` adresinde çalışır.

### Adım 3: Frontend Kurulumu ve Çalıştırma

Yeni bir terminal açın:

```powershell
cd frontend
npm install
npm run dev
```

Frontend varsayılan olarak `http://localhost:5173` adresinde açılır.

### Alternatif: Docker Compose ile Çalıştırma

PostgreSQL 16 + Gunicorn (`3 worker × 4 thread`) yığınını üretim benzeri ayarlarla tek komutla ayağa kaldırmak için:

```bash
docker compose up --build
```

Sağlık kontrolü (`/api/health/`):

```bash
curl http://localhost:8000/api/health/
# Beklenen yanıt (200 OK): {"status": "ok", "database": "ok"}
```

---

## Test, Doğrulama ve Yük Testi (Faz 5)

### 1. Birim ve Entegrasyon Test Paketi (`92/92`)

Tüm 6 modülü (`accounts`, `analytics`, `api`, `communications`, `education`, `exams`) kapsayan otomatik test paketi PostgreSQL üzerinde çalıştırılır:

```powershell
cd backend
python manage.py test
```

- **Sonuç:** **`92/92` test PASS** (sıfır hata, sıfır atlanan test).

### 2. 50 Teknik Doğrulama Senaryosu (TÜBİTAK 2209-A)

Canlıya çıkış öncesinde TÜBİTAK 2209-A Bölüm 1.2 Hedef 3, Tablo 1 (G1–G6) ve Bölüm 2.7 kapsamında toplam **50 teknik doğrulama senaryosu** otomatik test metotlarıyla birebir eşleştirilerek doğrulanmıştır:

- **30 İşlevsel Süreç Tutarlılığı Senaryosu (`F01`–`F30`):** Başvuru/kayıt (G1), admin onay/ret, tek gerçeklik kaynağı, sınav atama (G4), statik ve uyarlanabilir sınav çözümü (G2), yazma puanlama (G5), kur yerleştirme kararı (G6), materyal/görev/sertifika erişimi (G3), duyurular ve `ExperimentEventLog` kuralları.
- **20 Olumsuz Yetkilendirme ve Sınır Senaryosu (`N01`–`N20`):** Anonim erişim engelleri (`401`), rol/branş ihlalleri (`403`), onaylanmamış/reddedilmiş öğrenci giriş engeli, JWT `auth` rate throttling (`429`), kara listeli/silinmiş kullanıcı refresh token güvenliği, mükerrer sınav gönderimi ve atomik rollback (`400`), çapraz öğrenci IDOR engelleri ve dosya türü/boyut sınırları.
- Ayrıntılı eşleme tablosu: [`docs/faz5-dogrulama-matrisi.md`](docs/faz5-dogrulama-matrisi.md)

### 3. 100 Eşzamanlı Kullanıcı Locust Yük Testi

Yük testi bağımlılıkları üretim imajını şişirmemek için ayrı `backend/requirements-dev.txt` dosyasında tutulur.

```powershell
# 1) Geliştirme / yük testi bağımlılıklarını kur
pip install -r backend/requirements-dev.txt

# 2) Sentetik yük testi verisini oluştur (120 onaylı öğrenci, sınav, materyal, duyuru)
python backend/manage.py seed_load_test --count 120

# 3) Yalnızca yük testi ortamında throttle bayrağını açarak WSGI sunucusunu başlat
# (Canlı üretimde LOAD_TEST_DISABLE_THROTTLE varsayılanı daima False'tur)
$env:LOAD_TEST_DISABLE_THROTTLE="True"
waitress-serve --listen=127.0.0.1:8001 --threads=12 --chdir=backend tomer_core.wsgi:application

# 4) Ayrı terminalde 100 eşzamanlı kullanıcı testini 60 saniye koş
locust -f load_tests/locustfile.py --host=http://127.0.0.1:8001 --headless -u 100 -r 10 -t 60s --csv=load_tests/results

# 5) Yalnızca loadtest_ / [LOADTEST] ön ekli sentetik kayıtları güvenle temizle
python backend/manage.py cleanup_load_test
```

#### Gerçek Ölçüm Özeti (`100` Eşzamanlı Kullanıcı, `60 sn`, `10 kullanıcı/sn` ramp-up)

| Metrik | Ölçülen Değer |
| :--- | :--- |
| **Toplam İstek (60 sn kapanış)** | **`2,959`** *(CSV anlık tablo: `2,907`)* |
| **Hata Oranı** | **`%0.00`** (`0` hata) |
| **Throughput (RPS)** | **`49.90 RPS`** |
| **Genel Medyan Yanıt Süresi (p50)** | **`8 ms`** |
| **Okuma Uçları (`me`, `available-exams`, `evaluations`, `materials`, `announcements`)** | **`6–9 ms` p50** (`14–19 ms` p90) |
| **Atomik Sınav Gönderimi (`submit-static-exam`)** | **`24 ms` p50** (`36 ms` p90) |

Ayrıntılı analiz ve uç bazlı tablo: [`docs/faz5-yuk-testi-raporu.md`](docs/faz5-yuk-testi-raporu.md)

---

## Üretim Hazırlığı & CI/CD

- **Konteyner ve WSGI (`backend/Dockerfile`, `backend/entrypoint.sh`):**
  - `python:3.12-slim` tabanlı, **non-root `appuser`** ile çalışan güvenli imaj.
  - Build aşamasında `collectstatic --noinput` (WhiteNoise), açılışta otomatik `migrate --noinput`.
  - **Gunicorn `3 worker × 4 thread`** (`--workers 3 --threads 4 --timeout 120`): Azure PostgreSQL Flexible Server B1ms bağlantı bütçesiyle (`CONN_MAX_AGE=60`, maks. `12` eşzamanlı bağlantı) tam uyumlu.
- **Opsiyonel Azure Blob Storage:**
  - `USE_AZURE_STORAGE=False` iken yerel `MEDIA_ROOT` kullanılır.
  - `USE_AZURE_STORAGE=True` yapıldığında `django-storages[azure]` devreye girerek kimlik, indirim belgesi, sınav sesi, materyal ve sertifikaları Azure Blob Storage üzerinde saklar (`AZURE_ACCOUNT_NAME`, `AZURE_ACCOUNT_KEY`, `AZURE_CONTAINER`, `AZURE_CUSTOM_DOMAIN`).
- **GitHub Actions İş Akışları (`.github/workflows/`):**
  - **[`ci.yml`](.github/workflows/ci.yml):** `main` dalına her push ve pull request'te PostgreSQL 16 servisiyle `manage.py check --deploy`, `migrate`, `collectstatic`, `manage.py test` (`92` test) ve `frontend` Vite üretim build'ini doğrular.
  - **[`deploy-azure.yml`](.github/workflows/deploy-azure.yml):** Manuel tetikleme (`workflow_dispatch`) veya `vars.AZURE_DEPLOY_ENABLED == 'true'` koşulunda backend Docker imajını **GHCR**'ye push edip **Azure App Service (Linux B1)** üzerine, frontend SPA paketini ise **Azure Static Web Apps** üzerine dağıtır.

---

## Dokümantasyon ve Raporlar

### Temel Tasarım Belgeleri
- [`SPEC.md`](SPEC.md) — TÜBİTAK 2209-A Ürün Şartnamesi ve RBAC Matrisi
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Modüler Monolit Mimarisi ve İş Terimi ↔ Kod Sözlüğü
- [`ROADMAP.md`](ROADMAP.md) — Faz 1–5 Geliştirme Yol Haritası

### Rehberler ve Faz Raporları (`docs/`)
- [`docs/azure-deploy-rehberi.md`](docs/azure-deploy-rehberi.md) — Azure for Students Üretim Dağıtım Rehberi
- [`docs/faz4-degisiklik-raporu.md`](docs/faz4-degisiklik-raporu.md) — Faz 4 Üretim Hazırlığı Değişiklik Raporu ([PDF](docs/faz4-degisiklik-raporu.pdf))
- [`docs/faz5-degisiklik-raporu.md`](docs/faz5-degisiklik-raporu.md) — Faz 5 Teknik Doğrulama ve Yük Testi Raporu ([PDF](docs/faz5-degisiklik-raporu.pdf))
- [`docs/faz5-dogrulama-matrisi.md`](docs/faz5-dogrulama-matrisi.md) — 50 Teknik Doğrulama Senaryosu Matrisi (`30` İşlevsel + `20` Olumsuz)
- [`docs/faz5-yuk-testi-raporu.md`](docs/faz5-yuk-testi-raporu.md) — 100 Eşzamanlı Kullanıcı Locust Yük Testi Raporu
- [`docs/tam-sistem-test-raporu.md`](docs/tam-sistem-test-raporu.md) — Türkçe, İngilizce, Almanca A1→C2 Tam Sistem E2E Test Raporu
- [`docs/tomer-moduler-monolit-ozeti.pdf`](docs/tomer-moduler-monolit-ozeti.pdf) — Modüler Monolit Mimari Özeti (PDF)

### Mimari Karar Kayıtları (`docs/adr/`)
- [`001-modular-monolith-and-service-layer.md`](docs/adr/001-modular-monolith-and-service-layer.md)
- [`002-rbac-jwt-and-env-security.md`](docs/adr/002-rbac-jwt-and-env-security.md)
- [`003-single-student-profile-and-strict-state-transitions.md`](docs/adr/003-single-student-profile-and-strict-state-transitions.md)
- [`004-azure-container-apps-and-private-blob-storage.md`](docs/adr/004-azure-container-apps-and-private-blob-storage.md)
