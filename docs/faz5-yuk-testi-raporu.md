# Faz 5 — 100+ Eşzamanlı Kullanıcı Yük Testi Raporu

Bu rapor, TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi'nin canlıya (Azure Container Apps) çıkış öncesinde **100 eşzamanlı öğrenci** yükü altında sergilediği performans, hata oranı ve darboğaz analizini belgeler.

---

## 1. Test Ortamı ve Yapılandırma

| Parametre | Değer |
| :--- | :--- |
| **Yük Testi Aracı** | Locust `2.47.0` (`load_tests/locustfile.py`) |
| **WSGI Sunucusu** | Waitress `3.0.2` (`--threads=12`, `DEBUG=False`, `SECURE_SSL_REDIRECT=False`) *(Docker Desktop kapalı olduğu için yerel WSGI yedeği kullanıldı)* |
| **Veritabanı** | Yerel PostgreSQL (`CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`) |
| **Throttle Bayrağı** | `LOAD_TEST_DISABLE_THROTTLE=True` *(canlı üretimde varsayılanı `False`)* |
| **Sentetik Veri** | `python manage.py seed_load_test --count 120` (`loadtest_001`–`loadtest_120`, 1 aktif sınav + 5 soru, 2 ders materyali, 2 duyuru) |
| **Yük Profili** | `100` eşzamanlı sanal öğrenci, `10 kullanıcı/sn` ramp-up, `60 sn` sürekli koşum |

---

## 2. İlk Koşum Tespiti ve Kök Neden Analizi

1. **İlk Koşum (`http://127.0.0.1:8000`):**
   - `POST /api/accounts/login/student/` ucunda `90/100` istek `429 Too Many Requests` döndü; oturum açabilen 10 öğrencinin diğer tüm uçları `%0.00` hata ile çalıştı.
   - **Kök Neden:** `8000` portunda daha önceden çalışan yerel `manage.py runserver` süreci (`LOAD_TEST_DISABLE_THROTTLE=False`) açık olduğu için Windows `SO_REUSEADDR` davranışı istekleri bu sürece yönlendirdi. Bu durum aynı zamanda `auth` (`10/min`) throttle korumasının varsayılan olarak aktif olduğunu canlı doğruladı.
   - **Çözüm:** Geliştirme sunucusuna dokunulmadan Waitress `127.0.0.1:8001` üzerinde başlatıldı, sentetik atamalar `seed_load_test --count 120` ile sıfırlandı ve 100 eşzamanlı kullanıcı testi tekrar koşuldu.

2. **Ön Optimizasyonlar (`selectors.py` & `services/`):**
   - `backend/communications/selectors.py` (`announcement_list_for_student`): Öğrenci duyurularında `StudentProfile` tablosunu iki kez sorgulayan yapı tek `student_profile_get` sorgusuna indirildi.
   - `backend/exams/services/static_exam.py` (`static_exam_submit`): `LevelExam.objects.select_related('level')` ile placement sınavı gönderiminde oluşan ek seviye sorgusu kaldırıldı.

---

## 3. 100 Eşzamanlı Kullanıcı Sonuçları (İkinci Koşum — `waitress --threads=12`)

**Komut:**
```powershell
backend\venv\Scripts\locust.exe -f load_tests\locustfile.py --host=http://127.0.0.1:8001 --headless -u 100 -r 10 -t 60s --csv=load_tests\results
```

### Uç Bazlı Performans Tablosu (`load_tests/results_stats.csv`)

| Metot | Uç Nokta | İstek | Hata | Hata (%) | RPS | p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Ort (ms) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `POST` | `/api/accounts/login/student/` | 97 | 0 | 0.00% | 1.66 | 2700 | 3400 | 3700 | 3900 | 2542 |
| `GET` | `/api/accounts/me/` | 682 | 0 | 0.00% | 11.69 | 7 | 17 | 1400 | 2100 | 120 |
| `GET` | `/api/exams/student/available-exams/` | 696 | 0 | 0.00% | 11.93 | 7 | 16 | 1400 | 2400 | 129 |
| `GET` | `/api/exams/student/evaluations/` | 308 | 0 | 0.00% | 5.28 | 6 | 14 | 810 | 1800 | 94 |
| `GET` | `/api/exams/student/get-exam-questions/[exam_id]/` | 94 | 0 | 0.00% | 1.61 | 8 | 14 | 1100 | 2200 | 103 |
| `POST` | `/api/exams/submit-static-exam/[exam_id]/[assignment_id]/` | 94 | 0 | 0.00% | 1.61 | 24 | 36 | 280 | 2600 | 118 |
| `GET` | `/api/education/materials/` | 475 | 0 | 0.00% | 8.14 | 9 | 19 | 980 | 2200 | 105 |
| `GET` | `/api/communications/student/announcements/` | 461 | 0 | 0.00% | 7.90 | 9 | 15 | 270 | 2100 | 90 |
| **TOPLAM** | **Aggregated** | **2,907** | **0** | **0.00%** | **49.82** | **8** | **140** | **1800** | **3000** | **192** |

*(Locust 60. saniye kapanış özetinde son tamamlanan uçuş içi isteklerle birlikte toplam `2,959` istek, `0` hata (`%0.00`), `49.90 RPS` ve `8 ms` medyan ölçülmüştür.)*

---

## 4. Darboğaz Değerlendirmesi ve Canlı (Azure) Önerisi

- **Sıfır Hata & Çok Düşük Medyan Yanıt Süresi:** 100 eşzamanlı öğrenci altında tüm okuma uçları (`me`, `available-exams`, `evaluations`, `get-exam-questions`, `materials`, `announcements`) **`6–9 ms` p50** ve **`14–19 ms` p90**; atomik sınav gönderimi (`submit-static-exam`, 5 cevap kaydı + seviye kesinleştirme + olay günlüğü) **`24 ms` p50** ve **`36 ms` p90** ile `%0.00` hata oranında çalışmıştır. Veritabanı kilidi, dead-lock veya bağlantı havuzu tükenmesi gözlenmemiştir.
- **p95/p99 Kuyruk Sıçramasının Nedeni (PBKDF2 + Tek Süreçli GIL):** İlk 10 saniyede 100 öğrencinin eşzamanlı parola doğrulaması (`PBKDF2PasswordHasher`) tek Python sürecindeki Waitress (`--threads=12`) üzerinde CPU/GIL kuyruğu oluşturmuştur (`login` p50: `2700 ms`). Ramp-up tamamlandıktan sonraki 45 saniyede tüm uçlar `6–24 ms` bandına inmiştir.
- **Canlı Üretim (Azure Container Apps):** `backend/entrypoint.sh` içinde tanımlı **Gunicorn `3` çoklu süreç (`--workers 3 --threads 4`)** topolojisi GIL sınırını 3 bağımsız OS sürecine böldüğü için eşzamanlı login ramp-up maliyeti yaklaşık 3 kat düşecektir. Ayrıca canlı ortamda `LOAD_TEST_DISABLE_THROTTLE` varsayılan olarak **`False`** kalacaktır.

---

## 5. Temizlik ve Test Sonrası Doğrulama

- `python manage.py cleanup_load_test` çalıştırıldı:
  `users=242, assignments=120, answers=470, results=94, sessions=0, evals=0, exams=6, questions=5, materials=2, categories=1, announcements=2, event_logs=634` yalnızca sentetik kayıtlar silindi; gerçek/mevcut kayıtlara dokunulmadı.
- Arka plan Waitress sunucusu kapatıldı.
- Tam Django test paketi (`92` test) yeniden çalıştırıldı (bkz. [faz5-dogrulama-matrisi.md](file:///c:/Users/YB%20erbay/Desktop/TOMER__app/docs/faz5-dogrulama-matrisi.md)).
