# Azure for Students Üretim Dağıtım Rehberi (Faz 4)

Bu rehber, **TÖMER Uygulaması**nın **Azure for Students** (\$100 öğrenci kredisi) ortamına sıfırdan ve bütçe dostu şekilde deploy edilmesi için adım adım kurulum adımlarını içerir.

## Hedef Mimari Özeti

| Bileşen | Azure Servisi | Katman / Boyut | Not |
|---|---|---|---|
| Backend (Django + Gunicorn + WhiteNoise) | Azure App Service (Linux, Container) | **Basic B1** (1 vCore, 1.75 GB RAM) | `3 worker × 4 thread = maks. 12` eşzamanlı DB bağlantısı |
| Veritabanı | Azure Database for PostgreSQL Flexible Server | **Burstable B1ms** | Maks. 35 kullanıcı bağlantısı, `DB_SSLMODE=require` |
| Medya Dosyaları (Ses, Kimlik, İndirim) | Azure Blob Storage | **Standard LRS** | `USE_AZURE_STORAGE=True` ile aktifleşir |
| Frontend (React + Vite SPA) | Azure Static Web Apps | **Free** | `staticwebapp.config.json` ile SPA yönlendirmesi |
| Konteyner Kayıt Defteri | GitHub Container Registry (GHCR) | **Ücretsiz** | Ücretli ACR yerine GHCR kullanılır |

---

## Adım 1 — Resource Group Oluşturma

1. [Azure Portal](https://portal.azure.com) üzerinde **Resource groups → Create** seçin.
2. Subscription olarak **Azure for Students** seçin.
3. **Resource group:** `rg-tomer-prod`
4. **Region:** Türkiye'ye yakın ve öğrenci kotasına uygun bir bölge seçin (ör. `Sweden Central`, `Poland Central`, `West Europe` veya `North Europe`). Tüm kaynakları aynı bölgede oluşturun.

---

## Adım 2 — Azure Database for PostgreSQL Flexible Server (B1ms)

1. **Azure Database for PostgreSQL → Create → Flexible server** seçin.
2. **Resource group:** `rg-tomer-prod`, **Server name:** `tomer-pg-prod` (benzersiz olmalı).
3. **PostgreSQL version:** `16`
4. **Workload type:** Development → **Compute + storage → Burstable → Standard_B1ms (1 vCore, 2 GiB RAM)**, Storage `32 GiB`.
5. **Admin username** ve güçlü bir **Password** belirleyin.
6. **Networking:**
   - **Public access** seçin ve **"Allow public access from any Azure service within Azure to this server"** kutusunu işaretleyin.
7. Oluşturma bitince **Databases → Add** ile `tomer_db` veritabanını oluşturun.
8. **Bağlantı Bütçesi:** B1ms en fazla ~35 kullanıcı bağlantısı destekler. `backend/entrypoint.sh` içindeki Gunicorn `--workers 3 --threads 4` ve `settings.py` içindeki `CONN_MAX_AGE=60` / `CONN_HEALTH_CHECKS=True` ayarları toplamda en fazla `12` bağlantı kullanarak sınırı aşmaz.

---

## Adım 3 — Azure Blob Storage (Medya & Ses Dosyaları)

1. **Storage accounts → Create** seçin.
2. **Storage account name:** `tomerstorageprod` (küçük harf, benzersiz).
3. **Performance:** Standard, **Redundancy:** LRS.
4. Oluşturma bitince **Data storage → Containers → + Container** ile `media` adında bir container oluşturun.
5. **Security + networking → Access keys** bölümünden `Storage account name` ve `Key 1` değerlerini not alın.

---

## Adım 4 — Azure App Service (Linux B1 Container)

1. **App Services → Create → Web App** seçin.
2. **Publish:** `Container`, **Operating System:** `Linux`, **Region:** diğer kaynaklarla aynı.
3. **Pricing plan:** **Basic B1**.
4. **Container** sekmesinde geçici olarak bir imaj seçebilir veya ilk GHCR push sonrası **Deployment Center** üzerinden `ghcr.io/<github-kullanici>/<repo>/backend:latest` olarak ayarlayabilirsiniz.
5. **Settings → Environment variables (App settings)** sekmesine aşağıdaki değişkenleri ekleyin:

| Değişken | Örnek Değer |
|---|---|
| `WEBSITES_PORT` | `8000` |
| `SECRET_KEY` | *(En az 50 karakterlik rastgele üretim anahtarı)* |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `tomer-api-prod.azurewebsites.net` |
| `CSRF_TRUSTED_ORIGINS` | `https://tomer-api-prod.azurewebsites.net,https://<swa-domain>.azurestaticapps.net` |
| `CORS_ALLOWED_ORIGINS` | `https://<swa-domain>.azurestaticapps.net` |
| `SECURE_SSL_REDIRECT` | `True` |
| `SECURE_HSTS_SECONDS` | `31536000` |
| `DB_NAME` | `tomer_db` |
| `DB_USER` | `<pg-admin-user>` |
| `DB_PASSWORD` | `<pg-admin-password>` |
| `DB_HOST` | `tomer-pg-prod.postgres.database.azure.com` |
| `DB_PORT` | `5432` |
| `DB_SSLMODE` | `require` |
| `DB_CONN_MAX_AGE` | `60` |
| `USE_AZURE_STORAGE` | `True` |
| `AZURE_ACCOUNT_NAME` | `tomerstorageprod` |
| `AZURE_ACCOUNT_KEY` | `<storage-key-1>` |
| `AZURE_CONTAINER` | `media` |

6. **Monitoring → Health check:**
   - **Enable** seçin ve **Path** alanına `/api/health/` yazın.
7. **Overview → Download publish profile** ile `.PublishSettings` dosyasını indirin (GitHub Secret için kullanılacak).

---

## Adım 5 — Azure Static Web Apps (Frontend)

1. **Static Web Apps → Create** seçin.
2. **Plan type:** `Free`.
3. **Deployment details:** **Other** (kendi GitHub Actions workflow'umuz olan `.github/workflows/deploy-azure.yml` kullanılacak).
4. Oluşturma bitince **Overview → Manage deployment token** üzerinden deployment token'ı kopyalayın.
5. Static Web App URL'sini (`https://<ad>.azurestaticapps.net`) App Service'teki `CORS_ALLOWED_ORIGINS` ve `CSRF_TRUSTED_ORIGINS` değişkenlerine ekleyin.

---

## Adım 6 — GitHub Secrets & Variables Tanımlama

GitHub deposunda **Settings → Secrets and variables → Actions** bölümüne gidin:

### Repository Secrets
- `AZURE_WEBAPP_NAME`: App Service adı (ör. `tomer-api-prod`)
- `AZURE_WEBAPP_PUBLISH_PROFILE`: İndirdiğiniz `.PublishSettings` dosyasının tam XML içeriği
- `AZURE_STATIC_WEB_APPS_API_TOKEN`: Static Web Apps deployment token'ı

### Repository Variables
- `VITE_API_BASE_URL`: `https://tomer-api-prod.azurewebsites.net/api/`
- `AZURE_DEPLOY_ENABLED`: Otomatik `main` push dağıtımını açmak istediğinizde `true` yapın (öncesinde yalnızca **Actions → Deploy to Azure → Run workflow** ile manuel tetiklenebilir).

> **Not (GHCR Paket Erişimi):** Repo gizli (private) ise App Service'in GHCR imajını çekebilmesi için GitHub Packages ayarlarında paketi herkese açık yapın veya bir `read:packages` PAT token'ı App Service Container Registry kimlik bilgilerine ekleyin.

---

## Adım 7 — Yerel Docker Doğrulaması ve İlk Deploy Kontrol Listesi

Yerelde üretim konteynerini doğrulamak için kök dizinde:

```bash
docker compose up --build
```

Ardından tarayıcı veya `curl` ile sağlık ucunu doğrulayın:

```bash
curl http://localhost:8000/api/health/
# Beklenen yanıt: {"status":"ok","database":"ok"}
```

### Canlı Ortam Kontrol Listesi
- [ ] `https://<backend>.azurewebsites.net/api/health/` → `200 OK` ve `{"status": "ok", "database": "ok"}`
- [ ] `https://<backend>.azurewebsites.net/admin/` statik CSS/JS dosyaları WhiteNoise üzerinden sorunsuz yükleniyor
- [ ] `https://<frontend>.azurestaticapps.net` üzerinde doğrudan alt rotalara (ör. `/login`, `/admin-login`) gidildiğinde `404` yerine SPA açılıyor
- [ ] Dinleme sorusu oluşturma ve silme işlemlerinde ses dosyası Azure Blob Storage'a yükleniyor ve soru silindiğinde temizleniyor
- [ ] İlk süper kullanıcı oluşturuldu (`App Service → SSH` üzerinden `python manage.py createsuperuser`)
