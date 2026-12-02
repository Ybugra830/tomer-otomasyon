# TÖMER Uygulaması — Faz 5 Teknik Doğrulama ve Yük Testi Değişiklik Raporu

**Kapsam:** Canlıya (Azure) çıkış öncesinde tüm olası yetki/sınır açıklarını ve performans darboğazlarını yakalamak için TÜBİTAK 2209-A uyumlu **50 teknik doğrulama senaryosunun** (30 işlevsel + 20 olumsuz) tamamlanması, **100+ eşzamanlı kullanıcı Locust yük testi** altyapısının kurulması, sorgu optimizasyonlarının uygulanması ve yerel üretim benzeri ortamda doğrulanması.  
**Mimari İlke:** Modüler Monolit sınırları (`views → serializers → services/selectors`) korunmuş; üretim Docker imajı şişirilmemiş; `LOAD_TEST_DISABLE_THROTTLE` varsayılan güvenlik kilidi `False` olarak sabitlenmiştir.  
**Toplam Faz 5 Etki:** 7 düzenlenen dosya, 8 yeni dosya (artı `load_tests/results*.csv` ölçüm çıktıları) — toplam **15 kaynak/doküman dosyası**.

---

## 1. Faz 5 Özeti ve Mimari İlkeler

| Mimari İlke | Uygulama ve Doğrulama |
| :--- | :--- |
| **Modüler Monolit Sınırlarının Korunması** | Yük testi veri hazırlama (`seed_load_test`) ve temizleme (`cleanup_load_test`) komutları deney/ölçüm katmanı olan `backend/analytics/management/commands/` altına konumlandırıldı. İş kuralları ve sorgu optimizasyonları ilgili modüllerin kendi `selectors.py` ve `services/` katmanlarında kaldı. |
| **Üretim İmajının Temiz Tutulması (`requirements-dev.txt`)** | `locust>=2.32.0` (`2.47.0`) ve Windows WSGI yedeği `waitress>=3.0.0` (`3.0.2`) paketleri üretim `backend/requirements.txt` dosyasına değil, ayrı `backend/requirements-dev.txt` dosyasına eklendi. `backend/Dockerfile` yalnızca `requirements.txt` kurduğu için üretim konteyner imajı şişmedi. |
| **`LOAD_TEST_DISABLE_THROTTLE` Varsayılan Güvenlik Kilidi** | Tek IP'den gelen 100+ sanal öğrencinin DRF `auth: 10/min` ve `user: 300/min` throttle sınırlarına takılmaması için `settings.py` içine `LOAD_TEST_DISABLE_THROTTLE` ortam bayrağı eklendi. Varsayılan değeri **`False`** olup canlı üretimde hız sınırlaması her zaman aktiftir; bu varsayılan koruma `N07` otomatik testiyle de sabitlenmiştir. |
| **Sentetik Veri İzolasyonu (`loadtest_` / `[LOADTEST]`)** | Tüm yük testi kayıtları `loadtest_` kullanıcı ön eki ve `[LOADTEST]` başlık/metin ön ekiyle üretilir. `cleanup_load_test` yalnızca bu ön eklere sahip kayıtları atomik olarak siler; gerçek veya diğer test kullanıcılarına dokunmaz. |

---

## 2. Dosya Bazlı Tam Değişiklik Dökümü

### 2.1. Bağımlılık ve Ortam Yapılandırması

#### 1) `backend/requirements-dev.txt` *(Yeni Dosya)*
- **Amaç:** Yük testi ve yerel Windows WSGI sunucusu bağımlılıklarını üretim paketlerinden ayırmak.
- **İçerik:** `locust>=2.32.0` (kurulan: `2.47.0`) ve `waitress>=3.0.0` (kurulan: `3.0.2`).
- **Doğrulama:** `backend\venv\Scripts\pip.exe install -r backend\requirements-dev.txt` ve `backend\venv\Scripts\locust.exe --version` (`locust 2.47.0`).

#### 2) `backend/tomer_core/settings.py` *(Değiştirildi: Faz 5 eklentisi +13 / -5 satır)*
- **Amaç:** Yalnızca yük testi ortamında açılabilen, canlı üretimde her zaman kapalı (`False`) kalan throttle anahtarı eklemek.
- **Eklenen kod:**
  ```python
  LOAD_TEST_DISABLE_THROTTLE = _get_bool_env('LOAD_TEST_DISABLE_THROTTLE', default=False)

  _default_throttle_classes = (
      ()
      if LOAD_TEST_DISABLE_THROTTLE
      else (
          'rest_framework.throttling.AnonRateThrottle',
          'rest_framework.throttling.UserRateThrottle',
          'rest_framework.throttling.ScopedRateThrottle',
      )
  )
  ```
- `REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES']` bu değişkene bağlandı; `DEFAULT_THROTTLE_RATES` (`anon: 60/min`, `user: 300/min`, `auth: 10/min`) korundu.

#### 3) `docker-compose.yml` *(Değiştirildi: +1 satır)*
- **Amaç:** Docker Compose ile Gunicorn `3×4` üzerinde yük testi koşulmak istendiğinde bayrağın konteynere aktarılabilmesini sağlamak.
- **Eklenen satır:** `LOAD_TEST_DISABLE_THROTTLE: ${LOAD_TEST_DISABLE_THROTTLE:-False}` (`backend.environment` altında).

---

### 2.2. Sorgu Optimizasyonları (`selectors.py` ve `services/`)

#### 4) `backend/communications/selectors.py` *(Değiştirildi: +6 / -2 satır)*
- **Tespit edilen darboğaz:** `announcement_list_for_student(*, user)` fonksiyonu hem `get_student_language(user)` hem de `student_profile_get(user=user)` çağırarak her öğrenci duyuru isteğinde `StudentProfile` tablosuna **2 kez** sorgu atıyordu.
- **Optimizasyon:** `student_profile_get(user=user)` tek sefer çağrılıp kanonik dil doğrudan `canonicalize_language(student_profile.language)` ile türetildi. 100 eşzamanlı öğrenci koşumunda `/api/communications/student/announcements/` medyan yanıt süresi **`9 ms`** (p90: **`15 ms`**) seviyesinde kaldı.

#### 5) `backend/exams/services/static_exam.py` *(Değiştirildi: +1 / -1 satır)*
- **Tespit edilen darboğaz:** `static_exam_submit(...)` fonksiyonu `LevelExam.objects.filter(id=exam_id).first()` ile sınavı çekiyor, placement sınavı seviye kesinleştirme adımında `exam.level` erişimi sırasında ek bir `SELECT` sorgusu üretiyordu.
- **Optimizasyon:** `LevelExam.objects.select_related('level').filter(id=exam_id).first()` ile sınav ve seviye kaydı tek sorguda birleştirildi. Atomik sınav gönderimi (`/api/exams/submit-static-exam/...`) medyan **`24 ms`** (p90: **`36 ms`**) ile tamamlandı.

---

### 2.3. 50 Teknik Doğrulama Senaryosu ve Yeni Olumsuz/IDOR Testleri

#### 6) `backend/accounts/tests.py` *(Değiştirildi: +34 satır)*
- **Eklenen test (`N07`):** `StudentAuthRegistrationAndDashboardRegressionTests.test_duplicate_student_registration_missing_fields_and_default_throttle_flag`
- **Kapsam:** `LOAD_TEST_DISABLE_THROTTLE` varsayılanının `False` ve `DEFAULT_THROTTLE_CLASSES` listesinin dolu olduğunu; zorunlu alan eksikliği ile öğrenci kaydının `400` döndüğünü; aynı kimlik/pasaport numarası (`identityNo`) ile mükerrer başvurunun `400` ile reddedildiğini doğrular.

#### 7) `backend/exams/tests.py` *(Değiştirildi: Faz 5 eklentisi +76 satır)*
- **Eklenen test sınıfı (`N16`):** `CrossStudentIDORAndOwnershipSecurityTests.test_student_cannot_submit_other_student_assignment_or_read_other_student_session_result`
- **Kapsam:** Öğrenci A'nın Öğrenci B'ye ait `assignment_id` ile `POST /api/exams/submit-static-exam/<exam_id>/<assignment_id>/` gönderme girişiminin `403/404` ile engellendiğini (atama durumunun `BEKLIYOR` olarak korunduğunu) ve Öğrenci B'nin uyarlanabilir sınav sonucuna (`GET /api/exams/result/<session_id>/`) erişiminin `403/404` ile reddedildiğini doğrular.

#### 8) `backend/education/tests.py` *(Değiştirildi: +51 satır)*
- **Eklenen test (`N19`):** `Phase3EducationPerformanceAndEventLogTests.test_student_cannot_complete_other_student_task_and_cannot_see_other_language_materials`
- **Kapsam:** Öğrencinin başka bir öğrenciye atanmış eğitmen görevini `PATCH /api/education/student/tasks/` ile tamamlamasının `403/404` ile reddedildiğini (`is_completed=False` korunduğunu) ve farklı dildeki (`almanca`) ders materyalinin İngilizce öğrencisine sızmadığını doğrular.

#### 9) `docs/faz5-dogrulama-matrisi.md` *(Yeni Dosya)*
- TÜBİTAK 2209-A Bölüm 1.2 Hedef 3, Tablo 1 (G1–G6) ve Bölüm 2.7 kapsamındaki **30 işlevsel (`F01`–`F30`)** ve **20 olumsuz yetki/sınır (`N01`–`N20`)** senaryosunun rol, beklenen HTTP/iş kuralı, test metodu ve sonuç eşlemesini içerir.

---

### 2.4. Yük Testi Altyapısı ve Raporları

#### 10) `backend/analytics/management/commands/seed_load_test.py` *(Yeni Dosya)*
- Idempotent yönetim komutu (`python manage.py seed_load_test --count 120`):
  - `Seviye(ad='A1')` ve `loadtest_instructor` (branş: `turkce`) oluşturur.
  - `loadtest_001`–`loadtest_120` arası 120 onaylı öğrenciyi (`ONAYLANDI`, `is_active=True`, `language='turkce'`, `level='A1'`) önceden hesaplanmış parola hash'i (`make_password('LoadTest2026!')`) ile ~7 saniyede oluşturur/günceller.
  - Yayında (`is_published=True`) `[LOADTEST] Türkçe A1 Seviye Tespit Sınavı` + 5 çoktan seçmeli soru, her öğrenci için `BEKLIYOR` durumunda `StudentExamAssignment` (tekrar koşumlarda otomatik sıfırlanır), 2 `[LOADTEST]` `CourseMaterial` ve 2 `[LOADTEST]` `Announcement` oluşturur.

#### 11) `backend/analytics/management/commands/cleanup_load_test.py` *(Yeni Dosya)*
- Güvenli temizlik komutu (`python manage.py cleanup_load_test`):
  - Yalnızca `loadtest_` kullanıcı adına veya `[LOADTEST]` başlık/metin ön ekine sahip `ExperimentEventLog`, `StudentAnswer`, `StudentExamResult`, `StudentExamAssignment`, `StudentExamSession`, `StudentLevelEvaluation`, `LevelExam`, `Question`, `CourseMaterial` (diskteki dosyalarıyla), `MaterialCategory`, `Announcement` ve `CustomUser` kayıtlarını atomik olarak siler.

#### 12) `load_tests/locustfile.py` *(Yeni Dosya)*
- Thread-safe kullanıcı havuzu (`queue.Queue`) ile 100–120 sanal öğrenciye benzersiz `loadtest_001`–`loadtest_120` hesabı dağıtır.
- `on_start`: `POST /api/accounts/login/student/` ile JWT Bearer token alır.
- Ağırlıklı eşzamanlı öğrenci görevleri:
  - `@task(3)` `GET /api/accounts/me/`
  - `@task(3)` `GET /api/exams/student/available-exams/`
  - `@task(2)` `GET /api/exams/student/get-exam-questions/[exam_id]/` → `POST /api/exams/submit-static-exam/[exam_id]/[assignment_id]/` (sınavını gönderen öğrenci sonraki döngülerde `GET /api/exams/student/evaluations/` çağırır)
  - `@task(2)` `GET /api/education/materials/`
  - `@task(2)` `GET /api/communications/student/announcements/`

#### 13) `docs/faz5-yuk-testi-raporu.md` *(Yeni Dosya)*
- Test ortamı, ilk koşum kök neden analizi, uç bazlı CSV metrikleri, PBKDF2/GIL darboğaz değerlendirmesi ve temizlik doğrulamasını içerir.

*(Ek yardımcı paket dosyaları: `backend/analytics/management/__init__.py` ve `backend/analytics/management/commands/__init__.py`.)*

---

## 3. 50 Teknik Doğrulama Senaryosu Özeti (30 İşlevsel + 20 Olumsuz)

Mevcut `89` testlik paket TÜBİTAK 2209-A gereksinimlerine göre tarandı; eksik tespit edilen `3` olumsuz/IDOR senaryosu (`N07`, `N16`, `N19`) eklenerek toplam test sayısı **`92`** oldu.

| Kategori | Senaryo Aralığı | Kapsanan Modüller ve Kritik Kontroller | Durum |
| :--- | :--- | :--- | :---: |
| **İşlevsel Süreç Tutarlılığı (30)** | `F01` – `F30` | G1 başvuru/onay/profil (`accounts`, `api`), G2/G4/G5/G6 sınav atama–çözme–yazma puanı–kur yerleştirme (`exams`), G3 ders materyali–görev–sertifika (`education`), sistem/kişisel duyurular (`communications`), 300 sn üst sınır & teknik kesinti olay günlüğü (`analytics`). | **30 / 30 PASS** |
| **Olumsuz Yetki ve Sınır (20)** | `N01` – `N20` | Anonim `401`, rol dışı admin/eğitmen `403`, onaylanmamış/reddedilmiş giriş `403`, `auth` throttle `429`, silinmiş/kara liste token `401`, **N07** mükerrer kayıt `400` + throttle bayrağı kilidi, branş dışı atama/puanlama `403`, taslak/atanmamış sınav `403/404`, mükerrer gönderim `400`, geçersiz soru rollback, `C2` üstü kur reddi `400`, **N16** öğrenciler arası atama/sonuç IDOR `403/404`, **N19** öğrenciler arası görev IDOR `403/404` + dil materyal izolasyonu. | **20 / 20 PASS** |
| **Tam Test Paketi Sonucu** | `python manage.py test` | PostgreSQL üzerinde temizlik sonrası çalıştırıldı. | **`92 / 92 OK` (`115.642s`)** |

Tam 50 satırlık senaryo–test eşleme tablosu [docs/faz5-dogrulama-matrisi.md](file:///c:/Users/YB%20erbay/Desktop/TOMER__app/docs/faz5-dogrulama-matrisi.md) dosyasındadır.

---

## 4. 100 Eşzamanlı Kullanıcı Yük Testi Sonuçları

### 4.1. İlk Koşum Kök Neden Tespiti (`port 8000` → `429 Too Many Requests`)
- İlk koşum `http://127.0.0.1:8000` adresine yönlendirildiğinde `POST /api/accounts/login/student/` ucunda `90/100` istek `429` döndü; oturum açabilen 10 öğrencinin diğer tüm uçları `%0.00` hata ile çalıştı.
- **Kök Neden:** `Get-NetTCPConnection` ve `Win32_Process` incelemesinde `8000` portunda daha önceden çalışan yerel `manage.py runserver` (PID `191556`, `LOAD_TEST_DISABLE_THROTTLE=False`) sürecinin açık olduğu ve Windows `SO_REUSEADDR` nedeniyle isteklerin o sürece gittiği tespit edildi. Bu gözlem, `auth` (`10/min`) throttle kilidinin varsayılan olarak devrede olduğunu da canlı doğruladı.
- **Çözüm:** Geliştirme sunucusuna dokunulmadan Waitress (`--threads=12`, `DEBUG=False`, `SECURE_SSL_REDIRECT=False`, `LOAD_TEST_DISABLE_THROTTLE=True`) temiz `127.0.0.1:8001` portunda başlatıldı, `seed_load_test --count 120` ile atamalar sıfırlandı ve 100 eşzamanlı kullanıcı koşumu tekrarlandı.

### 4.2. İkinci Koşum — Temiz `8001` Portu, `waitress --threads=12` (60 sn, `-u 100 -r 10`)

Aşağıdaki metrikler doğrudan `load_tests/results_stats.csv` dosyasından alınmıştır:

| Metot | Uç Nokta | İstek Sayısı | Hata % | RPS | p50 (ms) | p95 (ms) | p99 (ms) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `POST` | `/api/accounts/login/student/` | 97 | 0.00% | 1.66 | 2700 | 3700 | 3900 |
| `GET` | `/api/accounts/me/` | 682 | 0.00% | 11.69 | 7 | 1400 | 2100 |
| `GET` | `/api/exams/student/available-exams/` | 696 | 0.00% | 11.93 | 7 | 1400 | 2400 |
| `GET` | `/api/exams/student/evaluations/` | 308 | 0.00% | 5.28 | 6 | 810 | 1800 |
| `GET` | `/api/exams/student/get-exam-questions/[exam_id]/` | 94 | 0.00% | 1.61 | 8 | 1100 | 2200 |
| `POST` | `/api/exams/submit-static-exam/[exam_id]/[assignment_id]/` | 94 | 0.00% | 1.61 | 24 | 280 | 2600 |
| `GET` | `/api/education/materials/` | 475 | 0.00% | 8.14 | 9 | 980 | 2200 |
| `GET` | `/api/communications/student/announcements/` | 461 | 0.00% | 7.90 | 9 | 270 | 2100 |
| **TOPLAM** | **Aggregated (CSV)** | **2,907** | **0.00%** | **49.82** | **8** | **1800** | **3000** |

> **Kapanış Özeti Notu:** Locust'un 60. saniye sonundaki uçuş içi son istekleriyle birlikte terminal kapanış özeti **`2,959` toplam istek, `0` hata (`%0.00`), `49.90 RPS` ve `8 ms` medyan (p50)** olarak ölçülmüştür.

### 4.3. Darboğaz ve Kapasite Yorumu
- **Sıfır Hata & Çok Hızlı Medyan:** Tüm okuma uçları **`6–9 ms` p50**, atomik 5 soruluk sınav gönderimi **`24 ms` p50** ile `%0.00` hata oranında çalışmıştır. Veritabanı kilidi, dead-lock veya bağlantı hatası oluşmamıştır.
- **p95/p99 Sıçramasının Nedeni:** İlk 10 saniyede 100 kullanıcının eşzamanlı `PBKDF2PasswordHasher` parola doğrulaması tek Python sürecindeki Waitress (`--threads=12`) üzerinde GIL/CPU kuyruğu oluşturmuştur (`login` p50: `2700 ms`). Ramp-up sonrası 45 saniyede tüm uçlar `6–24 ms` bandında stabilize olmuştur.
- **Azure Canlı Beklentisi:** `backend/entrypoint.sh` içindeki **Gunicorn `3 worker × 4 thread`** çoklu süreç yapısı GIL'i 3 bağımsız OS sürecine böldüğü için eşzamanlı login kuyruğu ~3× azalacaktır.

### 4.4. Temizlik Doğrulaması
`python manage.py cleanup_load_test` çıktısı:
`users=242, assignments=120, answers=470, results=94, sessions=0, evals=0, exams=6, questions=5, materials=2, categories=1, announcements=2, event_logs=634` — yalnızca sentetik kayıtlar silinmiş, gerçek verilere dokunulmamıştır.

---

## 5. Yeniden Çalıştırma ve Canlı İzleme Rehberi

### 5.1. Yerel Ortamda Adım Adım Yük Testi (Windows PowerShell)

1. **Sentetik veriyi oluştur (`120` öğrenci):**
   ```powershell
   Push-Location backend; .\venv\Scripts\python.exe manage.py seed_load_test --count 120; Pop-Location
   ```
2. **Yerel üretim benzeri sunucuyu başlat (Docker kapalıysa Waitress, açıksa Docker Compose):**
   ```powershell
   # Seçenek A — Waitress (mevcut 8000 portunda runserver varsa 8001 kullanın):
   Push-Location backend; $env:DEBUG='False'; $env:SECURE_SSL_REDIRECT='False'; $env:LOAD_TEST_DISABLE_THROTTLE='True'; $env:ALLOWED_HOSTS='127.0.0.1,localhost'; .\venv\Scripts\waitress-serve.exe --host=127.0.0.1 --port=8001 --threads=12 tomer_core.wsgi:application

   # Seçenek B — Docker Desktop açıksa Gunicorn 3x4:
   $env:LOAD_TEST_DISABLE_THROTTLE='True'; docker compose up -d --build
   ```
3. **Locust'u çalıştır:**
   - **Headless (otomatik CSV çıktılı):**
     ```powershell
     backend\venv\Scripts\locust.exe -f load_tests\locustfile.py --host=http://127.0.0.1:8001 --headless -u 100 -r 10 -t 60s --csv=load_tests\results
     ```
   - **Canlı Web UI (`http://localhost:8089`):**
     ```powershell
     backend\venv\Scripts\locust.exe -f load_tests\locustfile.py --host=http://127.0.0.1:8001 --web-port=8089
     ```
4. **Test sonrası temizlik:**
   ```powershell
   Push-Location backend; .\venv\Scripts\python.exe manage.py cleanup_load_test; Pop-Location
   ```

### 5.2. Azure Canlı Ortam Doğrulaması İçin Dikkat Edilecek Noktalar
- **Throttle Kilidi:** Canlı ortamda `LOAD_TEST_DISABLE_THROTTLE` varsayılan olarak **`False`** kalmalıdır. Yalnızca planlı bir bakım/doğrulama penceresinde geçici olarak `True` yapılıp test bitiminde derhal `False` değerine döndürülmelidir.
- **Bağlantı Bütçesi:** Azure PostgreSQL B1ms en fazla 35 kullanıcı bağlantısı destekler; Gunicorn `3 × 4 = 12` bağlantı bütçesi bu sınırın güvenle altındadır.
- **Sentetik Veri Temizliği:** Canlı/staging ortamda `seed_load_test` çalıştırıldıysa doğrulama sonunda mutlaka `cleanup_load_test` çalıştırılarak `loadtest_` hesapları ve `[LOADTEST]` kayıtları temizlenmelidir.
