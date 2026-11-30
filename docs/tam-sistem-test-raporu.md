# TÖMER Otomasyon — Tam Kapsamlı Uçtan Uca (E2E) Fiziksel Sistem, Güvenlik ve Kara/Beyaz Kutu Test Raporu

**Test Tarihi:** 30.11.2026  
**Test Ortamı:** Gerçek PostgreSQL + Django (`http://127.0.0.1:8000`) + Vite/React (`http://localhost:5173`) + Canlı Chromium Tarayıcı + HTTP İstemcisi  
**Kapsam Kuralı:** Uygulama kodunda (`backend/`, `frontend/`) hiçbir değişiklik yapılmadan yürütülmüştür (`git status` temiz; yalnızca bu rapor oluşturulmuştur).  
**Sentetik Test Verileri:** `e2e_admin`, `e2e_ogrenci_en`, `e2e_ogrenci_tr`, `e2e_egitmen` (`e2e_egitmen_en@tomer.test`), `e2e_egit_tr` (`e2e_egitmen_tr@tomer.test`) ve negatif kayıt testlerinde kabul edilen `e2e_neg_email`, `e2e_neg_exe`, `e2e_neg_big` kayıtları (silinmedi, kullanıcı onayı bekleniyor).

---

## 1. Yönetici Özeti

| Metrik | Değer |
| :--- | :---: |
| **Toplam Yürütülen Test Senaryosu** | **35** (`ST-01..04`, `TC-01..24`, `SEC-01..07`) |
| **Geçti (PASS)** | **26** |
| **Kısmi / Uyarı (PARTIAL)** | **2** (`TC-05`, `TC-22`) |
| **Kaldı (FAIL)** | **7** (`ST-04`, `TC-02`, `TC-06`, `TC-20`, `SEC-07` — alt bulgular dahil) |
| **Toplam Tespit Edilen Hata (Bug)** | **9** (3 Kritik, 4 Yüksek/Orta, 2 Düşük/UI) |
| **Django Otomatik Test Paketi (`TC-24`)** | **76 / 76 Geçti** (`169.87s`; `coverage` paketi ortamda kurulu değil) |
| **OWASP Yetki & İzolasyon Testleri (`SEC-01..06`)** | **6 / 6 Geçti** (Anonim `401`, Dikey `403`, Yatay/IDOR `403/404`, Branş İzolasyonu `403`, SQLi/XSS güvenli) |

> **Öne Çıkan Kritik Bulgular:**
> 1. **Adaptif Sınavda PostgreSQL HTTP 500 (`TC-20`, `ST-04`):** `POST /api/exams/submit-answer/` ucu `select_for_update()` ile nullable `select_related('exam', 'current_level')` birleşimi nedeniyle gerçek PostgreSQL'de `NotSupportedError` (HTTP `500`) fırlatmaktadır; `DEBUG=True` nedeniyle ham Django stack trace HTML yanıtı dönmektedir (`SEC-07`).
> 2. **Reddedilen Öğrencinin Giriş Yapabilmesi (`TC-06`):** Admin tarafından reddedilen (`is_active=False`, `approval_status='REDDEDILDI'`) öğrenci `/api/token/` ucunda `401` alırken, frontend'in kullandığı `/api/accounts/login/student/` ucundan **`200 OK` ile geçerli JWT token** alabilmektedir.
> 3. **Öğrenci Kayıt Ucu Girdi/Dosya Doğrulama Eksikliği (`TC-02`):** `POST /api/accounts/register/student/` geçersiz e-posta (`abc@`), zararlı dosya uzantısı (`.exe`) ve 12 MB boyutlu dosyaları `201 Created` ile kabul etmektedir; ayrıca kayıt olan öğrenci `BEKLIYOR` yerine doğrudan `ONAYLANDI` olarak açılmaktadır.

---

## 2. Test Senaryosu ve Sonuç Tablosu

### Bölüm 1 — Statik Analiz & Ön Duman Testi (Smoke Test)

| TC_ID | Kategori | Beklenen Sonuç | Gerçekleşen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :---: |
| **ST-01** | Statik Analiz | `manage.py check --deploy` uyarıları not edilir; `makemigrations --check --dry-run` bekleyen migration olmadığını doğrular. | `check --deploy`: 6 geliştirme uyarısı (`security.W004`, `W008`, `W009`, `W012`, `W016`, `W018`). `makemigrations --check --dry-run`: `No changes detected`. | **GEÇTİ** |
| **ST-02** | Statik Analiz | `frontend/src` içinde `api.js` hariç sabit `localhost:8000`/`127.0.0.1:8000` veya doğrudan `axios` importu olmamalı. | Tüm `frontend/src` taramasında (`api.js` hariç) **0 eşleşme** bulundu. | **GEÇTİ** |
| **ST-03** | Derleme (Build) | `npm run build` hatasız derlenmeli. | `vite build` `9.40s` içinde hatasız tamamlandı (`dist/assets/index-C3MYii-d.js` 533.04 kB, yalnızca chunk boyutu uyarısı). | **GEÇTİ** |
| **ST-04** | Tarayıcı Konsol & Ağ | Tüm sayfalarda 0 `console.error`, 0 `pageerror`, 0 beklenmeyen HTTP `500`. | Admin, Eğitmen ve Öğrenci sayfalarının tamamında 0 `pageerror` görüldü; ancak `/sinav/seviye-tespit` (`TC-20`) sırasında `POST /api/exams/submit-answer/` → **HTTP 500** ve `console.error` (`AxiosError: 500`, `ExamApi.js:22`) yakalandı. | **KALDI** |

---

### Bölüm 2 — Kara Kutu İşlevsel & Kullanım Durumu Testleri

| TC_ID | Kategori | Beklenen Sonuç | Gerçekleşen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :---: |
| **TC-01** | Kayıt (G1) | `e2e_ogrenci_en` (`İngilizce/A1`) ve `e2e_ogrenci_tr` (`Türkçe/A1`) belge yükleyerek kaydolur. | `/` sayfasından (`e2e_belge.pdf` ile) her iki öğrenci `201 Created` ile kaydoldu. *(Not: `/register` rotası tanımlı değil, boş `<main>` render ediyor — bkz. BUG-08).* | **GEÇTİ** |
| **TC-02** | Negatif Eşdeğer Aralık (G1) | Boş zorunlu alan, geçersiz e-posta (`abc@`), mükerrer TC, `.exe` dosya ve 12 MB dosya → hepsi `400`. | Boş alan (`400`) ve mükerrer TC (`400`) reddedildi; **ancak** geçersiz e-posta (`abc@`), `.exe` dosya ve 12 MB dosya **`201 Created`** ile kabul edildi (bkz. BUG-03). | **KALDI** |
| **TC-03** | Giriş Karar Tablosu & Throttle | 4 kullanıcı/şifre kombinasyonu (`200/401/401/401`) + ardışık hatalı girişte `/api/token/` → `429`. | Karar tablosu `200/401/401/401` döndü; ardışık hatalı girişlerde 9. denemede (`auth: 10/min`) **`429 Too Many Requests`** döndü. | **GEÇTİ** |
| **TC-04** | Admin Giriş & F5 | `/admin-login` → `/admin-panel`; F5 sonrası `/admin-panel`'de kalır. | `e2e_admin` ile `/admin-panel` açıldı; F5 sonrası URL `/admin-panel` olarak korundu, öğrenci paneline yönlenmedi. | **GEÇTİ** |
| **TC-05** | Admin Tek Veri Kaynağı | `AdminDashboard` sayaçları ile `StudentManagement` sekmeleri birebir eşit olmalı. | `Bekleyen (0)`, `Onaylı (11)`, `Reddedilen (0)` her iki ekranda eşit; **ancak** `Toplam Öğrenci = 12` (`0+11+0≠12`) ve `Aktif Eğitmen = 10` iken `AddInstructor` listesi `3` kayıt gösterdi (bkz. BUG-05). | **KISMİ** |
| **TC-06** | Öğrenci Durum Geçişi | `BEKLIYOR→ONAYLANDI`, `REDDEDILDI` (silinmez + giriş engellenir) → tekrar `ONAYLANDI` + F5. | Kayıtlar doğrudan `ONAYLANDI` açıldı. `e2e_ogrenci_tr` Reddet→F5→Onayla→F5 UI'da kalıcı çalıştı ve silinmedi; **ancak** `REDDEDILDI` (`is_active=False`) iken `/api/accounts/login/student/` **`200 OK` ile JWT verdi** (`/api/token/` `401` verdi) (bkz. BUG-02, BUG-06). | **KALDI** |
| **TC-07** | Eğitmen Oluşturma | `AddInstructor` ile 2 eğitmen oluşturulur; rastgele geçici şifre ≠ TC ve kopyalanabilir kartta görünür. | `e2e_egitmen` (`?*iJH3*Wq0V8`) ve `e2e_egit_tr` (`N%IF#jOuc56G`) kopyalanabilir tek seferlik şifre kartıyla oluşturuldu. *(Not: TC alanı `maxlength="11"` uyguladığı için 11 karakterden uzun girişi kırpıyor — bkz. BUG-09).* | **GEÇTİ** |
| **TC-08** | Eğitmen Düzenleme, Pasife Alma & Silme | `PATCH` + F5 kalıcılık; 3. eğitmen pasife alınınca giriş reddi; `?hard=true` güvenli silme. | UI'da `EgitmenENUpdated` F5 sonrası kalıcı; 3. eğitmen (`id=43`) pasife alınınca giriş `401` ("Hesabınız pasife alınmıştır") ile reddedildi; `DELETE ?hard=true` → `204`. | **GEÇTİ** |
| **TC-09** | Sistem Duyuruları | `ALL` ve `STUDENT` duyurusu oluştur → F5 → öğrencide gör → adminden sil → öğrenciden kaybolsun. | `id=4 (ALL)` ve `id=5 (STUDENT)` F5 sonrası korundu ve öğrencide göründü; `DELETE /api/communications/admin/announcements/4/` (`204`) sonrası `id=4` öğrenci listesinden kayboldu. | **GEÇTİ** |
| **TC-10** | AdminSidebar & Sınav Merkezi | Tüm sol menü linkleri çalışır; soru ekleme, sınav oluşturma ve `ToggleExamStatus` çalışır. | 5 menü linkinin tamamı hatasız açıldı; soru `94` (MC) + `95` (Yazma) ve `E2E English A1 Exam` (`id=61`) oluşturuldu; `ToggleExamStatus` → `Yayında` (F5 kalıcı). | **GEÇTİ** |
| **TC-11** | Zorunlu Şifre Değişimi | Geçici şifreyle giriş → `/sifre-belirle` → yeni şifre → `/egitmen-panel`; eski şifre geçersiz. | `e2e_egitmen_en@tomer.test` geçici şifreyle `/sifre-belirle`'ye yönlendi, `E2eInstrEN!2026` sonrası `/egitmen-panel` açıldı; eski geçici şifreyle giriş `401` döndü. | **GEÇTİ** |
| **TC-12** | Eğitmen Branş İzolasyonu | İngilizce eğitmen yalnızca İngilizce öğrencileri görür; `e2e_ogrenci_tr` görünmez. | `/egitmen-ogrenciler` listesinde `E2E OgrenciEN` göründü; `E2E OgrenciTR` listelenmedi. | **GEÇTİ** |
| **TC-13** | Materyal, Görev, Canlı Ders, Duyuru | Materyal + görev yükle (arşivde gör), canlı ders aç, eğitmen duyurusu yayınla. | `E2E English Material` (`200`), `E2E English Task` (`201`) arşivde göründü; canlı ders (`id=3`, `201`) ve eğitmen duyurusu (`id=6`, `201`) oluşturuldu; mesajlar/değerlendirme ekranları hatasız açıldı. | **GEÇTİ** |
| **TC-14** | Sınav Atama (G4) | İngilizce eğitmen, İngilizce öğrenciye yayınlı sınav atar. | `POST /api/exams/instructor/assign-exams/` → `201 Created` (`"1 sınav başarıyla atandı."`). | **GEÇTİ** |
| **TC-15** | Yazma Değerlendirme & Sınır Değer (G5) | `-1`, `101`, `"abc"`, `""` → `400`; `0`, `50`, `100`, `85` → `200/201`; `submit-grade` → `200`. | Sınır dışı 4 değerin tamamı `400`; sınır/geçerli değerler `[0, 50, 100, 85]` tamamı `201 Created` (ort: `64, 74, 84, 81`); `submit-grade` (`ans_id=117`) → `200 OK`. | **GEÇTİ** |
| **TC-16** | Kur Yükseltme (G6) | Ön koşulsuz kur yükseltme reddedilir (`400`); değerlendirme sonrası `A1→A2` güncellenir ve profilde görünür. | Ön koşulsuz `level-up` → `400` ("Yazma puanı girilmiş bir kur değerlendirme kaydı olmadan seviye yükseltilemez"); değerlendirme sonrası `200 OK` ve DB + `/api/accounts/profile/` (`kesinSeviye: A2`, `tahminiSeviye: A2`) doğrulandı. | **GEÇTİ** |
| **TC-17** | Sertifika Atama | Eğitmen öğrenciye sertifika yükler (`assign-certificate/`). | `POST /api/education/instructor/assign-certificate/` → `201 Created` (`id=2`, `level=A1`). | **GEÇTİ** |
| **TC-18** | Öğrenci Girişi & Tüm Sekmeler | `/login` → tüm 8 öğrenci sekmesi veri yükleyerek hatasız açılır. | `Gösterge Paneli`, `Ders Materyalleri`, `Canlı Dersler`, `Sınav Sonuçları`, `Eğitmen Görevleri`, `Duyurular`, `Sertifikalarım`, `Profilim` tamamı `200 OK` ve 0 konsol hatasıyla yüklendi. | **GEÇTİ** |
| **TC-19** | Statik Sınav & Mükerrer Engel (G2) | `ExamPlayer` ile sınav çözülüp gönderilir; ikinci gönderim `400` ile reddedilir. | `/sinav-coz/61` → `200 OK` (`score: 100.0`, sonuç listesinde `BAŞARILI`); aynı sınava 2. `POST` → `400` ("Bu sınav daha önce tamamlanmış, mükerrer gönderim yapılamaz."). | **GEÇTİ** |
| **TC-20** | Adaptif Sınav Akışı | `exams/start/` → `submit-answer/` → `result/<id>/` hatasız tamamlanır. | `start/` `201` döndü ancak önce şıksız soru (`id=93`) geldi; şıklı soruda (`id=90`) `POST /api/exams/submit-answer/` **HTTP 500 (`NotSupportedError`)** verdi ve `result/<id>/` ekranına ulaşılamadı (bkz. BUG-01, BUG-04). | **KALDI** |
| **TC-21** | Materyal, Notlar, Canlı Ders & Sertifika (G3) | Öğrenci not ekler/günceller (F5 kalıcı), materyal/canlı ders/duyuruyu görür, sertifikayı indirir. | Not CRUD F5 sonrası kalıcı; materyal, canlı ders linki, görev ve 3 duyuru görünür; `GET /api/education/student/certificates/2/download/` → `200 OK` geçerli `%PDF` baytları. | **GEÇTİ** |

---

### Bölüm 3 — Güvenlik (OWASP Top 10) & Olumsuz Yetki Testleri

| TC_ID | Kategori | Beklenen Sonuç | Gerçekleşen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :---: |
| **SEC-01** | Anonim Erişim (Broken Auth) | Token olmadan admin, eğitmen, öğrenci ve analytics uçları → `401`. | 7 farklı korumalı uçta (`dashboard-stats`, `bekleyenler`, `instructor/list`, `instructor/students`, `profile`, `analytics/admin/events`, `analytics/events`) tamamı **`401`**. | **GEÇTİ** |
| **SEC-02** | Dikey Yetki (Öğrenci → Admin/Eğitmen) | Öğrenci token'ıyla 11 admin/eğitmen ucuna istek → hepsi `403`. | `dashboard-stats`, `bekleyenler`, `instructor/create`, `PATCH/DELETE instructor/37`, `POST/DELETE admin/announcements`, `analytics/admin/events`, `submit-grade`, `level-up`, `instructor/upload` → **11/11 `403`**. | **GEÇTİ** |
| **SEC-03** | Dikey Yetki (Eğitmen → Admin) | Eğitmen token'ıyla 5 admin ucuna istek → hepsi `403`. | Admin duyuru `POST/DELETE`, eğitmen `create/DELETE`, `analytics/admin/events` → **5/5 `403`**. | **GEÇTİ** |
| **SEC-04** | Yatay Yetki & IDOR (Öğrenci → Öğrenci) | `e2e_ogrenci_tr`, `e2e_ogrenci_en`'in sınav/sertifika/sonuç/profiline erişemez → `403/404`. | Atanmamış sınav `61` (`403`), diğer öğrenci sertifikası `2` (`404`), sonuç `1` (`404`), `basvuru-detay/e2e_ogrenci_en` (`403`) → **4/4 engellendi**. | **GEÇTİ** |
| **SEC-05** | Branş İzolasyonu IDOR (Eğitmen TR → Öğrenci EN) | Türkçe eğitmen, İngilizce öğrenciye sınav atama/not verme/kur yükseltme yapamaz → `403`. | `assign-exams` (`403`), `submit-grade` (`403`), `level-up` (`403`) → **3/3 engellendi**. | **GEÇTİ** |
| **SEC-06** | SQL Injection & XSS | `?search=' OR 1=1 --` ve `<script>alert(1)</script>` gönderiminde SQL hatası/500 ve script çalışması olmamalı. | Her iki arama ucu `200 OK` (SQL hatası yok); not kaydı `200 OK`, React JSX otomatik kaçış uyguladığı için tarayıcıda script çalışmadı. | **GEÇTİ** |
| **SEC-07** | Hassas Veri Sızıntısı | API JSON yanıtlarında `password` hash, `SECRET_KEY`, `temporary_password` (listede) ve 500 HTML stack trace dönmemeli. | JSON uçlarında (`me`, `instructor/list`, `bekleyenler`, `admin/events`) **0 sızıntı**; **ancak** `TC-20`'de `DEBUG=True` nedeniyle 500 yanıtı ham Django HTML stack trace döndürdü (bkz. BUG-07). | **KALDI** |

---

### Bölüm 4 — TÜBİTAK 2209-A Olay Günlüğü & Beyaz Kutu Kapsam

| TC_ID | Kategori | Beklenen Sonuç | Gerçekleşen Sonuç | Durum |
| :--- | :--- | :--- | :--- | :---: |
| **TC-22** | Olay Günlüğü (`ExperimentEventLog`) | `GET /api/analytics/admin/events/` çıktısında Admin ve `G1–G6` olaylarının tamamı zaman damgasıyla kayıtlı olmalı. | 52 kayıt doğrulandı; `ADMIN`, `G2`, `G3`, `G4`, `G5`, `G6` (`EXAM_SUBMIT`, `MATERIAL_ACCESS`, `CERTIFICATE_ASSIGN`, `EXAM_ASSIGN`, `WRITING_GRADE`, `LEVEL_EVALUATION_SAVE`, `LEVEL_UP`, tüm Admin aksiyonları) zaman damgalı kayıtlı; **ancak `G1` (öğrenci kaydı) olay günlüğüne yazılmıyor**. | **KISMİ** |
| **TC-23** | 300 sn Sınır & Teknik Kesinti | `299 sn`→başarılı, `300 sn`→başarılı, `301 sn`→`300.0` + `is_success=False` + `TIMEOUT_EXCEEDED`, `is_technical_interruption=True` kaydı. | `299→(299.0, True)`, `300→(300.0, True)`, `301→(300.0, False, 'TIMEOUT_EXCEEDED')`, `tech_int→True` — tamamı `201 Created` ile sunucu kuralına birebir uydu. | **GEÇTİ** |
| **TC-24** | Otomatik Test & Kapsam | `python manage.py test` tüm mevcut testlerden geçer; kuruluysa `coverage` raporu alınır. | **`Ran 76 tests in 169.872s — OK`** (0 hata, 0 başarısızlık). Ortamda `coverage` paketi kurulu olmadığı için satır/dal yüzdesi üretilemedi. | **GEÇTİ** |

---

## 3. Gereksinim–Test Çift Yönlü İzlenebilirlik Matrisi

| Gereksinim / Alan | Açıklama | İlgili Test Senaryoları (`TC_ID`) | Genel Durum |
| :--- | :--- | :--- | :---: |
| **G1** | Aday Öğrenci Kaydı & Belge Yükleme | `TC-01`, `TC-02`, `TC-22` | **KALDI** (`TC-02` doğrulama eksikliği, `G1` log eksikliği) |
| **G2** | Öğrenci Sınav Çözümü & Mükerrer Gönderim Engeli | `TC-19`, `TC-20`, `TC-22`, `TC-23` | **KISMİ** (Statik sınav GEÇTİ, Adaptif sınav `500` KALDI) |
| **G3** | Ders Materyali, Canlı Ders, Notlar & Sertifika Erişimi | `TC-13`, `TC-17`, `TC-18`, `TC-21`, `TC-22` | **GEÇTİ** |
| **G4** | Eğitmen Tarafından Sınav Atama & Branş İzolasyonu | `TC-12`, `TC-14`, `SEC-05`, `TC-22` | **GEÇTİ** |
| **G5** | Eğitmen Yazma Değerlendirmesi & Puan Sınırları | `TC-15`, `SEC-02`, `SEC-05`, `TC-22` | **GEÇTİ** |
| **G6** | Ön Koşullu Kur Yükseltme (`A1→A2`) & Profil Senkronu | `TC-16`, `SEC-02`, `SEC-05`, `TC-22` | **GEÇTİ** |
| **Admin** | Admin Giriş/F5, Sayaç Tutarlılığı, Onay/Red, Eğitmen & Sınav/Duyuru Yönetimi | `TC-04`, `TC-05`, `TC-06`, `TC-07`, `TC-08`, `TC-09`, `TC-10`, `TC-22` | **KISMİ** (`TC-05` sayaç sapması, `TC-06` reddedilen girişi) |
| **OWASP / Güvenlik** | Kimlik Doğrulama, Throttle, RBAC, IDOR, SQLi/XSS, Veri Sızıntısı | `ST-01`, `ST-02`, `TC-02`, `TC-03`, `TC-06`, `TC-11`, `SEC-01..07` | **KISMİ** (`SEC-01..06` GEÇTİ; `TC-02`, `TC-06`, `SEC-07` KALDI) |
| **TÜBİTAK 2209-A & Kalite** | Olay Günlüğü, 300 sn Kuralı, Otomatik Testler, Build | `ST-03`, `ST-04`, `TC-22`, `TC-23`, `TC-24` | **KISMİ** (`TC-23`, `TC-24` GEÇTİ; `ST-04` 500, `G1` log eksik) |

---

## 4. Bulunan Hatalar (Defect Log)

### BUG-01 [KRİTİK] — Adaptif Sınav Cevap Gönderiminde PostgreSQL `HTTP 500` (`TC-20`, `ST-04`)
- **Ekran / API Yolu:** `/sinav/seviye-tespit` → `POST /api/exams/submit-answer/`
- **Tam Hata Mesajı:** `django.db.utils.NotSupportedError: FOR UPDATE cannot be applied to the nullable side of an outer join`
- **Dosya / Satır:** `backend/exams/services/adaptive.py:145-148`
- **Kök Neden:** `StudentExamSession.objects.select_for_update().select_related('exam', 'current_level')` sorgusunda nullable FK alanlarına `LEFT OUTER JOIN` uygulanırken PostgreSQL `FOR UPDATE` kilidini reddetmektedir (`select_for_update(of=('self',))` kullanılmalı).

### BUG-02 [KRİTİK] — Reddedilen (`is_active=False`) Öğrencinin Giriş Yapabilmesi (`TC-06`)
- **Ekran / API Yolu:** `/login` → `POST /api/accounts/login/student/`
- **Tam Hata / Davranış:** Admin tarafından reddedilip `is_active=False` ve `approval_status='REDDEDILDI'` yapılan `e2e_ogrenci_tr`, `POST /api/accounts/login/student/` ucundan **`200 OK`** ile geçerli `access` ve `refresh` JWT token'ı alabilmektedir (aynı kullanıcı `/api/token/` ucunda `401` ile reddedilmektedir).
- **Dosya / Satır:** `backend/accounts/views.py:58-85` (`StudentLoginView.post` içinde `user.is_active` veya `approval_status` engeli uygulanmadan token üretiliyor).

### BUG-03 [YÜKSEK] — Öğrenci Kayıt Ucunda E-posta ve Dosya Doğrulama Eksikliği (`TC-02`)
- **Ekran / API Yolu:** `/` → `POST /api/accounts/register/student/`
- **Tam Hata / Davranış:** Geçersiz e-posta (`abc@`), zararlı dosya uzantısı (`malware.exe`) ve aşırı büyük dosya (`12 MB`) gönderimleri `400 Bad Request` yerine **`201 Created`** ile kabul edilip veritabanına/diske kaydedildi.
- **Dosya / Satır:** `backend/accounts/views.py:98-156` (`StudentRegisterView.post` içinde e-posta format doğrulaması, dosya uzantı beyaz listesi ve boyut limiti kontrolü bulunmuyor).

### BUG-04 [YÜKSEK] — Adaptif Sınavda Şıksız Soru (`id=93`) ve Çift Oturum Oluşturma (`TC-20`)
- **Ekran / API Yolu:** `/sinav/seviye-tespit` → `POST /api/exams/start/`
- **Tam Hata / Davranış:** `exams/start/` ucu şık içermeyen soruyu (`id=93`) döndürdüğünde arayüzde 0 şık ve 0 metin alanı render edilerek `Cevabı Onayla` butonu kalıcı olarak devre dışı kaldı. Ayrıca React StrictMode altında sayfa açılışında `POST /api/exams/start/` iki kez tetiklenerek çift oturum (`session_id: 1, 2`) oluşturdu.
- **Dosya / Satır:** `backend/exams/services/adaptive.py` (soru seçim sorgusu şıksız/yazma sorularını filtrelemiyor) ve `frontend/src/pages/AdaptiveExam.jsx`.

### BUG-05 [ORTA] — AdminDashboard Sayaç Tutarsızlığı (`TC-05`)
- **Ekran / API Yolu:** `/admin-panel` (`GET /api/admin/dashboard-stats/`) vs `/admin-ogrenciler` & `/admin-egitmen-ekle`
- **Tam Hata / Davranış:** `Toplam Öğrenci = 12` gösterilirken `Bekleyen (0) + Onaylı (11) + Reddedilen (0) = 11` çıkmaktadır. Ayrıca `Aktif Eğitmen = 10` gösterilirken `AddInstructor` ekranında yalnızca `3` eğitmen listelenmektedir.
- **Dosya / Satır:** `backend/accounts/selectors.py:163-173` (`admin_dashboard_stats_get` profilsiz `CustomUser` kayıtlarını toplam/aktif sayısına dahil ederken liste uçları profil ilişkisi üzerinden sayım yapmaktadır).

### BUG-06 [ORTA] — Yeni Kayıt Olan Öğrencinin `BEKLIYOR` Yerine Otomatik `ONAYLANDI` Açılması (`TC-06`, `TC-22`)
- **Ekran / API Yolu:** `/` → `POST /api/accounts/register/student/`
- **Tam Hata / Davranış:** Yeni kayıt olan öğrenciler `is_active=True`, `approval_status='ONAYLANDI'` olarak açılmakta ve `ExperimentEventLog` tablosuna `G1` olayı yazılmamaktadır.
- **Dosya / Satır:** `backend/accounts/views.py:124` ve `backend/accounts/views.py:141-142`.

### BUG-07 [ORTA] — `DEBUG=True` Nedeniyle 500 Yanıtında Ham Stack Trace Sızıntısı (`SEC-07`, `ST-01`)
- **Ekran / API Yolu:** `POST /api/exams/submit-answer/` (ve tüm yakalanmayan `500` yanıtları)
- **Tam Hata / Davranış:** Hata durumunda JSON hata mesajı yerine Django'nun tam HTML hata sayfası (Python sürümü, dosya yolları, yerel değişkenler) dönmektedir. Ayrıca `check --deploy` 6 güvenlik uyarısı (`W004, W008, W009, W012, W016, W018`) bildirmektedir.
- **Dosya / Satır:** `backend/tomer_core/settings.py` (`DEBUG`, `SECRET_KEY`, HTTPS/Cookie ayarları).

### BUG-08 [DÜŞÜK / UI] — `/register` Rotasının Boş Sayfa Render Etmesi (`TC-01`)
- **Ekran / API Yolu:** `http://localhost:5173/register`
- **Tam Hata / Davranış:** Kayıt formu yalnızca `/` rotasında tanımlı; `/register` adresine gidildiğinde yönlendirme veya 404 mesajı olmadan boş `<main>` alanı görüntülenmektedir.
- **Dosya / Satır:** `frontend/src/App.jsx:57-62`.

### BUG-09 [DÜŞÜK / UI] — `AddInstructor` TC Kimlik Alanında `maxlength="11"` Sessiz Kırpma (`TC-07`)
- **Ekran / API Yolu:** `/admin-egitmen-ekle`
- **Tam Hata / Davranış:** 11 karakterden uzun kullanıcı adı/TC girildiğinde tarayıcı sessizce 11 karaktere kırpmakta, bu durum benzer önekli girdilerde beklenmeyen mükerrer TC (`400`) hatasına yol açmaktadır. (Gerçek 11 haneli TC kimlik numaraları için beklenen kısıt olmakla birlikte kullanıcıya uyarı/sayaç gösterilmemektedir.)
- **Dosya / Satır:** `frontend/src/pages/admin/AddInstructor.jsx`.

---

## 5. Veritabanında Bırakılan Sentetik `e2e_*` Kayıtları (Onay Bekliyor)

Kural gereği aşağıdaki sentetik kayıtlar silinmemiştir:
- **Kullanıcılar:** `e2e_admin`, `e2e_ogrenci_en` (`id=35`), `e2e_ogrenci_tr` (`id=36`), `e2e_egitmen` (`id=37`), `e2e_egit_tr` (`id=38`), ayrıca `TC-02` negatif testlerinde uygulamanın kabul ettiği `e2e_neg_email`, `e2e_neg_exe`, `e2e_neg_big`.
- **İlişkili Kayıtlar:** Sınav `id=61` (`E2E English A1 Exam`), sorular `id=94, 95`, duyurular `id=5, 6`, materyal/görev (`E2E English Material`, `E2E English Task`), canlı ders `id=3`, sertifika `id=2`, değerlendirme/sınav sonuçları ve `E2E_*` `ExperimentEventLog` kayıtları.
