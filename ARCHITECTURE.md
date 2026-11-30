# ARCHITECTURE.md — Sistem Mimarisi (Hafif Modüler Monolit)

Bu belge, TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi'nin teknik mimarisini, modül sınırlarını, veri modeli sadeleştirme kararını ve kod–iş terimi eşlemesini tanımlar.

---

## 1. Mimari Yaklaşım ve Sistem Topolojisi

Sistem, 100+ eşzamanlı kullanıcı hedefini düşük operasyonel karmaşıklıkla karşılamak üzere **Hafif Modüler Monolit (Modular Monolith)** olarak tasarlanmıştır.

```text
[React 18 + Vite + Redux Toolkit + Tailwind CSS]
                     │  (Yalnızca src/services/api.js — Axios + Bearer JWT)
                     ▼
[Django REST Framework + SimpleJWT]  (/api/*, /api/accounts/*, /api/exams/*, /api/education/*, /api/communications/*)
  ├── permissions.py  (Rol, Kayıt Sahipliği ve Dil/Branş Yetki Denetimi)
  ├── views.py        (İnce HTTP/Serializer Katmanı)
  └── services.py     (İş Kuralları, Durum Geçişleri ve Olay Günlüğü Çağrıları)
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
[PostgreSQL]        [Faz 4 Altyapı Eklentileri]
(Ana İlişkisel VT)   ├── Redis (Önbellek & DRF Rate Limiting)
                    └── Azure Blob Storage (Private Kimlik/Belge/Sertifika Deposu)
```

### Katman Sorumlulukları
- **Ön Yüz (`frontend/src/`):** React 18, Vite, Redux Toolkit (`store/slices/`) ve Tailwind CSS kullanır. Tüm HTTP çağrıları, access/refresh token yenileme ve oturum yönlendirmesi tek merkez olan `frontend/src/services/api.js` üzerinden yürütülür; diğer servis ve sayfa dosyalarında doğrudan `axios` veya sabit `localhost:8000` / `127.0.0.1:8000` adresi kullanılmaz.
- **API & Yetki Katmanı (`views.py`, `permissions.py`):** View sınıfları/fonksiyonları yalnızca istek doğrulama, serializer çağırma, permission kontrolü ve HTTP yanıtı üretmekle yükümlüdür.
- **Servis Katmanı (`services.py`):** Çok adımlı iş mantığı, atomik veritabanı işlemleri (`transaction.atomic`), durum geçişi doğrulamaları ve modüller arası etkileşim `services.py` içinde tutulur. **Bir modül başka bir modülün veritabanı tablosuna doğrudan yazmaz; hedef modülün servis arayüzünü çağırır.**

---

## 2. Modül Sınırları (`backend/`)

| Modül | Sorumluluk Alanı | Temel Modeller / Bileşenler | Hedef Katman (`permissions.py` / `services.py`) |
| :--- | :--- | :--- | :--- |
| **`accounts`** | Kimlik doğrulama, rol yönetimi (`ADMIN`, `INSTRUCTOR`, `STUDENT`), profil yönetimi ve dil/branş kanonikleştirme. | `CustomUser`, `StudentProfile`, `InstructorProfile`, `language_utils.py` | Merkezi `IsAdminRole`, `IsInstructorRole`, `IsStudentRole`, `IsAdminOrInstructorRole`, branş/dil izolasyon denetimi ve profil kayıt servisleri. |
| **`api`** | Başvuru sözlük/lookup verileri ve admin başvuru inceleme akışı. | `Uyruk`, `Dil`, `Seviye`, `SinavTuru`, `IndirimTuru`, `Sube` *(eski başvuru tabloları sadeleştirilir; bkz. Bölüm 3)* | Lookup uçları (`AllowAny`), admin onay/ret ve istatistik servisleri (`IsAdminRole`). |
| **`exams`** | Sınav/soru havuzu, sınav ataması, sınav oturumu, statik/yazma cevapları, yazma puanlama ve kur değerlendirme kararları. | `LevelExam`, `Question`, `StudentExamAssignment`, `StudentExamSession`, `StudentAnswer`, `StudentWritingSubmission`, `StudentLevelEvaluation`, `level_rules.py` | Atama doğrulama, yayın durumu (`is_published`), tamamlanmış oturum kilidi, yazma notu ön koşulu ve kur geçiş servisleri. |
| **`education`** | Ders materyalleri, öğrenci notları, eğitmen görevleri, canlı ders bağlantıları ve PDF sertifikalar. | `MaterialCategory`, `CourseMaterial`, `StudentNote`, `InstructorTask`, `StudentCertificate`, `LiveClass` | Dil, kesinleşmiş kur seviyesi ve öğrenci sahipliğine dayalı nesne düzeyi erişim kontrolü. |
| **`communications`** | Sistem geneli ve branş bazlı duyurular ile mesajlaşma. | `Announcement` | Rol ve branş kapsamına göre duyuru yayınlama ve görüntüleme denetimi. |
| **Olay Günlüğü Katmanı (Faz 2)** | G1–G6 deney görevleri ve kritik akışlar için zaman damgalı ölçüm kaydı. | `ExperimentEventLog` *(eklenecek)* | `participant_code`, `task_code`, `condition`, `task_set`, `action_type`, `started_at`, `finished_at`, `is_success`, `error_type` alanlarını yalnızca kendi servisi üzerinden yazar; teknik kesintiyi kullanıcı hatasından ayırır. |

---

## 3. Veri Modeli Sadeleştirme Kararı

Mevcut prototipte `backend/api/models.py` içinde `Aday`, `BaseBasvuru`, `KursYuzYuze`, `KursCevrimIci`, `SinavYuzYuze` ve `SinavCevrimIci` tabloları ile `backend/accounts/models.py` içindeki `CustomUser` + `StudentProfile` yapısı paralel şekilde yer almaktadır. Bu durum aynı öğrenci başvuru verisinin birden fazla tabloda tekrarlanmasına ve profil–başvuru senkronizasyon riskine yol açmaktadır.

- **Karar:** Aktif öğrenci kimlik, başvuru, hedef dil, tahmini seviye, iletişim ve belge kayıtları için **tek gerçeklik kaynağı (Single Source of Truth)** `CustomUser` + `StudentProfile` yapısıdır.
- **Uygulama Kuralı:** `api/models.py` içindeki `Dil`, `Seviye`, `Sube`, `IndirimTuru`, `SinavTuru` ve `Uyruk` sözlük modelleri korunur; ancak yeni başvuru ve kayıt akışları `StudentProfile` üzerinden yürütülür ve eski parçalı `Aday` / `Kurs*` / `Sinav*` tabloları Faz 3 kapsamında sadeleştirilerek kullanımdan kaldırılır (bkz. [ADR-003](file:///c:/Users/YB%20erbay/Desktop/TOMER__app/docs/adr/003-single-student-profile-and-strict-state-transitions.md)).

---

## 4. Türkçe İş Terimi ↔ İngilizce Kod Adı Sözlüğü

| Türkçe İş Terimi (SPEC / Öneri) | Kod / Veri Modeli Karşılığı | Konum |
| :--- | :--- | :--- |
| Yönetici / Admin | `ADMIN` (`IsAdminRole`) | `accounts/models.py`, `accounts/permissions.py` |
| Eğitmen / Akademisyen / Hoca | `INSTRUCTOR` (`InstructorProfile`, `IsInstructorRole`) | `accounts/models.py`, `accounts/permissions.py` |
| Öğrenci | `STUDENT` (`StudentProfile`, `IsStudentRole`) | `accounts/models.py`, `accounts/permissions.py` |
| Dil Branşı / Bölüm | `department` (`turkce`, `ingilizce`, `almanca`, `diger`) | `accounts/models.py`, `accounts/language_utils.py` |
| Tahmini Seviye (Başvuru) | `StudentProfile.level` / `estimated_level` | `accounts/models.py`, `exams/level_rules.py` |
| Kesinleşmiş Kur Seviyesi | `confirmed_level` / `StudentLevelEvaluation.assigned_new_level` | `exams/level_rules.py`, `exams/models.py` |
| Seviye Tespit Sınavı | `LevelExam` (`exam_type='PLACEMENT'`) | `exams/models.py` |
| Sınav Ataması | `StudentExamAssignment` (`status`: `BEKLIYOR`, `BASLATILDI`, `TAMAMLANDI`, `BASARISIZ`) | `exams/models.py` |
| Yazma Becerisi Yanıtı ve Puanı | `StudentWritingSubmission` (`user_text`, `score`) / `writing_score` | `exams/models.py` |
| Kur Yerleştirme Kararı | `StudentLevelEvaluation` (`evaluated_level`, `average_score`, `is_passed`, `assigned_new_level`) | `exams/models.py` |
| Ders Materyali | `CourseMaterial`, `MaterialCategory` | `education/models.py` |
| Öğrenci Sertifikası | `StudentCertificate` | `education/models.py` |
| Deney Olay Günlüğü | `ExperimentEventLog` *(Faz 2)* | Olay günlüğü modülü/servisi |

---

## 5. Mimari Kapsam Dışı Bırakılanlar

- **Mikroservis ve Dağıtık Mesaj Kuyruğu:** Ayrı servislere bölme, Kafka/RabbitMQ gibi ayrı mesaj broker kümeleri veya servis ağı (*service mesh*) bu proje ölçeği için kapsam dışıdır.
- **Gerçek Kişisel Veri Saklama (Deney Ortamı):** Test ve kullanıcı deneylerinde gerçek kimlik/pasaport/not verileri tutulmaz; yalnızca sentetik kayıtlar ve takma katılımcı kodları (`P001` vb.) kullanılır.
- **Üçüncü Taraf Öğrenme Analitiği / Psikometrik Motor:** Uyarlanabilir IRT motoru veya dil öğrenme başarısı ölçümü kapsam dışıdır; `LevelExam` statik/atanmış sınav akışı esas alınır.
