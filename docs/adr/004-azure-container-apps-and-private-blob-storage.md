# ADR-004: Azure Container Apps, Redis ve Private Azure Blob Storage

- **Durum:** Kabul Edildi (Faz 4 Hedef Mimarisi)
- **Tarih:** 2026-11-27

## Bağlam
Sistem canlıda **100+ eşzamanlı kullanıcıyı** güvenli şekilde taşımalı ve öğrencilerin kimlik/pasaport belgeleri (`kimlik_dosyalari/`), indirim belgeleri (`indirim_belgeleri/`), ders materyalleri (`materials/`) ile PDF sertifikalarını (`certificates/`) korumalı biçimde sunmalıdır. Yerel `MEDIA_ROOT` dosya sistemi yatay ölçeklenmeye ve erişim kısıtlı dosya sunumuna uygun değildir.

## Karar
1. **Barındırma:** Backend (Django + Gunicorn/Uvicorn) ve Frontend (statik Nginx/Vite build) Dockerize edilerek **Azure Container Apps** üzerinde çalıştırılacaktır.
2. **Veritabanı ve Önbellek:** Ana veritabanı olarak yönetilen **PostgreSQL**, oturum/rate-limit ve sık erişilen sözlük/liste sorguları için **Redis** kullanılacaktır.
3. **Private Dosya Depolama:** Tüm kullanıcı belgeleri ve sertifikalar halka açık olmayan (**Private**) **Azure Blob Storage** kapsayıcılarında tutulacak; indirme ve görüntüleme yalnızca sunucunun rol/sahiplik kontrolü sonrasında ürettiği kısa ömürlü imzalı erişim (SAS) veya yetkili proxy akışıyla sağlanacaktır.

## Sonuçlar
- **Artıları:** Konteyner replikaları arasında paylaşılan dosya durumu sorunu ortadan kalkar, hassas kimlik ve sertifika dosyalarının doğrudan URL ile sızması engellenir ve 100+ eşzamanlı kullanıcı altında öngörülebilir ölçeklenme elde edilir.
- **Eksileri:** Yerel geliştirme ortamında dosya saklama soyutlamasının (`django-storages` veya servis sarmalayıcısı) Faz 4'te yapılandırılması gerekir.
