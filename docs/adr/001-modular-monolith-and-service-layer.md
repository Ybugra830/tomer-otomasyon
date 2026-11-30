# ADR-001: Hafif Modüler Monolit ve Servis Katmanı

- **Durum:** Kabul Edildi
- **Tarih:** 2026-11-27

## Bağlam
Mevcut prototipte iş mantığı büyük ölçüde Django `views.py` dosyaları içinde yer almakta ve modüller arası işlemler doğrudan model sorgularıyla yürütülmektedir. Araştırma ve ürün kapsamında 100+ eşzamanlı kullanıcıyı taşıyabilecek, test edilebilir (50 senaryo) ve bakımı kolay bir yapıya ihtiyaç vardır; ancak ekip ölçeği ve 12 aylık proje takvimi mikroservis işletim yükünü haklı çıkarmamaktadır.

## Karar
1. Sistem **Hafif Modüler Monolit** olarak Django/DRF üzerinde tutulacaktır (`accounts`, `api`, `exams`, `education`, `communications` ve Faz 2 olay günlüğü katmanı).
2. Her modülde HTTP/serialization sorumluluğu `views.py` ve `serializers.py` içinde, yetkilendirme `permissions.py` içinde, iş kuralları ve atomik veri geçişleri ise `services.py` içinde ayrıştırılacaktır.
3. **Sınır Kuralı:** Bir modül başka bir modülün veritabanı tablosuna doğrudan yazamaz; yalnızca hedef modülün `services.py` arayüzünü kullanır.

## Sonuçlar
- **Artıları:** Dağıtık işlem (*distributed transaction*) karmaşıklığı olmadan atomik `transaction.atomic` tutarlılığı, hızlı birim/entegrasyon testi ve net modül sınırları sağlanır.
- **Eksileri:** Fiziksel bağımsız ölçekleme yerine dikey/yatay konteyner replikasyonu uygulanır; disiplin korunmazsa modüller arası sıkı bağ oluşabilir (kod inceleme ve `project-rules.md` ile engellenir).
