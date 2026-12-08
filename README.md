# LANGUAGE & EXAM CORE — Bütünleşik Dil & Sınav Merkezi

**LANGUAGE & EXAM CORE** (TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi); dil öğretim merkezlerindeki öğrenci başvurusu, onay/ret incelemesi, seviye tespit ve kur sınavı ataması, yazma becerisi puanlaması, kur yerleştirme kararı, kişisel eğitmen notu bildirimleri, ders materyali/canlı ders paylaşımı ve PDF sertifika süreçlerini tek bir güvenli web platformunda birleştiren bütünleşik bir otomasyon sistemidir.

> **Araştırma Projesi Bağlantısı:** Bu sistem, **TÜBİTAK 2209-A (2026 Yılı 1. Dönem)** *"Dil Öğretim Merkezlerinde Bütünleşik Öğrenci ve Sınav Yönetim Sisteminin Geliştirilmesi ve Kullanılabilirliğinin Değerlendirilmesi"* projesi kapsamında geliştirilmiştir.

---

## Proje Özeti, Marka ve Faz 1–5 Geliştirme Kapsamı

- **Marka Kimliği (`LANGUAGE & EXAM CORE`):** Tüm giriş, kayıt, zorunlu şifre değişimi, öğrenci, eğitmen ve yönetici ekranlarında tutarlı kurumsal marka dili ve tek merkezli arayüz yerleşimi.
- **Çok Dilli ve Tam CEFR Kur Sistemi:** **Türkçe** (`turkce`), **İngilizce** (`ingilizce`) ve **Almanca** (`almanca`) dillerinde **`A1 → A2 → B1 → B2 → C1 → C2`** kesintisiz seviye tespit, modül sınavı ve kur ilerleme akışı.
- **3 Rol ve Sunucu Taraflı RBAC İzolasyonu:**
  - **Öğrenci (`STUDENT`):** Online başvuru ve belge yükleme (**G1**), yalnızca kendisine atanmış ve yayında (`is_published=True`) olan sınavları çözme ve atomik gönderme (**G2**), kendi sınav/kur değerlendirme geçmişini, kesinleşmiş seviyesine göre dinamik ilerleme göstergesini (`StudentDashboard`), dinamik bekleyen görev ve okunmamış duyuru rozetlerini (`StudentSidebar`), kişisel eğitmen değerlendirme notlarını, branş/kur materyallerini, canlı dersleri ve yetkili PDF sertifikalarını görüntüleme/indirme (**G3**).
  - **Eğitmen (`INSTRUCTOR`):** Yalnızca kendi dil branşı (`InstructorProfile.department`) sınırları içinde uygun seviye tespit/modül sınavı atama (**G4**), yazma yanıtlarını puanlama ve geri bildirim yazma (**G5**), kur yerleştirme kararını kaydedip öğrenciye özel kişisel değerlendirme notu bildirimi iletme (**G6**), branşına ait ders materyali, görev, canlı ders, sertifika ve duyuruları yönetme.
  - **Yönetici (`ADMIN`):** Eğitmen yaşam döngüsü yönetimi (oluşturma, geçici şifre & ilk girişte zorunlu şifre değişimi akışı `ForcePasswordChange`, güncelleme, pasife alma, silme), tek gerçeklik kaynağı üzerinden öğrenci başvuru onay/ret ve istatistik ekranı, genel sınav/soru havuzu denetimi, sistem geneli duyuru yayınlama ve deney olay günlüğü (`ExperimentEventLog`) raporlama.
- **Faz 1–5 Öne Çıkan Mühendislik Kazanımları:**
  - **Faz 1 (Güvenlik & RBAC):** Merkezi rol/branş izin sınıfları, çapraz öğrenci IDOR engelleri, JWT `auth` hız sınırlama (`throttle`) ve kara listeli refresh token güvenliği.
  - **Faz 2 (Tek Gerçeklik Kaynağı & Analitik):** `CustomUser` + `StudentProfile` konsolidasyonu, admin paneli sayfalama/N+1 optimizasyonu, `ExperimentEventLog` ölçüm altyapısı ve `LANGUAGE & EXAM CORE` markalaması.
  - **Faz 3 (Süreç Tutarlılığı & Bildirimler):** Atomik sınav/değerlendirme servisleri, `Announcement.target_student` ile yalnızca hedef öğrenciye görünen kişisel eğitmen değerlendirme notları, `StudentDashboard`/`StudentSidebar`/`ForcePasswordChange` arayüz iyileştirmeleri ve yetim ses dosyası temizliği (`signals.py`).
  - **Faz 4 (Üretim Hazırlığı & CI/CD):** Non-root Docker imajı, Gunicorn (`3 worker × 4 thread`), WhiteNoise, opsiyonel Azure Blob Storage, `docker-compose.yml`, `/api/health/` ucu ve GitHub Actions (`ci.yml`, `deploy-azure.yml`).
  - **Faz 5 (Doğrulama & Yük Testi):** `92/92` otomatik test, `50` teknik doğrulama senaryosu matrisi ve **120 eşzamanlı kullanıcı** altında `%0.00` hata oranlı Locust yük testi doğrulaması.

---

## Modüler Monolit Mimari

Sistem, **100+ eşzamanlı kullanıcı** hedefini düşük operasyonel karmaşıklık ve yüksek veri tutarlılığıyla karşılamak üzere **Modüler Monolit (Modular Monolith)** mimarisinde geliştirilmiştir:

```text
[React 18 + Vite + Redux Toolkit + Tailwind CSS]
                     │  (Tek merkez: frontend/src/services/api.js — Axios + Bearer JWT)
                     ▼
[Django 6 + DRF + SimpleJWT]  (/api/*, /api/accounts/*, /api/exams/*, /api/education/*, /api/communications/*, /api/analytics/*)
   ├── views.py / views/       → İnce HTTP katmanı (yetki, yönlendirme, durum kodu)
   ├── serializers.py          → Girdi doğrulama ve yanıt serileştirme
   ├── services.py / services/ → Atomik iş kuralları (transaction.atomic), durum geçişleri, olay günlüğü
   └── selectors.py            → Salt-okunur, N+1 korumalı (select_related / prefetch_related) sorgular
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
  [PostgreSQL 16]      [Azure Blob Storage (Opsiyonel)]
  (Ana İlişkisel VT)   (USE_AZURE_STORAGE=True iken medya/belgeler)
```

### Katman Kuralları (`views -> serializers -> services/selectors`)

1. **`views`:** Yalnızca HTTP protokolünden, kimlik doğrulama/yetkilendirmeden (`permissions.py`), serializer çağrısından ve yanıt üretiminden sorumludur; doğrudan karmaşık iş mantığı veya çoklu yazma sorgusu barındırmaz.
2. **`serializers`:** İstek verilerinin tip/biçim/zorunlu alan doğrulamasını ve çıktı serileştirmesini yapar.
3. **`services`:** Tüm durum geçişlerini, çok adımlı yazma işlemlerini (`transaction.atomic`), branş/kur kurallarını ve `ExperimentEventLog` kayıtlarını yönetir.
4. **`selectors`:** Tüm salt-okunur sorguları `select_related` / `prefetch_related` ile N+1 korumalı biçimde toplar.

### Backend Modülleri (`backend/`)

| Modül | Sorumluluk Alanı | Temel Bileşenler |
| :--- | :--- | :--- |
| **`accounts`** | JWT kimlik doğrulama, zorunlu şifre değişimi, rol yönetimi (`ADMIN`, `INSTRUCTOR`, `STUDENT`), profil yönetimi ve dil/branş kanonikleştirme. | `CustomUser`, `StudentProfile`, `InstructorProfile`, `permissions.py`, `language_utils.py`, `services.py`, `selectors.py` |
| **`api`** | Başvuru sözlük/lookup uçları (`AllowAny`), sağlık kontrolü (`/api/health/`) ve admin başvuru onay/ret ile dashboard istatistik akışı. | `Uyruk`, `Dil`, `Seviye`, `SinavTuru`, `IndirimTuru`, `Sube`, `views.py`, `serializers.py` |
| **`exams`** | Sınav ve soru havuzu, atama kuralları, statik/uyarlanabilir sınav oturumları, yazma puanlama, kur değerlendirme kararları ve yetim medya temizliği. | `LevelExam`, `Question`, `StudentExamAssignment`, `StudentExamSession`, `StudentAnswer`, `StudentWritingSubmission`, `StudentLevelEvaluation`, `level_rules.py`, `signals.py`, `services/`, `views/`, `selectors.py` |
| **`education`** | Ders materyalleri, öğrenci notları, eğitmen görevleri, canlı ders bağlantıları ve yetkili PDF sertifika yükleme/indirme. | `MaterialCategory`, `CourseMaterial`, `StudentNote`, `InstructorTask`, `StudentCertificate`, `LiveClass`, `services.py`, `selectors.py` |
| **`communications`** | Sistem geneli admin duyuruları, branş duyuruları ve `target_student` alanı üzerinden yalnızca hedef öğrenciye görünür kişisel eğitmen değerlendirme notları. | `Announcement`, `services.py`, `selectors.py` |
| **`analytics`** | TÜBİTAK 2209-A kullanılabilirlik deneyleri (G1–G6) için zaman damgalı olay günlüğü ve sentetik yük testi yönetim komutları. | `ExperimentEventLog`, `services.py`, `selectors.py`, `management/commands/seed_load_test.py`, `cleanup_load_test.py` |

### Modüller Arası Tek Sahiplik ve İzolasyon İlkeleri

- **Tek Gerçeklik Kaynağı (Single Source of Truth):** Öğrenci kimliği, başvuru onay durumu (`BEKLIYOR`, `ONAYLANDI`, `REDDEDILDI`), hedef dil ve tahmini/kesinleşmiş kur seviyesi yalnızca `CustomUser` + `StudentProfile` üzerinde tutulur.
- **Tek Sahiplik & Doğrudan Tablo Yazmama:** Her veritabanı tablosunun tek bir sahip modülü vardır. Bir modül başka bir modülün tablosuna doğrudan yazmaz; hedef modülün `services` arayüzü üzerinden işlem yapar ve okumalar için `selectors` katmanını kullanır.
- **Kişisel Bildirim & Branş İzolasyonu:** Eğitmen yalnızca kendi `department` branşındaki öğrenci ve sınavlarda işlem yapabilir; `target_student` tanımlı kişisel eğitmen değerlendirme notları diğer öğrencilerin duyuru akışına kesinlikle sızmaz.
- **Deney Olay Günlüğü (`ExperimentEventLog`):** G1–G6 görev akışlarında zaman damgalı ölçüm tutar; görev süresinde **300 saniye üst sınırını** uygular ve teknik kesintileri kullanıcı hatalarından ayırır.

---

## Teknoloji Yığını

| Katman | Teknolojiler |
| :--- | :--- |
| **Backend** | Python `3.12`, Django `6.0.2`, Django REST Framework `3.16.1`, SimpleJWT `5.5.1`, `django-cors-headers`, `python-dotenv` |
| **Veritabanı & Depolama** | PostgreSQL `16` (`psycopg2-binary`), WhiteNoise (`>=6.8.2`, statik dosyalar), `django-storages[azure]` & `azure-storage-blob` (opsiyonel Azure Blob Storage) |
| **WSGI Sunucuları** | Gunicorn (`>=23.0.0`, Docker/Linux üretim — `3 worker × 4 thread`), Waitress (`>=3.0.0`, `requirements-dev.txt`, Windows yerel yük testi) |
| **Frontend** | React `18.3`, Vite `5.4`, Tailwind CSS `4.2`, Redux Toolkit `2.11`, React Router `7`, Axios `1.13`, Lucide React |
| **Altyapı, CI/CD & Test** | Docker, Docker Compose, GitHub Actions (`ci.yml`, `deploy-azure.yml`), Django Test Suite (`92` test), Locust (`>=2.32.0`) |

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
│   ├── communications/            # Sistem, branş ve kişisel eğitmen notu duyuruları
│   ├── education/                 # Ders materyalleri, görevler, canlı dersler, PDF sertifikalar
│   ├── exams/                     # Sınav/soru havuzu, atama, statik/uyarlanabilir sınav, yazma & kur kararı
│   ├── tomer_core/                # Django ayarları (settings.py), kök URL yönlendirme, WSGI/ASGI
│   ├── .env.example               # Örnek backend ortam değişkenleri (gizli değer içermez)
│   ├── Dockerfile                 # python:3.12-slim, non-root appuser, build-time collectstatic
│   ├── entrypoint.sh              # migrate --noinput + Gunicorn (3 worker × 4 thread, timeout 120s)
│   ├── manage.py
│   ├── requirements.txt           # Üretim bağımlılıkları
│   └── requirements-dev.txt       # Yük testi & geliştirme bağımlılıkları (locust, waitress)
├── frontend/
│   ├── public/                    # Statik dosyalar ve SPA yönlendirme yapılandırması
│   ├── src/
│   │   ├── components/            # StudentSidebar, ProtectedRoute, Header, Footer, form bileşenleri
│   │   ├── context/               # AuthContext
│   │   ├── hooks/                 # useExperimentLogger vb. özel hook'lar
│   │   ├── pages/                 # Öğrenci, Eğitmen, Admin sayfaları ve ForcePasswordChange
│   │   ├── services/              # Tek HTTP istemcisi (api.js) ve domain API servisleri
│   │   ├── store/                 # Redux Toolkit store ve slice tanımları
│   │   └── utils/                 # Rol çözümleme ve sayfalama yardımcıları
│   ├── .env.example               # Örnek frontend ortam değişkenleri (VITE_API_BASE_URL)
│   ├── package.json
│   └── vite.config.js
├── load_tests/
│   ├── locustfile.py              # 100+ eşzamanlı öğrenci yük testi senaryosu
│   └── results_*.csv              # Faz 5 güncel 120 kullanıcı Locust ölçüm çıktıları
├── docs/
│   ├── adr/                       # Mimari Karar Kayıtları (ADR-001 .. ADR-004)
│   ├── azure-deploy-rehberi.md    # Azure for Students dağıtım rehberi
│   ├── faz4-degisiklik-raporu.md  # Faz 4 üretim hazırlığı değişiklik raporu (+ PDF)
│   ├── faz5-degisiklik-raporu.md  # Faz 5 doğrulama ve yük testi değişiklik raporu (+ PDF)
│   ├── faz5-dogrulama-matrisi.md  # 50 Teknik Doğrulama Senaryosu Matrisi (30 işlevsel + 20 olumsuz)
│   ├── faz5-yuk-testi-raporu.md   # 120 Eşzamanlı Kullanıcı Locust Yük Testi Raporu
│   ├── tam-sistem-test-raporu.md  # Türkçe, İngilizce, Almanca A1→C2 E2E test raporu
│   ├── tomer-moduler-monolit-ozeti.pdf
│   └── TOMER_Gelistirme_Sureci_Sunumu.pptx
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

### Yöntem 1: Yerel Geliştirme (`venv` + `Vite`)

#### 1. Ortam Dosyalarını `.env.example` Şablonlarından Oluşturma

> **Güvenlik Notu:** Gerçek `.env` dosyaları `.gitignore` ile hariç tutulur; hiçbir şifre, API anahtarı veya gizli anahtar sürüm kontrolüne eklenmez.

```powershell
# Windows (PowerShell)
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

```bash
# Linux / macOS (Bash)
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Kopyalanan dosyalarda kendi yerel değerlerinizi tanımlayın:

- **`backend/.env`** (`backend/.env.example` alanları):
  - **Django & Güvenlik:** `SECRET_KEY`, `DEBUG` (yerelde `True`), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `CORS_ALLOWED_ORIGINS`
  - **PostgreSQL:** `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE`, `DB_CONN_MAX_AGE`, `DB_CONNECT_TIMEOUT`
  - **Opsiyonel Azure Blob Storage:** `USE_AZURE_STORAGE` (yerelde `False`), `AZURE_ACCOUNT_NAME`, `AZURE_ACCOUNT_KEY`, `AZURE_CONTAINER`, `AZURE_CUSTOM_DOMAIN`
- **`frontend/.env`** (`frontend/.env.example` alanları):
  - `VITE_API_BASE_URL=http://127.0.0.1:8000/api/`

#### 2. Backend Kurulumu, Migration ve Sunucu Başlatma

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

Backend varsayılan olarak `http://127.0.0.1:8000` adresinde dinler.

#### 3. Frontend Kurulumu ve Vite Başlatma

Yeni bir terminalde:

```powershell
cd frontend
npm install
npm run dev
```

Frontend varsayılan olarak `http://localhost:5173` adresinde açılır.

### Yöntem 2: Docker Compose (PostgreSQL 16 + Gunicorn)

PostgreSQL 16 ve Gunicorn (`3 worker × 4 thread`) tabanlı backend yığınını tek komutla üretim benzeri yapılandırmayla başlatmak için:

```bash
docker compose up --build
```

### Sağlık Kontrolü (`/api/health/`)

Her iki kurulum yönteminde de uygulama ve veritabanı bağlantısını doğrulamak için:

```bash
curl http://localhost:8000/api/health/
# Beklenen yanıt (200 OK): {"status": "ok", "database": "ok"}
```

---

## Doğrulama ve Yük Testi (Faz 5)

### 1. Otomatik Test Paketi (`92/92 PASS`)

Tüm 6 backend modülünü (`accounts`, `analytics`, `api`, `communications`, `education`, `exams`) kapsayan birim, entegrasyon ve güvenlik testleri PostgreSQL üzerinde çalıştırılır:

```powershell
cd backend
python manage.py test
```

- **Sonuç:** **`92/92` test PASS** (`0` hata, `0` başarısız, `0` atlanan test).

### 2. 50 Teknik Doğrulama Senaryosu Matrisi (TÜBİTAK 2209-A)

Canlıya çıkış öncesinde TÜBİTAK 2209-A Bölüm 1.2 Hedef 3, Tablo 1 (G1–G6) ve Bölüm 2.7 kapsamındaki **50 doğrulama senaryosu** otomatik Django test metotlarıyla birebir eşleştirilerek geçirilmiştir:

- **30 İşlevsel Süreç Tutarlılığı Senaryosu (`F01`–`F30`):** Başvuru/kayıt (G1), admin onay/ret, tek gerçeklik kaynağı, sınav atama (G4), statik/uyarlanabilir sınav çözümü (G2), yazma puanlama (G5), kur yerleştirme kararı (G6), ders materyali/görev/sertifika erişimi (G3), sistem duyuruları, yalnızca hedef öğrenciye görünen kişisel eğitmen değerlendirme notları ve `ExperimentEventLog` 300 sn kuralları.
- **20 Olumsuz Yetkilendirme ve Sınır Senaryosu (`N01`–`N20`):** Anonim erişim reddi (`401`), rol/branş ihlalleri (`403`), onaylanmamış/reddedilmiş öğrenci giriş engeli, JWT `auth` rate limiting (`429`), kara listeli/silinmiş kullanıcı refresh token güvenliği, mükerrer sınav gönderimi ve atomik rollback (`400`), çapraz öğrenci IDOR korumaları ve dosya türü/boyut sınırları.
- Ayrıntılı eşleme matrisi: [`docs/faz5-dogrulama-matrisi.md`](docs/faz5-dogrulama-matrisi.md)

### 3. 100+ Eşzamanlı Kullanıcı Locust Yük Testi (Güncel: `120` Eşzamanlı Kullanıcı)

Yük testi bağımlılıkları üretim imajını sade tutmak için `backend/requirements-dev.txt` içinde ayrılmıştır. Sentetik veriler yalnızca `loadtest_` / `[LOADTEST]` ön ekleriyle üretilir ve test sonrası tek komutla temizlenir:

```powershell
# 1) Geliştirme / yük testi araçlarını kur
pip install -r backend/requirements-dev.txt

# 2) Sentetik yük testi verisini oluştur (120 onaylı öğrenci, sınav, materyal, duyuru)
python backend/manage.py seed_load_test --count 120

# 3) Yalnızca izole yük testi ortamında throttle bayrağını açarak WSGI sunucusunu başlat
# (Canlı üretimde LOAD_TEST_DISABLE_THROTTLE varsayılanı daima False'tur)
$env:LOAD_TEST_DISABLE_THROTTLE="True"
waitress-serve --listen=127.0.0.1:8001 --threads=12 --connection-limit=256 --chdir=backend tomer_core.wsgi:application

# 4) Ayrı terminalde 120 eşzamanlı kullanıcı testini 60 saniye koş
locust -f load_tests/locustfile.py --host=http://127.0.0.1:8001 --headless -u 120 -r 15 -t 60s --csv=load_tests/results

# 5) Yalnızca sentetik yük testi kayıtlarını temizle
python backend/manage.py cleanup_load_test
```

#### Güncel Ölçüm Özeti (`120` Eşzamanlı Kullanıcı, `60 sn`, `15 kullanıcı/sn` ramp-up, `limit=256`)

| Metrik | Ölçülen Değer |
| :--- | :--- |
| **Eşzamanlı Aktif Oturum** | **`120 / 120`** öğrenci |
| **Toplam İstek** | **`2,867`** *(CSV anlık tablo)* · **`2,913`** *(60 sn kapanış özeti)* |
| **Hata Oranı** | **`%0.00`** (`0` hata) |
| **Throughput (RPS)** | **`49.90 RPS`** *(CSV)* · **`49.97 RPS`** *(kapanış)* |
| **Genel Yanıt Süresi (`p50` / `p90`)** | **`13 ms` p50** · **`96 ms` p90** *(kapanışta `91 ms`)* |
| **Okuma Uçları (`me`, `available-exams`, `evaluations`, `materials`, `announcements`)** | **`10–18 ms` p50** (`25–49 ms` p90) |
| **Soru Yükleme (`get-exam-questions`)** | **`11 ms` p50** · **`33 ms` p95** · **`83 ms` p99** |
| **Atomik Sınav Gönderimi (`submit-static-exam`)** | **`46 ms` p50** · **`91 ms` p90** · **`110 ms` p95** · **`150 ms` p99** |

#### Koşum Karşılaştırması (`100` vs `120` Eşzamanlı Kullanıcı)

| Profil | Aktif Login | İstek Sayısı (CSV) | Hata (%) | RPS | p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 kullanıcı (`-r 10`, limit=100) | 97 / 100 | 2,907 | 0.00% | 49.82 | 8 | 140 | 1800 | 3000 |
| 120 kullanıcı (`-r 15`, limit=100) | 98 / 120 | 2,734 | 0.00% | 46.81 | 12 | 720 | 3500 | 6400 |
| **120 kullanıcı (`-r 15`, limit=256)** | **120 / 120** | **2,867** | **0.00%** | **49.90** | **13** | **96** | **7100** | **12000** |

> İlk 8 saniyelik ramp-up penceresindeki `p95/p99` kuyruğu, tek Python sürecindeki Waitress altında eşzamanlı `PBKDF2` parola doğrulaması (CPU/GIL) kaynaklıdır; giriş fırtınası tamamlandıktan sonra sistem `10–46 ms` bandında kararlı çalışır. Üretim konteynerinde (`backend/entrypoint.sh`) tanımlı **Gunicorn `3 worker × 4 thread`** topolojisi bu yükü 3 bağımsız OS sürecine bölerek ramp-up kuyruğunu azaltır.

Ayrıntılı uç bazlı analiz ve temizlik doğrulaması: [`docs/faz5-yuk-testi-raporu.md`](docs/faz5-yuk-testi-raporu.md)

---

## Üretim Hazırlığı, Güvenlik ve CI/CD

- **Güvenlik İlkeleri:**
  - Tüm gizli anahtarlar, veritabanı parolaları ve depolama erişim bilgileri yalnızca ortam değişkenlerinden (`.env` / bulut App Settings / GitHub Secrets) okunur; sürüm kontrolünde yalnızca boş şablonlar (`.env.example`) bulunur.
  - Üretimde (`DEBUG=False`) HTTPS yönlendirme, HSTS, `SECURE_PROXY_SSL_HEADER`, `X-Frame-Options`, CSRF/CORS beyaz liste ve JWT `auth` rate throttling (`LOAD_TEST_DISABLE_THROTTLE=False`) varsayılan olarak etkindir.
  - Refresh token rotasyonu ve kara liste (`blacklist`) aktiftir; silinmiş veya kara listeli kullanıcı token'ları `500` üretmeden temiz `401` döner.
- **Konteyner & Depolama (`backend/Dockerfile`, `backend/entrypoint.sh`):**
  - `python:3.12-slim` tabanlı, **non-root `appuser`** ile çalışan imaj.
  - Build aşamasında `collectstatic --noinput` (WhiteNoise), açılışta otomatik `migrate --noinput` ve `gunicorn --workers 3 --threads 4 --timeout 120`.
  - `USE_AZURE_STORAGE=True` yapıldığında kimlik/indirim belgeleri, sınav sesleri, ders materyalleri ve sertifikalar özel Azure Blob Storage kapsayıcısında saklanır.
- **GitHub Actions İş Akışları (`.github/workflows/`):**
  - **[`ci.yml`](.github/workflows/ci.yml):** `main` dalına her push ve pull request'te PostgreSQL 16 servisiyle `manage.py check --deploy`, `migrate`, `collectstatic`, `manage.py test` (`92` test) ve `frontend` Vite üretim build'ini doğrular.
  - **[`deploy-azure.yml`](.github/workflows/deploy-azure.yml):** Manuel tetikleme (`workflow_dispatch`) veya `vars.AZURE_DEPLOY_ENABLED == 'true'` durumunda backend Docker imajını GHCR'ye push edip Azure App Service (Linux B1) üzerine, frontend SPA paketini ise Azure Static Web Apps üzerine dağıtır.

---

## Dokümantasyon ve Raporlar

### Temel Tasarım Belgeleri
- [`SPEC.md`](SPEC.md) — TÜBİTAK 2209-A Ürün Şartnamesi ve RBAC Matrisi
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Modüler Monolit Mimarisi ve İş Terimi ↔ Kod Sözlüğü
- [`ROADMAP.md`](ROADMAP.md) — Faz 1–5 Geliştirme Yol Haritası

### Rehberler, Raporlar ve Sunumlar (`docs/`)
- [`docs/azure-deploy-rehberi.md`](docs/azure-deploy-rehberi.md) — Azure for Students Sıfırdan Dağıtım Rehberi
- [`docs/faz4-degisiklik-raporu.md`](docs/faz4-degisiklik-raporu.md) — Faz 4 Üretim Hazırlığı Değişiklik Raporu ([PDF](docs/faz4-degisiklik-raporu.pdf))
- [`docs/faz5-degisiklik-raporu.md`](docs/faz5-degisiklik-raporu.md) — Faz 5 Teknik Doğrulama ve Yük Testi Raporu ([PDF](docs/faz5-degisiklik-raporu.pdf))
- [`docs/faz5-dogrulama-matrisi.md`](docs/faz5-dogrulama-matrisi.md) — 50 Teknik Doğrulama Senaryosu Matrisi (`30` İşlevsel + `20` Olumsuz)
- [`docs/faz5-yuk-testi-raporu.md`](docs/faz5-yuk-testi-raporu.md) — 120 Eşzamanlı Kullanıcı Locust Yük Testi Raporu
- [`docs/tam-sistem-test-raporu.md`](docs/tam-sistem-test-raporu.md) — Türkçe, İngilizce, Almanca A1→C2 Tam Sistem E2E Test Raporu
- [`docs/tomer-moduler-monolit-ozeti.pdf`](docs/tomer-moduler-monolit-ozeti.pdf) — Modüler Monolit Mimari Özeti (PDF)
- [`docs/TOMER_Gelistirme_Sureci_Sunumu.pptx`](docs/TOMER_Gelistirme_Sureci_Sunumu.pptx) — Geliştirme Süreci Sunumu
- [`docs/LANGUAGE-EXAM-CORE-Sunum-15dk.pptx`](docs/LANGUAGE-EXAM-CORE-Sunum-15dk.pptx) — 15 Dakikalık 2 Konuşmacılı Proje Sunumu (Frontend → Backend & 120 Kullanıcı Testi → Ortak Canlı Demo)

### Mimari Karar Kayıtları (`docs/adr/`)
- [`001-modular-monolith-and-service-layer.md`](docs/adr/001-modular-monolith-and-service-layer.md)
- [`002-rbac-jwt-and-env-security.md`](docs/adr/002-rbac-jwt-and-env-security.md)
- [`003-single-student-profile-and-strict-state-transitions.md`](docs/adr/003-single-student-profile-and-strict-state-transitions.md)
- [`004-azure-container-apps-and-private-blob-storage.md`](docs/adr/004-azure-container-apps-and-private-blob-storage.md)
