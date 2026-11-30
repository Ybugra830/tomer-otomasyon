# TÖMER Otomasyon — Proje Anayasası

## 1. Doküman Haritası
- İş kuralları, roller, G1–G6 görevleri ve kapsam dışı maddeler için kök dizindeki `SPEC.md` dosyasını oku.
- Teknik mimari, modül sınırları ve aktif fazlar için varsa `ARCHITECTURE.md`, `ROADMAP.md` ve `specs/` altındaki dosyaları oku.

## 2. Varsayım Yasağı
- `SPEC.md` içinde belirsiz kalan bir iş kuralı varsa tahmin yürütme; gerekçeli önerinle kullanıcıya sor.

## 3. Güvenlik ve Mimari Kırmızı Çizgiler
- Hiçbir admin veya eğitmen endpoint'inde `AllowAny` veya kontrolsüz fallback (`LevelExam.objects.first()` vb.) bırakma.
- `SECRET_KEY`, DB şifresi ve ortam ayarlarını asla koda gömme; `.env` üzerinden oku.
- İş mantığını `views.py` içine yığmak yerine `services.py` ve `permissions.py` katmanlarına ayır.
- Bir modül başka bir modülün veritabanı tablosuna doğrudan yazmaz; ilgili modülün servisini kullanır.
- Frontend'de `src/services/api.js` dışında `axios` veya sabit `http://127.0.0.1:8000` / `localhost:8000` adresi kullanma.

## 4. Doğrulama Zorunluluğu
- Her değişiklikten sonra backend testlerini (`python manage.py test`) ve frontend derlemesini (`npm run build`) çalıştırmadan işi tamamlandı sayma.
