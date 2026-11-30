# SPEC.md — TÖMER Bütünleşik Öğrenci ve Sınav Yönetim Sistemi Ürün Şartnamesi

**Referans Araştırma Önerisi:** TÜBİTAK 2209-A (2026 Yılı 1. Dönem) — *"Dil Öğretim Merkezlerinde Bütünleşik Öğrenci ve Sınav Yönetim Sisteminin Geliştirilmesi ve Kullanılabilirliğinin Değerlendirilmesi"*
**Proje Yürütücüsü:** Zeynel Demirdağ | **Akademik Danışman:** Arş. Gör. Hande Yüksel

---

## 1. Proje Özeti ve Amaç

Dil öğretim merkezlerinde öğrenci başvurusu, sınav ataması, yazma yanıtının değerlendirilmesi, kur kararı ve ders materyali erişimi farklı rollerin ortak kayıtlar üzerinden yürüttüğü birbirine bağlı işlemlerdir. Bu işlemler ayrı formlar veya çizelgelerde yürütüldüğünde aynı verinin yeniden girilmesi, kayıt eşleştirme hataları ve işlem geçmişini izleme güçlükleri ortaya çıkabilmektedir.

Bu projenin amacı; mevcut React ve Django REST Framework tabanlı TÖMER web prototipini (`accounts`, `api`, `exams`, `education`, `communications`) başlangıç noktası alarak:
- Başvuru–sınav ataması–yazma değerlendirmesi–kur kararı–materyal erişimi zincirini tek veri akışında birleştirmek,
- Sunucu tarafında nesne düzeyi kayıt sahipliği, rol ve dil/branş yetkisi denetimi ile geçersiz durum geçişlerini engelleyen tutarlılık katmanını geliştirmek,
- Zaman damgalı olay günlüğü (*Experiment Event Log*) altyapısını kurarak iki koşullu (`A`: ayrı form/çizelge düzeni, `B`: bütünleşik web otomasyonu) ve sıra etkisi dengelenmiş (`AB` / `BA`) kullanılabilirlik değerlendirmesinde görev süresi, görev başarısı, kayıt hataları ve SUS-TR puanlarını ölçmek,
- Canlı ortamda **100+ eşzamanlı kullanıcıyı** güvenli ve ölçeklenebilir biçimde taşıyabilecek üretim kalitesine ulaşmaktır.

### 1.1. Desteklenen Diller ve CEFR Seviye Kapsamı
- **Desteklenen Diller:** `Türkçe` (`turkce`), `İngilizce` (`ingilizce`), `Almanca` (`almanca`) — kod içinde tek doğruluk kaynağı olarak `InstructorProfile.DEPARTMENT_CHOICES` ve `accounts/language_utils.py` üzerinden kanonikleştirilir (`diger` yalnızca genel/diğer kategori etiketi için tanımlıdır).
- **Desteklenen CEFR Kur Seviyeleri:** `A1`, `A2`, `B1`, `B2`, `C1`, `C2` (`StudentProfile.LEVEL_CHOICES` ve `exams/models.py` içindeki `CEFR_LEVEL_CHOICES`).

---

## 2. Kullanıcı Rolleri ve Yetki Matrisi (RBAC)

Tüm rol ve yetki denetimleri sunucu tarafında (`permissions.py` ve `services.py` katmanlarında) nesne ve branş düzeyinde zorunlu kılınır; ön yüz gizlemeleri güvenlik sınırı kabul edilmez.

| Modül / İşlem Alanı | ADMIN (Yönetici) | INSTRUCTOR (Eğitmen / İdari) | STUDENT (Öğrenci) |
| :--- | :--- | :--- | :--- |
| **Kullanıcı & Başvuru (`accounts`, `api`)** | Eğitmen ekleme, listeleme, pasife alma; öğrenci başvurularını inceleme, onaylama ve reddetme; dönem/branş denetimi. | Yalnızca kendi branş/dil kapsamındaki (`InstructorProfile.department`) öğrenci başvurularını inceleme. | Kayıt olma, profil ve kimlik/indirim belgesi tamamlama (**G1**); yalnızca kendi profilini görüntüleme. |
| **Sınav & Kur Değerlendirme (`exams`)** | Sınav ve soru havuzu yönetimi, yayınlama (`is_published`) ve denetim. | Kendi branş/dil kapsamındaki öğrenciye uygun sınavı atama (**G4**), yazma becerisi yanıtlarını puanlama ve değerlendirme notu işleme (**G5**), kur yerleştirme kararını kaydetme ve geçmişi doğrulama (**G6**). | Yalnızca kendisine atanmış ve yayında olan sınavları açma, çözme ve gönderme (**G2**); kendi sınav sonuçlarını ve kur geçmişini görme. |
| **Materyal, Canlı Ders & Sertifika (`education`)** | Tüm materyal, görev ve sertifika kayıtlarını denetleme. | Kendi branşına ait ders materyali, eğitmen görevi, canlı ders ve sertifika yönetimi. | Kesinleşmiş kur seviyesine ve diline uygun ders materyallerini indirme (**G3**), aktif canlı derslere, kendisine atanan görevlere ve kendi sertifikalarına erişme. |
| **Duyuru & İletişim (`communications`)** | Sistem genelinde duyuru yayınlama ve yönetme. | Kendi branş/öğrenci kapsamına yönelik duyuru ve mesaj yönetimi. | Duyuruları görüntüleme ve ilgili eğitmen/sistem mesajlarına erişme. |

### 2.1. Admin Paneli ve Eğitmen (Hoca) Paneli Sorumluluk Ayrımı
TÜBİTAK 2209-A Şekil 6 mimarisi doğrultusunda kurumsal yönetim ile akademik/branş değerlendirme sorumlulukları kesin biçimde ayrılmıştır:
- **Admin Paneli (`ADMIN`):** Kullanıcı yönetimi (eğitmen oluşturma/listeleme/pasife alma), akademik dönem ve dil/branş denetimi, öğrenci kayıt/başvuru dosyalarının onay-ret incelemesi, genel sınav/soru havuzu yönetimi ve sistem geneli duyuruların yayınlanmasından sorumludur.
- **Eğitmen (Hoca) Paneli (`INSTRUCTOR`):** Yalnızca kendisine tanımlı dil branşı (`turkce`, `ingilizce`, `almanca`) sınırları içinde çalışır; bu branştaki öğrencilere uygun seviye tespit sınavını atar (**G4**), yazma becerisi yanıtlarını puanlayıp değerlendirme notu yazar (**G5**), toplam değerlendirmeye göre kur yerleştirme kararını kaydedip geçmişi doğrular (**G6**) ve branşına ait ders materyali, görev, canlı ders bağlantısı, sertifika ile branş duyurularını yönetir. Başka dil branşındaki öğrencilere veya kurum geneli kullanıcı/dönem ayarlarına erişemez.

---

## 3. Çekirdek Görev Senaryoları (G1–G6) ve Doğru Tamamlanma Ölçütleri

Değerlendirme kapsamında görevler katılımcıların yabancı dil bilgisini ölçen gerçek bir sınav niteliğinde olmayıp, senaryoda hazır verilen örnek yanıtların ve değerlendirme puanlarının ilgili arayüz üzerinden doğru kayda işlenmesini ölçer.

| Rol | Görev Kodu ve Tanımı | Doğru Tamamlanma Ölçütü |
| :--- | :--- | :--- |
| **Öğrenci** | **G1:** Başvuru ve öğrenci kayıt bilgilerini tamamlama | Zorunlu kimlik ve iletişim alanlarının eksiksiz girilmesi, öğrenmek istediği hedef dil ile mevcut (tahmini) seviyenin seçilmesi, doğrulama belgesinin yüklenmesi ve sunucu tarafında `StudentProfile` ile başvuru kaydının otomatik ilişkilendirilmesi. |
| **Öğrenci** | **G2:** Atanmış seviye tespit sınavını bulma ve cevap gönderme | Öğrenciye atanmış doğru seviye tespit sınavı oturumunun açılması ve senaryoda verilen örnek/statik cevabın sisteme kaydedilmesi. |
| **Öğrenci** | **G3:** Ders materyaline ve kesinleşmiş kur sonucuna erişme | Atanan/kesinleşen kura ait hedef ders materyalinin indirilmesi ve profil ekranında kesinleşmiş kur seviyesinin görüntülenmesi. |
| **Eğitmen / İdari** | **G4:** Öğrenci başvurusunu inceleme ve uygun sınavı atama | Başvuru kaydındaki dil ve seviye bilgisine uygun sınavın doğru öğrenci profiline atanması. |
| **Eğitmen / İdari** | **G5:** Öğrencinin yazma becerisi cevabını değerlendirme | Senaryoda verilen örnek yazma puanının ve değerlendirme notunun doğru öğrencinin sınav kaydına işlenmesi. |
| **Eğitmen / İdari** | **G6:** Kur yerleştirme kararını kaydetme ve geçmişi doğrulama | Toplam değerlendirme sonucuna göre yeni kur kararının kaydedilmesi ve önceki işlem geçmişiyle birlikte doğrulanması. |

---

## 4. Sunucu Tarafı Tutarlılık, Sınav, Yazma ve Kur Geçiş Kuralları

1. **Kayıt Sahipliği ve Branş/Dil İzolasyonu:**
   - Hiçbir öğrenci başka bir öğrencinin başvurusuna, profiline, sınav oturumuna, cevabına, sonucuna, materyal notuna veya sertifikasına erişemez (`403 Forbidden` / `404 Not Found`).
   - Hiçbir eğitmen kendi branşı/dili (`InstructorProfile.department`) dışındaki öğrenci kaydına, sınav atamasına, yazma değerlendirmesine, kur kararına veya materyal/sertifika işlemine müdahale edemez.
2. **Zorunlu Alan ve Mükerrer Kayıt Engelleme:**
   - Eksik zorunlu alan içeren başvurular, sınav gönderimleri veya değerlendirme talepleri sunucu tarafında reddedilir (`400 Bad Request`).
   - Aynı kimlik/pasaport numarası (`identity_no` / `tc_pasaport_no`) veya aynı öğrenci–sınav oturumu için mükerrer başvuru ve gönderimler sunucuda engellenir (`400` / `409 Conflict`).
3. **Geçersiz Durum Geçişlerinin Engellenmesi:**
   - Öğrenciye atanmamış (`StudentExamAssignment` kaydı olmayan) veya yayında olmayan (`LevelExam.is_published=False`) bir sınava erişim ve cevap gönderimi sunucuda reddedilir (`403` / `404`).
   - Tamamlanmış sınav oturumuna veya atamasına (`is_completed=True` veya `status='TAMAMLANDI'`) mükerrer cevap gönderilemez (`400` / `409`).
   - Yazma becerisi değerlendirmesi (`writing_score`) eksik olan öğrenci için kur yerleştirme veya seviye yükseltme kararı (`StudentLevelEvaluation`) kaydedilemez.
4. **Tahmini Seviye ve Kesinleşmiş Kur Seviyesi Ayrımı:**
   - Öğrencinin başvuru sırasında beyan ettiği **tahmini seviye** ile sınav ve yazma değerlendirmesi sonucunda eğitmen onayıyla güncellenen **kesinleşmiş kur seviyesi** ayrı veri alanlarında tutulur ve öğrenci profilinde eşzamanlı olarak izlenir.
5. **Nesne Düzeyinde Materyal ve Belge Erişimi:**
   - Ders materyalleri (`CourseMaterial`), ek dosyalar, canlı ders bağlantıları ve sertifikalar (`StudentCertificate`) öğrencinin ilgili dil, kesinleşmiş kur seviyesi ve sahiplik kurallarına göre sunucuda filtrelenir ve doğrulanır.

---

## 5. Zaman Damgalı Ölçüm ve Olay Günlüğü Gereksinimi (*Experiment Event Log*)

Kullanıcı değerlendirmeleri ve teknik doğrulama sırasında her kritik işlem adımı sunucu tarafında zaman damgalı olarak veritabanına kaydedilir:

- **Zorunlu Kayıt Alanları:**
  - `participant_code`: Anonimleştirilmiş takma katılımcı kodu (örn. `P001`)
  - `task_code`: Görev kodu (`G1`, `G2`, `G3`, `G4`, `G5`, `G6`)
  - `condition`: Karşılaştırma koşulu (`A`: Ayrı form/çizelge düzeni | `B`: Bütünleşik web otomasyonu)
  - `task_set`: Eşdeğer sentetik görev seti (`Set 1` | `Set 2`)
  - `action_type`: Gerçekleştirilen sistem adımı / işlem türü
  - `started_at`: Görev/işlem başlangıç zaman damgası
  - `finished_at`: Görev/işlem bitiş zaman damgası
  - `is_success`: Doğru çıktı üretilip üretilmediği (`Boolean`)
  - `error_type`: Oluşan hata sınıfı (doğrulama hatası, yetki hatası, geçersiz durum geçişi vb.)
- **300 Saniye Görev Sınırı ve Teknik Kesinti Ayrımı:**
  - Öğrenci görevlerinde kişi bazlı **300 saniye** üst sınır uygulanmış ortalama tamamlanma süresi hesaplanır: süresi içinde doğru tamamlanan görevde gerçek süre, yanlış tamamlanan, bırakılan veya 300 saniyeyi aşan görevde 300 saniye ceza değeri kullanılır ve görev başarısız kaydedilir.
  - Oturum sırasında yaşanan teknik kesintiler (sistem/ağ kesintisi) kullanıcı hatasından ayrı işaretlenebilir ve analiz veri setinde ayrıştırılır; veri sürümü, test ortamı ve sentetik kayıt ayrımı korunur.

---

## 6. Doğrulama Hedefleri ve Kapsam Dışı Maddeler

### 6.1. Teknik Doğrulama ve Değerlendirme Hedefleri
- **Otomatik Test Hedefi:** Kullanıcı oturumlarına geçilmeden önce en az **30 işlevsel süreç tutarlılığı senaryosu** ve **20 olumsuz yetkilendirme senaryosu** (toplam **50 senaryo**) sunucu tarafında otomatik testlerle doğrulanacak ve kritik hata kalmadığı teyit edilecektir.
- **Kullanıcı Değerlendirmesi (Tasarım Bağlamı):** 5 kişilik ayrı pilot uygulamanın ardından etik/kurumsal izinler kapsamında 30 gönüllü öğrenci (`15 AB` / `15 BA` dengeli sıra) ve 6 eğitmen/idari kullanıcı ile görev süresi, görev başarısı, kayıt hataları ve SUS-TR verileri toplanacaktır.

### 6.2. Kapsam Dışı Maddeler
- **Gerçek Kişisel Veri Yasağı:** Deney, pilot ve test ortamlarında gerçek kimlik, pasaport, adres veya gerçek öğrenci not verisi kesinlikle kullanılmaz; yalnızca aynı iş kurallarını karşılayan sentetik kayıtlar ve takma katılımcı kodları kullanılır. Gerekli etik ve kurumsal izinler tamamlanmadan katılımcı verisi toplanmaz.
- **Psikometrik Geçerlik ve Dil Başarısı:** Sınavların psikometrik dil geçerliği veya öğrencinin yabancı dil öğrenme başarısı ölçülmez; odak noktası kayıt–sınav–kur iş akışı tutarlılığı, görev süresi, hata oranı ve algılanan kullanılabilirliktir.
- **Sesli Düşünme Protokolü:** Zaman ölçümünü etkilememek için görev yürütümü sırasında sesli düşünme (*think-aloud*) uygulanmaz; nitel değerlendirme oturum sonrası görüşmeyle alınır.
- **Aşırı Altyapı Karmaşıklığı:** Mikroservis mimarisi veya ayrı mesaj broker kümesi gibi Faz 1–4 dışı yaklaşımlar kapsam dışıdır.
- **Ön Çalışma Ayrımı:** Başvuru öncesinde mevcut olan React/Django prototip modülleri sıfırdan TÜBİTAK çıktısı olarak sunulmaz; yeni geliştirme kapsamı nesne düzeyi yetki, tutarlılık/iş akışı kuralları, sürümlenmiş olay günlüğü ve 50 doğrulama senaryosudur.
