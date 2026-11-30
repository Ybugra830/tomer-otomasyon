# ROADMAP.md — Aşamalı Teslimat ve Araştırma Yol Haritası (Faz 1–5)

Her faz, uçtan uca test edilebilir küçük dikey dilimlere (*slices*) ayrılmıştır. Bir dilim ancak otomatik testler ve derleme kontrolleri yeşil geçtikten sonra tamamlanmış sayılır.

---

## Faz 1: Güvenlik, Yetkilendirme ve Ortam İzolasyonu (`specs/01-security-auth.md`)

- **Dilim 1.1 — Ortam Yapılandırması ve JWT Sıkılaştırma:** `settings.py` gizli anahtar/DB/CORS ayarlarının `.env` üzerinden okunması, `backend/.env.example` oluşturulması, DRF varsayılan `IsAuthenticated` + throttle oranları ve `SimpleJWT` token blacklist yapılandırması.
  - *Kabul Kriteri:* `.env` olmadan üretim modunda başlatma başarısız olur; `auth` throttle (`10/min`) ve token refresh/blacklist migration'ı çalışır.
- **Dilim 1.2 — Merkezi RBAC ve Açık Endpoint Kapatma:** `accounts/permissions.py` sınıflarının yazılması; `accounts`, `api` ve `exams` içindeki açık uçların (`InstructorCreateView`, `InstructorListView`, admin başvuru inceleme uçları) korunması, güvensiz `ogrenci_login` ucunun kaldırılması.
  - *Kabul Kriteri:* Girişsiz istekler `401`, öğrenci token'ı ile admin/eğitmen uçları `403`, admin token'ı ile `200/201` döner.
- **Dilim 1.3 — Sınav Erişim & Branş/Yazma Tutarlılığı:** `GetStaticExamQuestionsView` içindeki `LevelExam.objects.first()` fallback'inin kaldırılması, `is_published=True` + `StudentExamAssignment` zorunluluğu ve `InstructorLevelUpStudentView` içinde branş/yazma değerlendirme ön koşulunun uygulanması.
  - *Kabul Kriteri:* Atanmamış/yayında olmayan sınav `403/404` döner; farklı branştaki eğitmen `403` alır; yazma puanı eksik öğrenciye kur yükseltme `400` ile reddedilir.
- **Dilim 1.4 — Frontend Merkezi API ve Rota Koruması:** Sabit `localhost:8000` / `127.0.0.1:8000` adreslerinin temizlenip `src/services/api.js` kullanımına geçilmesi, `ProtectedRoute.jsx` ile `App.jsx` rotalarının sarılması.
  - *Kabul Kriteri:* `npm run build` hatasız tamamlanır; `src/` içinde `api.js` dışında sabit API URL'si kalmaz.

---

## Faz 2: Süreç Bütünleştirme, Eksik İşlevler ve Olay Günlüğü (`ExperimentEventLog`)

- **Dilim 2.1 — G1–G3 Öğrenci Akışlarının Tamamlanması:** Kayıt/başvuru formu ile `StudentProfile` bağlantısı (G1), atanmış sınav çözüm/gönderim akışı (G2) ve kesinleşmiş kur seviyesine göre ders materyali indirme + profil seviye görünümü (G3) uçtan uca bağlanır.
  - *Kabul Kriteri:* Öğrenci yalnızca kendi atanmış sınavını ve kesinleşmiş kur materyalini görür; tahmini ve kesinleşmiş seviye eşzamanlı izlenir.
- **Dilim 2.2 — G4–G6 Eğitmen Akışları ve Eksik Panel İşlevleri:** Branş filtresiyle sınav atama (G4), yazma puanı/notu işleme (G5), kur kararı/geçmiş doğrulama (G6) ile `SystemAnnouncements` ve eğitmen yönetim işlevlerinin tamamlanması.
  - *Kabul Kriteri:* G4→G5→G6 zinciri yalnızca aynı dil branşındaki eğitmen tarafından sırayla işletilebilir.
- **Dilim 2.3 — Zaman Damgalı Olay Günlüğü (`ExperimentEventLog`):** `participant_code`, `task_code` (`G1`–`G6`), `condition` (`A`/`B`), `task_set` (`Set 1`/`Set 2`), `action_type`, `started_at`, `finished_at`, `is_success`, `error_type` ve teknik kesinti işaretleme altyapısının kodlanması.
  - *Kabul Kriteri:* Her G1–G6 işlem adımında zaman damgalı kayıt oluşur; teknik kesinti flag'i kullanıcı hatasından ayrı filtrelenebilir.
- **Dilim 2.4 — A Koşulu (Ayrı Form/Çizelge) Sentetik Ortamı:** B koşuluyla aynı alanları, kuralları ve örnek metin uzunluklarını paylaşan karşılaştırma ortamının hazırlanması.
  - *Kabul Kriteri:* İki koşulda da eşdeğer `Set 1` ve `Set 2` sentetik görev verileri doğrulanır.

---

## Faz 3: Mimari Refaktör, Veri Sadeleştirme ve 50 Otomatik Test Senaryosu

- **Dilim 3.1 — `services.py` ve `permissions.py` Katmanlaştırması:** `exams/views.py`, `education/views.py` ve `communications/views.py` içindeki iş mantığının `services.py` dosyalarına taşınması; modüller arası doğrudan tablo yazımlarının kaldırılması.
  - *Kabul Kriteri:* View katmanı yalnızca HTTP/serializer akışı yürütür; tüm iş kuralları servis birim testleriyle kapsanır.
- **Dilim 3.2 — Veri Modeli Sadeleştirme (`StudentProfile` Tek Gerçeklik Kaynağı):** `api/models.py` içindeki eski parçalı başvuru tablolarına bağımlılıkların `CustomUser` + `StudentProfile` üzerine taşınması ve miras tabloların temizlenmesi.
  - *Kabul Kriteri:* Tüm başvuru ve profil sorguları tek kaynak üzerinden çalışır; migration temiz uygulanır.
- **Dilim 3.3 — 50 Senaryoluk Teknik Doğrulama Paketi:** En az **30 işlevsel tutarlılık senaryosu** + **20 olumsuz yetkilendirme senaryosu** otomatik test paketinin çalıştırılması.
  - *Kabul Kriteri:* `python manage.py test` altında 50 senaryonun tamamı hatasız geçer; kritik hata kalmaz.

---

## Faz 4: Konteynerizasyon, Redis, Private Blob Storage ve Bulut Dağıtımı

- **Dilim 4.1 — Docker ve PostgreSQL/Redis Entegrasyonu:** Backend ve Frontend için `Dockerfile` + `docker-compose.yml` kurulumu; oturum/rate-limit/önbellek için Redis bağlantısı.
  - *Kabul Kriteri:* Tek komutla temiz konteyner ortamı ayağa kalkar ve tüm testler konteyner içinde geçer.
- **Dilim 4.2 — Private Azure Blob Storage Dosya Akışı:** Kimlik, indirim, materyal ve sertifika dosyalarının private Azure Blob Storage'a taşınması ve sunucu yetki kontrolü sonrası imzalı/yetkili indirme sağlanması.
  - *Kabul Kriteri:* Yetkisiz doğrudan URL ile belge/sertifika erişimi engellenir (`403/404`); yetkili kullanıcı dosyayı indirir.
- **Dilim 4.3 — Azure Container Apps Dağıtımı ve 100+ Eşzamanlı Yük Doğrulaması:** Üretim ortamına dağıtım ve eşzamanlı yük testi.
  - *Kabul Kriteri:* 100+ eşzamanlı kullanıcı simülasyonunda hata oranı ve yanıt süreleri kabul sınırları içinde kalır.

---

## Faz 5: Pilot Uygulama, AB/BA Deneyi ve İstatistiksel Raporlama

- **Dilim 5.1 — 5 Kişilik Pilot ve Veri Toplama (30 Öğrenci + 6 Personel):** Etik/kurumsal izinler tamamlandıktan sonra 5 kişilik pilot (ana analize katılmaz), ardından sentetik kayıtlarla 30 gönüllü öğrenci (`15 AB` / `15 BA`) ve 6 eğitmen/idari kullanıcı oturumlarının yürütülmesi ve SUS-TR verilerinin toplanması.
  - *Kabul Kriteri:* Eksiksiz zaman damgalı olay günlüğü, görev başarısı/hata ve SUS-TR veri seti elde edilir (gerçek PII olmadan).
- **Dilim 5.2 — İstatistiksel Analiz, Tekrar Üretim Paketi ve Tasarım Rehberi:** Kişi bazlı 300 sn üst sınır uygulanmış süre farkları ($B - A$), 5.000 tekrarlı bootstrap %95 güven aralığı, eşleştirilmiş t testi ($d_z$) ve tematik hata analizinin raporlanması.
  - *Kabul Kriteri:* Tekrar çalıştırılabilir analiz betikleri, sentetik veri paketi ve TÖMER iş akışı tasarım rehberi teslim edilir.
