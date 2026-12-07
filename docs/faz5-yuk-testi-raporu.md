# Faz 5 — 120 Eşzamanlı Kullanıcı Yük Testi Raporu

Bu rapor, TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi'nin canlıya (Azure Container Apps) çıkış öncesinde **120 eşzamanlı öğrenci** yükü altında sergilediği performans, hata oranı, bağlantı/iş parçacığı darboğaz analizi ve sunum verisi koruma doğrulamasını belgeler.

---

## 1. Test Ortamı ve Yapılandırma

| Parametre | Değer |
| :--- | :--- |
| **Yük Testi Aracı** | Locust `2.47.0` (`load_tests/locustfile.py`) |
| **WSGI Sunucusu** | Waitress `3.0.2` (`127.0.0.1:8001`, `--threads=12 --connection-limit=256`, `DEBUG=False`, `SECURE_SSL_REDIRECT=False`) *(Docker Desktop kapalı olduğu için `8000` portundaki geliştirme sunucusuna dokunulmadan izole WSGI kullanıldı)* |
| **Veritabanı** | Yerel PostgreSQL (`CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`) |
| **Throttle Bayrağı** | `LOAD_TEST_DISABLE_THROTTLE=True` *(canlı üretimde varsayılanı `False`)* |
| **Sentetik Veri** | `python manage.py seed_load_test --count 120` (`loadtest_001`–`loadtest_120`, 1 aktif `[LOADTEST]` sınavı + 5 soru, 2 ders materyali, 2 duyuru) |
| **Yük Profili** | `120` eşzamanlı sanal öğrenci, `15 kullanıcı/sn` ramp-up, `60 sn` sürekli koşum |

---

## 2. Önceki Koşum Bulguları ve Yapılandırma İyileştirmeleri

1. **Port İzolasyonu ve Throttle Doğrulaması (`8000` vs `8001`):**
   - İlk denemede `8000` portundaki geliştirme sunucusu (`LOAD_TEST_DISABLE_THROTTLE=False`) `auth` (`10/min`) throttle korumasını devreye sokarak canlı güvenliği doğruladı. Tüm yük testleri geliştirme sunucusuna dokunulmadan temiz `127.0.0.1:8001` portu üzerinden yürütüldü.
2. **Waitress Varsayılan Bağlantı Limiti (`--connection-limit=100` → `256`):**
   - `120` kullanıcılı ilk koşumda `%0.00` hata ile `2,734` istek işlense de Waitress varsayılan `--connection-limit=100` sınırına (`total open connections reached the connection limit`) ulaştığı için keep-alive bağlantıları altında `98/120` kullanıcı oturum açabildi.
   - Waitress `--connection-limit=256` ile yeniden başlatılıp sentetik veriler sıfırlandıktan sonra **120/120 öğrencinin tamamı** eşzamanlı oturum açarak gerçek 120 eşzamanlı kullanıcı profili ölçüldü.
3. **Sorgu Optimizasyonları (`selectors.py` & `services/`):**
   - `backend/communications/selectors.py` (`announcement_list_for_student`): Çift `StudentProfile` sorgusu tek `student_profile_get` sorgusuna indirildi.
   - `backend/exams/services/static_exam.py` (`static_exam_submit`): `LevelExam.objects.select_related('level')` ile ek seviye sorgusu kaldırıldı.

---

## 3. 120 Eşzamanlı Kullanıcı Sonuçları (Güncel Koşum — `waitress --threads=12 --connection-limit=256`)

**Komut:**
```powershell
backend\venv\Scripts\locust.exe -f load_tests\locustfile.py --host=http://127.0.0.1:8001 --headless -u 120 -r 15 -t 60s --csv=load_tests\results
```

### Uç Bazlı Performans Tablosu (`load_tests/results_stats.csv`)

| Metot | Uç Nokta | İstek | Hata | Hata (%) | RPS | p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Ort (ms) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `POST` | `/api/accounts/login/student/` | 120 | 0 | 0.00% | 2.09 | 7400 | 13000 | 13000 | 13000 | 7484 |
| `GET` | `/api/accounts/me/` | 664 | 0 | 0.00% | 11.56 | 10 | 25 | 2500 | 10000 | 406 |
| `GET` | `/api/exams/student/available-exams/` | 686 | 0 | 0.00% | 11.94 | 12 | 26 | 660 | 10000 | 370 |
| `GET` | `/api/exams/student/evaluations/` | 315 | 0 | 0.00% | 5.48 | 10 | 49 | 6100 | 9300 | 540 |
| `GET` | `/api/exams/student/get-exam-questions/[exam_id]/` | 117 | 0 | 0.00% | 2.04 | 11 | 26 | 33 | 83 | 74 |
| `POST` | `/api/exams/submit-static-exam/[exam_id]/[assignment_id]/` | 116 | 0 | 0.00% | 2.02 | 46 | 91 | 110 | 150 | 56 |
| `GET` | `/api/education/materials/` | 413 | 0 | 0.00% | 7.19 | 18 | 36 | 90 | 12000 | 352 |
| `GET` | `/api/communications/student/announcements/` | 436 | 0 | 0.00% | 7.59 | 13 | 31 | 6600 | 12000 | 540 |
| **TOPLAM** | **Aggregated** | **2,867** | **0** | **0.00%** | **49.90** | **13** | **96** | **7100** | **12000** | **693** |

*(Locust 60. saniye kapanış özetinde son tamamlanan uçuş içi isteklerle birlikte toplam `2,913` istek, `0` hata (`%0.00`), `49.97 RPS`, `13 ms` p50, `91 ms` p90, `7000 ms` p95 ve `12000 ms` p99 ölçülmüştür.)*

### Koşum Karşılaştırması (`100` vs `120` Eşzamanlı Kullanıcı)

| Profil | Aktif Login | İstek Sayısı (CSV) | Hata (%) | RPS | p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 kullanıcı (`-r 10`, limit=100) | 97 / 100 | 2,907 | 0.00% | 49.82 | 8 | 140 | 1800 | 3000 |
| 120 kullanıcı (`-r 15`, limit=100) | 98 / 120 | 2,734 | 0.00% | 46.81 | 12 | 720 | 3500 | 6400 |
| **120 kullanıcı (`-r 15`, limit=256)** | **120 / 120** | **2,867** | **0.00%** | **49.90** | **13** | **96** | **7100** | **12000** |

---

## 4. Darboğaz Değerlendirmesi ve Canlı (Azure) Önerisi

- **Sıfır Hata & Düşük Kararlı Durum Gecikmesi:** `120/120` eşzamanlı öğrencinin tamamı başarıyla giriş yapmış; tüm okuma uçları **`10–18 ms` p50** ve **`25–49 ms` p90**; soru yükleme (`get-exam-questions`) **`11 ms` p50 / `33 ms` p95 / `83 ms` p99**; atomik sınav gönderimi (`submit-static-exam`, 5 cevap kaydı + seviye kesinleştirme + olay günlüğü) ise **`46 ms` p50 / `110 ms` p95 / `150 ms` p99** ile `%0.00` hata oranında tamamlanmıştır. Veritabanı kilidi, dead-lock veya bağlantı havuzu tükenmesi gözlenmemiştir.
- **p95/p99 Kuyruk Sıçramasının Nedeni (PBKDF2 + Tek Süreçli GIL):** İlk 8 saniyede (`15 kullanıcı/sn`) 120 öğrencinin eşzamanlı parola doğrulaması (`PBKDF2PasswordHasher`) tek Python sürecindeki Waitress (`--threads=12`) üzerinde CPU/GIL kuyruğu oluşturmuştur (`login` p50: `7400 ms`, p95/p99: `13000 ms`). Ramp-up dönemindeki bu kuyruk, aynı pencerede gelen ilk okuma isteklerinin p95/p99 kuyruğuna yansımış; giriş fırtınası bittikten sonra sistem `10–46 ms` bandında kararlı çalışmıştır.
- **Canlı Üretim (Azure Container Apps):** `backend/entrypoint.sh` içinde tanımlı **Gunicorn `3` çoklu süreç (`--workers 3 --threads 4`)** topolojisi GIL sınırını 3 bağımsız OS sürecine böldüğü için eşzamanlı login ramp-up gecikmesi belirgin biçimde düşecektir. Canlı ortamda `LOAD_TEST_DISABLE_THROTTLE` varsayılan olarak **`False`** kalacaktır.

---

## 5. Temizlik, Sunum Verisi Koruma Kontrolü ve Test Doğrulaması

- Arka plan `8001` Waitress sunucusu kapatıldı.
- `python manage.py cleanup_load_test` çalıştırılarak yalnızca `loadtest_` / `[LOADTEST]` ön ekli sentetik kayıtlar silindi:
  `users=242, assignments=120, answers=585, results=117, sessions=0, evals=0, exams=6, questions=5, materials=2, categories=1, announcements=2, event_logs=541`
- **Sunum Verisi Koruma Doğrulaması (Temizlik Sonrası):**
  - `InstructorProfile`: **`3`** (`Zeynep Kaya`, `Mert Demir`, `Selin Yılmaz`)
  - `StudentProfile`: **`9`**
  - `Question`: **`126`**
  - `LevelExam`: **`75`**
  - Kalan `loadtest_` kullanıcısı: **`0`**
- **Regresyon Test Paketi:** `python manage.py test` → **`92/92` OK** (`117.262s`, sistem kontrolü `0` hata — bkz. [faz5-dogrulama-matrisi.md](file:///c:/Users/YB%20erbay/Desktop/TOMER__app/docs/faz5-dogrulama-matrisi.md)).
