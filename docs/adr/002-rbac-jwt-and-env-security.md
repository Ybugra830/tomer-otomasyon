# ADR-002: RBAC, SimpleJWT Sıkılaştırması ve Ortam Güvenliği

- **Durum:** Kabul Edildi
- **Tarih:** 2026-11-27

## Bağlam
Ön çalışma prototipinde `backend/tomer_core/settings.py` içinde sabit `SECRET_KEY`, sabit PostgreSQL şifresi, `CORS_ALLOW_ALL_ORIGINS = True`, 1 günlük access token ömrü ve bazı kritik admin/eğitmen uçlarında `AllowAny` veya kontrolsüz yetki tanımları bulunmaktadır. Ayrıca Frontend tarafında bazı bileşenler `src/services/api.js` dışında doğrudan `localhost:8000` / `127.0.0.1:8000` adresine istek atmaktadır.

## Karar
1. **Ortam İzolasyonu:** `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_*` ve `CORS_ALLOWED_ORIGINS` değerleri `.env` dosyasından okunacak; koda asla gömülmeyecektir (`backend/.env.example` şablonu sunulur).
2. **JWT ve Rate Limiting:** `SimpleJWT` ayarlarında `ACCESS_TOKEN_LIFETIME = 30 dakika`, `ROTATE_REFRESH_TOKENS = True` ve `BLACKLIST_AFTER_ROTATION = True` uygulanacak; DRF varsayılan izni `IsAuthenticated` yapılıp `AnonRateThrottle`, `UserRateThrottle` ve `ScopedRateThrottle` (`auth: '10/min'`) etkinleştirilecektir.
3. **Merkezi RBAC:** `accounts/permissions.py` içinde `IsAdminRole`, `IsInstructorRole`, `IsStudentRole` ve `IsAdminOrInstructorRole` tanımlanacak; admin ve eğitmen uçlarında `AllowAny` kesinlikle yasaklanacaktır.
4. **Tek API İstemcisi:** Frontend'deki tüm API çağrıları `frontend/src/services/api.js` ve `VITE_API_BASE_URL` üzerinden yürütülecektir.

## Sonuçlar
- **Artıları:** Yetkisiz erişim, token sızıntısı ve kaba kuvvet saldırı yüzeyi kapanır; üretim ve geliştirme ortamları temiz ayrılır.
- **Eksileri:** Kısa ömürlü access token nedeniyle Frontend refresh akışının ve `ProtectedRoute` yönlendirmelerinin eksiksiz test edilmesi gerekir.
