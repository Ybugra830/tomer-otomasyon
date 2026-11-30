# ADR-003: Tek Öğrenci Profili Kaynağı ve Katı Durum Geçişleri

- **Durum:** Kabul Edildi
- **Tarih:** 2026-11-27

## Bağlam
Mevcut sistemde `api/models.py` içindeki `Aday` / `KursYuzYuze` / `KursCevrimIci` / `SinavYuzYuze` / `SinavCevrimIci` tabloları ile `accounts/models.py` içindeki `StudentProfile` arasında veri tekrarı bulunmaktadır. Ek olarak, `exams/views.py` içinde fallback sınav döndürme (`LevelExam.objects.first()`), yazma puanı olmadan kur yükseltme veya atanmamış/yayında olmayan sınava erişim gibi durum tutarlılığı açıkları mevcuttur.

## Karar
1. **Tek Gerçeklik Kaynağı:** Öğrenci kimlik, başvuru, hedef dil, tahmini seviye, iletişim ve belge bilgileri için tek aktif model `CustomUser` + `StudentProfile` olacaktır (`api/models.py` yalnızca sözlük/lookup tablolarını barındıracak şekilde Faz 3'te sadeleştirilecektir).
2. **Tahmini vs. Kesinleşmiş Seviye:** `StudentProfile.level` (başvuru tahmini seviyesi) ile `exams/level_rules.py` ve `StudentLevelEvaluation` üzerinden doğrulanan **kesinleşmiş kur seviyesi** ayrı tutulur.
3. **Katı Durum Geçişleri:**
   - Öğrenci yalnızca kendisine `StudentExamAssignment` ile atanmış ve `is_published=True` olan sınavı açabilir ve cevaplayabilir (`LevelExam.objects.first()` fallback yasaktır).
   - Tamamlanmış oturum/atamaya (`is_completed=True` veya `status='TAMAMLANDI'`) mükerrer cevap gönderilemez.
   - `writing_score` (yazma değerlendirmesi) kaydedilmeden kur yerleştirme / seviye yükseltme kararı (`StudentLevelEvaluation`) oluşturulamaz.
   - Eğitmen yalnızca kendi dil branşı (`InstructorProfile.department`) kapsamındaki öğrenci ve sınavlarda işlem yapabilir.

## Sonuçlar
- **Artıları:** G1–G6 görev zincirinde veri uyuşmazlığı, yanlış öğrenci–sınav eşleşmesi ve yetkisiz seviye değişikliği sunucu tarafında engellenir.
- **Eksileri:** Eski `api` başvuru uçlarına bağımlı Frontend bileşenleri ve test verileri Faz 3'te kontrollü veri göçü/uyarlaması gerektirir.
