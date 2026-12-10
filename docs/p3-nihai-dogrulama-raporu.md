# TÖMER Otomasyon — P3 Nihai Doğrulama, Veri Hazırlığı ve Uçtan Uca (E2E) Test Raporu

**Test Tarihi:** 09.12.2026  
**Test Ortamı:** Gerçek PostgreSQL (`tomer_db`) + Django (`http://127.0.0.1:8000`) + Vite/React (`http://localhost:5173`) + Canlı Chromium Tarayıcı + Canlı HTTP İstemcisi  
**Kapsam & Kod Politikası:** P0, P1 ve P2 kapsamında yapılan tüm geliştirme ve güvenlik düzenlemeleri uygulama kodunda (`backend/`, `frontend/`) hiçbir değişiklik yapılmadan uçtan uca test edilmiştir. Tespit edilen tüm hata, eksik ve nüanslar gizlenmeden aşağıda raporlanmış ve gereken kod değişiklikleri Bölüm 5'te ayrıca listelenmiştir.  
**Hesap Koruma Garantisi:** Mevcut Süper Admin (`tomer`) ve 3 eğitmene (`Zeynep Kaya`, `Mert Demir`, `Selin Yılmaz`) kesinlikle dokunulmamıştır (şifreleri, profilleri ve ID'leri aynen korunmuştur).

---

## 1. Yönetici Özeti

| Metrik | Sonuç |
| :--- | :--- |
| **Toplam Değerlendirilen Doğrulama Maddesi** | **26** (Canlı API + Canlı Tarayıcı UI) |
| **GEÇTİ** | **21** |
| **KISMİ** | **3** (`ExamPlayer` ağ kopması canlı simülasyonu, `TÜBİTAK 2209-A` sunucu `0.0s` çift kayıt kirliliği, Almanca yerel TTS ses aksanı) |
| **KALDI** | **2** (`Europe/Istanbul` saat formatı — 5 dosyada 14 `.strftime()` UTC dönüyor; Admin paneli `Bugün Çözülen Sınav` sayacı `0` kalıyor) |
| **Ek Tespit Edilen Hata / İyileştirme** | **6 Bulgu** (2 Yüksek, 2 Orta, 2 Düşük/Bilgi) |
| **Django Otomatik Test Paketi (`python manage.py test`)** | **136 / 136 GEÇTİ** (`181.508s`, 0 hata, 0 başarısızlık) |
| **Frontend Üretim Derlemesi (`npm run build`)** | **GEÇTİ** (`vite build`, `5.17s`, 0 hata) |
| **Veritabanı Final Durumu** | **13 Kullanıcı** (`1 Admin + 3 Eğitmen + 9 Yeni Öğrenci`), **75 Yayınlı Sınav**, **216 Özgün Soru**, **54 Konuşmalı `.wav`** |

---

## 2. Veri Hazırlığı Özeti (Soru Havuzu, Dinleme Sesleri ve 9 Yeni Öğrenci)

### 2.1 Korunan Hesaplar (Dokunulmadı)
- `id=6` — **Süper Admin** (`tomer`)
- `id=169` — **Zeynep Kaya** (`10000000101`, `zeynep.kaya@tomer.edu.tr`, `TOMER-TR-01`, Türkçe)
- `id=170` — **Mert Demir** (`10000000102`, `mert.demir@tomer.edu.tr`, `TOMER-EN-01`, İngilizce)
- `id=171` — **Selin Yılmaz** (`10000000103`, `selin.yilmaz@tomer.edu.tr`, `TOMER-DE-01`, Almanca)

### 2.2 Soru Havuzu ve Dinleme Sesleri Zenginleştirme
- **Artık Sınav & Placeholder Temizliği:** Standart dışı `id=233` (`"seviye tespit"`, `ingilizce/a2`, `pass=50`) sınavı, eski `126` placeholder soru ve birbirinin kopyası olan `36` adet `1.9 sn` (`83.832 B`) sentetik `.wav` dosyası temizlendi.
- **Yeni Özgün Soru Havuzu (`216` Soru):** 3 dil (`Türkçe`, `İngilizce`, `Almanca`) × 6 kur (`A1–C2`) için kur başına **4 Gramer + 3 Paragraflı Okuma + 3 Dinleme + 2 Yazma = 12 soru** (`72 TR + 72 EN + 72 DE = 216` benzersiz, seviyeye uygun pedagojik soru) oluşturuldu.
- **Konuşma İçerikli `.wav` Dinleme Kayıtları (`54` Dosya):** `backend/media/listening_audios/` altında her dinleme sorusuna özel, doğru yanıtı diyalog/anons içinde barındıran **54 benzersiz `.wav`** (`8.68–18.49 sn`, 54 farklı dosya boyutu) üretildi:
  - **Türkçe (`18` dosya):** Yerel Windows WinRT `Microsoft Tolga (tr-TR)` ile doğal Türkçe seslendirme.
  - **İngilizce (`18` dosya):** Yerel Windows `Microsoft Zira Desktop (en-US)` ile doğal İngilizce seslendirme.
  - **Almanca (`18` dosya):** Ortamda yerel `de-DE` Windows TTS paketi yüklü olmadığı için `Microsoft Zira Desktop` (`Rate=-2`) ile yavaş ve anlaşılır Almanca metin okuma üretildi *(bkz. BULGU-06)*.
- **Sınav Yayını (`75 / 75` Yayında):** Her dilde **1 adet 20 soruluk `A1 Seviye Tespit (PLACEMENT)`** (`A1–C2` spektrumundan 20 gerçek soru) + **24 adet `A1–C2` 4 beceri sınavı** (`GRAMMAR`, `READING`, `LISTENING`, `WRITING`) olmak üzere toplam **75 sınav** `is_published=True` durumunda doğrulandı.
- **Ders Materyalleri:** A1 → C1 erişim engelini doğrulamak amacıyla her dilde `C1` seviyesinde gerçek PDF ders materyali eklendi (toplam `10` materyal).

### 2.3 Eski Öğrencilerin Hard Delete Temizliği ve 9 Yeni Öğrenci `A1 → C2` Geçişi
- Mevcut `10` eski öğrenci (`id=172..180` ve `id=442`) yeni **`user_hard_delete`** servisiyle veritabanı ve diskten tamamen silindi (eski test koşularından kalan sahipsiz 18 adet `14 B` dosya da temizlendi).
- **9 yeni öğrenci** gerçek `POST /api/accounts/register/student/` ucu üzerinden 11 haneli T.C., harfsiz telefon, `Ogrenci123!` şifresi ve geçerli PDF/PNG kimlik belgeleriyle kaydedilip (`BEKLIYOR`), Admin (`tomer`) tarafından onaylandı (`ONAYLANDI`).
- Her 3 dilde (`Türkçe`, `İngilizce`, `Almanca`) gerçek canlı API uçları üzerinden `A1 Seviye Tespit → A1–C2` kademeli geçişi uygulandı:
  - **C2 Mezun (`3` öğrenci):** `A1 Seviye Tespit` + `A1→A2→B1→B2→C1→C2` (her kurda 4 beceri sınavı + yazma puanlama + kur değerlendirme) tamamlandı (`25` tamamlanan sınav), kişisel eğitmen notu ve **C2 PDF sertifikası** atandı.
  - **B1 Aktif (`3` öğrenci):** `A1 Seviye Tespit` + `A1` ve `A2` kurları geçildi (`9` tamamlanan sınav), `B1` 4 beceri sınavı (`BEKLIYOR`) ve `1` adet bekleyen eğitmen göreviyle bırakıldı.
  - **A1 Başlangıç (`3` öğrenci):** Yalnızca ilgili dilin 20 soruluk `A1 Seviye Tespit Sınavı` atanmış (`BEKLIYOR`, kesin seviye `None`) halde bırakıldı.
- **Final Disk Doğrulaması (DB ile 1-e-1 Eşleşme):** `media/kimlik_dosyalari/`: `9`, `media/certificates/`: `3`, `media/listening_audios/`: `54`, `media/materials/`: `10`, `media/instructor_tasks/`: `3` dosya.

---

## 3. Sunumda Kullanılacak Temiz Giriş Bilgileri Tablosu

### 3.1 Yönetici ve Eğitmenler (Değiştirilmedi)

| Rol | Branş | Ad Soyad | Kullanıcı Adı / T.C. | E-posta | Sicil No | Şifre |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Süper Admin** | Sistem | Süper Admin | `tomer` | — | — | `aanzc2gy` |
| **Eğitmen** | Türkçe | **Zeynep Kaya** | `10000000101` | `zeynep.kaya@tomer.edu.tr` | `TOMER-TR-01` | `Egitmen123!` |
| **Eğitmen** | İngilizce | **Mert Demir** | `10000000102` | `mert.demir@tomer.edu.tr` | `TOMER-EN-01` | `Egitmen123!` |
| **Eğitmen** | Almanca | **Selin Yılmaz** | `10000000103` | `selin.yilmaz@tomer.edu.tr` | `TOMER-DE-01` | `Egitmen123!` |

### 3.2 Yeni 9 Öğrenci (`Ogrenci123!`)

| # | Dil | Hedef Profil | Ad Soyad | T.C. Kimlik No (Giriş) | E-posta | Telefon | Şifre | Seviye (Kesin) | Durum Özeti |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :-: | :--- |
| 1 | **Türkçe** | C2 Mezun | **Kaan Karaca** | `30000000101` | `kaan.karaca@ogrenci.tomer.edu.tr` | `+905311000101` | `Ogrenci123!` | `C2` (`C2`) | 25 tamamlanan sınav, kişisel not, C2 PDF sertifikası |
| 2 | **Türkçe** | B1 Aktif | **Melis Özdemir** | `30000000102` | `melis.ozdemir@ogrenci.tomer.edu.tr` | `+905311000102` | `Ogrenci123!` | `B1` (`B1`) | 9 tamamlanan sınav, 4 aktif B1 sınavı, 1 bekleyen görev |
| 3 | **Türkçe** | A1 Başlangıç | **Yusuf Aktaş** | `30000000103` | `yusuf.aktas@ogrenci.tomer.edu.tr` | `+905311000103` | `Ogrenci123!` | `A1` (`-`) | Yalnızca A1 Seviye Tespit (20 soru) atanmış |
| 4 | **İngilizce** | C2 Mezun | **Selinay Güneş** | `30000000201` | `selinay.gunes@ogrenci.tomer.edu.tr` | `+905311000201` | `Ogrenci123!` | `C2` (`C2`) | 25 tamamlanan sınav, kişisel not, C2 PDF sertifikası |
| 5 | **İngilizce** | B1 Aktif | **Burak Yalçın** | `30000000202` | `burak.yalcin@ogrenci.tomer.edu.tr` | `+905311000202` | `Ogrenci123!` | `B1` (`B1`) | 9 tamamlanan sınav, 4 aktif B1 sınavı, 1 bekleyen görev |
| 6 | **İngilizce** | A1 Başlangıç | **Ecrin Polat** | `30000000203` | `ecrin.polat@ogrenci.tomer.edu.tr` | `+905311000203` | `Ogrenci123!` | `A1` (`-`) | Yalnızca A1 Seviye Tespit (20 soru) atanmış |
| 7 | **Almanca** | C2 Mezun | **Caner Tekin** | `30000000301` | `caner.tekin@ogrenci.tomer.edu.tr` | `+905311000301` | `Ogrenci123!` | `C2` (`C2`) | 25 tamamlanan sınav, kişisel not, C2 PDF sertifikası |
| 8 | **Almanca** | B1 Aktif | **İrem Doğan** | `30000000302` | `irem.dogan@ogrenci.tomer.edu.tr` | `+905311000302` | `Ogrenci123!` | `B1` (`B1`) | 9 tamamlanan sınav, 4 aktif B1 sınavı, 1 bekleyen görev |
| 9 | **Almanca** | A1 Başlangıç | **Mertcan Şen** | `30000000303` | `mertcan.sen@ogrenci.tomer.edu.tr` | `+905311000303` | `Ogrenci123!` | `A1` (`-`) | Yalnızca A1 Seviye Tespit (20 soru) atanmış |

---

## 4. P0 + P1 + P2 Detaylı Uçtan Uca Test Matrisi

### 4.1 Kayıt & Doğrulama

| ID | Test Maddesi | Yöntem | Gerçekleşen Sonuç & Kanıt | Durum |
| :--- | :--- | :--- | :--- | :-: |
| **T-01** | 11 hane T.C. & harfsiz telefon doğrulaması | UI (`/register`) + API | UI'da `1234567890` → `10/11` uyarısı, `0532ABC1234` → harfler elendi + 10–15 hane uyarısı. API'de 7/7 geçersiz istek (10 hane T.C., harfli T.C., harfli tel, zayıf şifreler, `.exe`) **`400 Bad Request`** döndü. | **GEÇTİ** |
| **T-02** | 5 kriterli canlı şifre politikası (`PasswordPolicyChecklist`) | UI (`/register`) | `abc` yazıldığında `1/5` yeşil, `4/5` kırmızı ve `Kayıt Ol` pasif; `Ogrenci123!` yazıldığında `5/5` kriter canlı olarak yeşile döndü. | **GEÇTİ** |
| **T-03** | Onay bekleyen mesaj (`BEKLIYOR`) ve onay öncesi giriş engeli | UI (`/register`) + API | Kayıt `201 Created` (`approval_status: "BEKLIYOR"`), UI'da `"Başvurunuz alındı, yönetici onayından sonra giriş yapabilirsiniz."` göründü. Onaylanmadan giriş **`403`** ile reddedildi. | **GEÇTİ** |
| **T-04** | Reddedilen geçici 10. öğrencinin Hard Delete ile DB & diskten silinmesi | UI (`/admin-ogrenciler`) + API | Hem API (`39999999910`: `action="reject"` → `200`, `deleted: True`, giriş `401/401`, DB `False`, disk `True→False`) hem UI (`39999999920` `UiTest Onuncu` `"Reddet ve Sil"` → `200`, DB `False`, `temp_kimlik_ui.pdf` diskten silindi) doğrulandı. | **GEÇTİ** |

### 4.2 Oturum, Token İptali & Güvenlik

| ID | Test Maddesi | Yöntem | Gerçekleşen Sonuç & Kanıt | Durum |
| :--- | :--- | :--- | :--- | :-: |
| **T-05** | 3 rolde *Çıkış Yap* + `POST /api/accounts/logout/` refresh token iptali | UI + API | Admin, Eğitmen ve Öğrenci panellerinden *Çıkış Yap* sonrası oturum sıfırlandı (`/admin-panel` → `/admin-login`). API'de 3 rolde `logout` **`200`** ve hemen ardından `/api/token/refresh/` **`401`**. | **GEÇTİ** |
| **T-06** | Hesap değiştirince oturum/veri izolasyonu | UI (`/login`) | Eğitmen `Zeynep Kaya` → Öğrenci `Kaan Karaca` → Öğrenci `Selinay Güneş` geçişlerinde sidebar, ad-soyad ve rozetler tamamen izole yüklendi; önceki kullanıcıdan veri sızmadı. | **GEÇTİ** |
| **T-07** | `must_change_password` kilidi ve Admin geçici şifre sıfırlama | API (geçici eğitmen) | Geçici eğitmen (`TOMER-TMP-91`) ilk girişte `must_change_password=True` ve korumalı uç **`403`**; şifre değişimi sonrası **`200`**; Admin `reset-password` sonrası yeniden `must_change_password=True` ve **`403`** kilidi aktif; test sonunda `?hard=true` (`204`) ile temizlendi. | **GEÇTİ** |
| **T-08** | Çapraz branş `403` engeli | API | Türkçe eğitmen (`Zeynep Kaya`) → İngilizce öğrenci (`Selinay Güneş`): `assign-exams` **`403`**, `student-evaluation` **`403`**, `level-up` **`403`**, `assign-certificate` **`403`**. | **GEÇTİ** |
| **T-09** | Yatay IDOR `403/404` engeli | API | Türkçe öğrenci (`Kaan Karaca`) → İngilizce öğrenci (`Selinay Güneş`): `assignment-review` **`403`**, `certificates/download` **`404`**, `documents/identity` **`403`**, `basvuru-detay` **`403`**. | **GEÇTİ** |
| **T-10** | Adaptif sınav uçları `410 Gone` | API | `POST /api/exams/start/` **`410`**, `POST /api/exams/submit-answer/` **`410`**, `GET /api/exams/result/1/` **`410`**. | **GEÇTİ** |
| **T-11** | `/media/` doğrudan erişim `404` engeli | API | Kimlik belgesi, C2 sertifika PDF'i, dinleme `.wav` ve ders materyali doğrudan `/media/...` isteklerinin tamamı **`404 Not Found`**. | **GEÇTİ** |
| **T-12** | Analitik rol-görev sahtecilik engeli | API | Öğrenci → `G4` **`403`**, `ADMIN` **`403`**, `G5` **`403`**; Eğitmen → `ADMIN` **`403`**; Öğrenci → geçerli `G3` **`201`**. | **GEÇTİ** |

### 4.3 Sınav Motoru & Analiz

| ID | Test Maddesi | Yöntem | Gerçekleşen Sonuç & Kanıt | Durum |
| :--- | :--- | :--- | :--- | :-: |
| **T-13** | 20 sorudan 1 doğru (`%5`) puanlama | API (geçici öğrenci) | Türkçe `A1 Seviye Tespit` (20 soru, 1 doğru): `score=5.0`, `correct_count=1`, `total_mc_questions=20`, `StudentExamResult.is_passed=False`, `student/evaluations/` → `status="RETRY_REQUIRED"`. | **GEÇTİ** |
| **T-14** | Baraj `70` vs `60` tutarlılığı (`%65` = 13/20) | API (geçici öğrenci) | Baraj `70` sınavında `%65` → `status="RETRY_REQUIRED"` (başarısız); Baraj `60` sınavında `%65` → `status="SUCCESS"` (başarılı). | **GEÇTİ** |
| **T-15** | Yazma `45` puan + başarısız korunması | API (geçici öğrenci) | Eğitmen 2 yazma cevabına `45` puan verdiğinde: `is_writing_successful=False`, `is_passed=False`, `decision="DÜŞER"`, `StudentExamResult.is_passed=False`, `student/evaluations/` → `status="RETRY_REQUIRED"`. *(Not: DB `assignment.status` alanı `TAMAMLANDI` kalır — bkz. BULGU-06.)* | **GEÇTİ** |
| **T-16** | `ExamPlayer` F5 sayaç ve cevap korunması | UI (`/sinav-coz/158`) | Q1 (`B`) ve Q2 (`B`) işaretlendi; sayaç `24:27 → 24:23` iken `page.reload()` (F5) yapıldı; sayfa yenilendikten sonra sayaç **`24:23`** (sıfırlanmadı), aktif soru `Soru 2/3` ve Q1/Q2 cevapları korundu. | **GEÇTİ** |
| **T-17** | `ExamPlayer` gönderim onay modalı | UI (`/sinav-coz/158`) | `Sınavı Bitir` tıklanınca `"Sınavı Göndermeyi Onayla"` modalı (`Yanıtlanan: 3`, `Boş Bırakılan: 0`, `"Sınava Dön"`, `"Evet, Sınavı Gönder"`) açıldı ve gönderim `200 OK` (`score: 100.0`) ile tamamlandı. *(Not: gönderim sonrası konsolda `403` yarış hatası görüldü — bkz. BULGU-03.)* | **GEÇTİ** |
| **T-18** | `ExamPlayer` ağ kopmasında *Tekrar Gönder* akışı | Kod + UI | `ExamPlayer.jsx:386-414, 504-515` içinde `!err.response` durumunda `persistDraft()`, `markTechnicalInterruption('NETWORK_DISCONNECT')`, uyarı mesajı ve `"Tekrar Gönder"` butonu eksiksiz tanımlı. **Ancak** tarayıcı sandbox'ı `page.route()` desteklemediği için canlı ağ kesintisi tarayıcıda tetiklenemedi. | **KISMİ** |
| **T-19** | JWT korumalı `AuthenticatedAudioPlayer` ses çalma | UI + API | API: anon **`401`**, atanmamış öğrenci **`403`**, aktif atamalı öğrenci (`Melis Özdemir`) **`200`** (`445.806 B`, `RIFF` WAV). UI: `/api/exams/questions/418..420/audio/` `200 OK` (`audio/wav`), `<audio src="blob:...">` süreleri `0:08 / 0:10 / 0:09` görüntülendi ve oynatıldı. | **GEÇTİ** |
| **T-20** | Tamamlanan sınavda Detaylı Soru Analizi & tamamlanmamışta `403` | UI (`/sinav-sonuclari`) + API | UI'da `Türkçe C2 Ana Test (Gramer)` (`4/4` şık analizi) ve `Türkçe C2 Yazma Sınavı` (`Eğitmen Puanı: 92` + geri bildirim) modalı eksiksiz açıldı. API'de tamamlanmamış (`BEKLIYOR`) atamaya istek **`403 Forbidden`** döndü. | **GEÇTİ** |

### 4.4 Duyuru, Bildirim, Canlı Yayın, Materyal & P2 CRUD

| ID | Test Maddesi | Yöntem | Gerçekleşen Sonuç & Kanıt | Durum |
| :--- | :--- | :--- | :--- | :-: |
| **T-21** | Canlı yayın kırmızı `• CANLI` rozeti (başla/bitir + branş izolasyonu) | UI (`/egitmen-canli` + Sidebar) | `Zeynep Kaya` yayın başlattığında (`201`) Türkçe öğrencisi `Kaan Karaca` sol menüsünde kırmızı **`CANLI`** rozeti belirdi; İngilizce öğrencisi `Selinay Güneş`'te belirmedi (`0`). Yayın bitirilince `Kaan Karaca`'daki `CANLI` rozeti gizlendi (`0`). | **GEÇTİ** |
| **T-22** | Sistem, branş ve kişisel eğitmen notu duyuru izolasyonu | API | Sistem duyurusu (`ALL`) TR ve EN öğrencilerde göründü; TR branş duyurusu sadece TR'de (EN'de yok); `Kaan Karaca`'nın kişisel C2 notu yalnızca `Kaan`'da göründü (`Yusuf Aktaş`'ta yok). | **GEÇTİ** |
| **T-23** | A1 → C1 materyal erişim engeli & C2 PDF sertifika indirme | UI (`/sertifikalar`) + API | `Yusuf Aktaş` (`A1`): C1 materyali listede yok ve `download` **`403`**. `Kaan Karaca` (`C2`): UI'da C2 sertifika kartı görünür, `download` **`200`** ve geçerli `%PDF` baytları (`712 B`). | **GEÇTİ** |
| **T-24** | P2 CRUD: Soru/Sınav düzenleme, Materyal/Görev/Duyuru silme | API | Soru `PATCH` **`200`**, Sınav `PATCH` **`200`**, Materyal `DELETE` **`204`**, Görev `DELETE` **`204`**, Eğitmen Duyuru `DELETE` **`204`**, Admin Duyuru `DELETE` **`204`**. | **GEÇTİ** |
| **T-25** | `Europe/Istanbul` saat formatı & Admin panel sayaç doğruluğu | UI + API | `settings.TIME_ZONE='Europe/Istanbul'` tanımlı olmasına rağmen `09.12.2026 00:40 (+03:00)` anında oluşturulan duyurular API'de **`08.12.2026 21:40`** ve **`08 December 2026 - 21:40`** (UTC, 3 saat geri + İngilizce ay!) döndü. Ayrıca Admin panelinde `Bugün Çözülen Sınav` kartı `102` çözülen sınava rağmen **`0`** gösterdi *(bkz. BULGU-01, BULGU-02)*. | **KALDI** |

### 4.5 TÜBİTAK 2209-A Olay Günlüğü (`ExperimentEventLog`)

| ID | Test Maddesi | Yöntem | Gerçekleşen Sonuç & Kanıt | Durum |
| :--- | :--- | :--- | :--- | :-: |
| **T-26** | `G1–G6` görevlerinde `started_at`, `finished_at`, `duration_seconds` kayıtları | UI + API + DB | `G1–G6` tamamı `ExperimentEventLog` tablosunda mevcut (`G1:10`, `G2:102+1 UI`, `G3:8`, `G4:37`, `G5:78`, `G6:52`) ve frontend `useExperimentLogger` 6 görevin tamamında bağlı (`G1` gerçek süreler, canlı UI `G2` `EXAM_SUBMIT_UI` kaydı **`74.724 sn`** `+03:00` damgalı doğrulandı). **Ancak** backend servisleri aynı işlemler için `started_at` olmadan ikinci bir satır düşmekte ve bu sunucu satırları `duration_seconds=0.0` kaydetmektedir *(bkz. BULGU-04)*. | **KISMİ** |

---

## 5. Hâlâ Eksik veya Düzeltilmesi Gereken Yerler (Ayrıntılı Kod Değişikliği Listesi)

### BULGU-01 [YÜKSEK] — `Europe/Istanbul` Saat Formatı Eksikliği (14 `.strftime()` Çağrısı UTC Dönüyor)
- **Belirti:** `settings.py` içinde `TIME_ZONE = 'Europe/Istanbul'` ve `USE_TZ = True` olmasına rağmen, `09.12.2026 00:40` (İstanbul) anında oluşturulan duyuru `AdminAnnouncementSerializer`'da `'08.12.2026 21:40'`, `InstructorAnnouncementSerializer`'da `'08 December 2026 - 21:40'` (hem 3 saat geri UTC hem İngilizce ay adı) olarak dönmektedir.
- **Kök Neden:** Django `DateTimeField` değerlerini bellekte UTC-aware tutar; `timezone.localtime(dt)` uygulanmadan doğrudan `dt.strftime(...)` çağrıldığında saat UTC olarak basılır.
- **Etkilenen Tüm Dosya ve Satırlar (14 nokta):**
  - `backend/accounts/selectors.py:86, 237`
  - `backend/accounts/serializers.py:262`
  - `backend/communications/serializers.py:74, 102, 135`
  - `backend/education/serializers.py:33, 56, 85, 161`
  - `backend/education/views.py:94, 111, 354, 399`
- **Önerilen Kod Değişikliği:** Ortak bir yardımcı fonksiyon (örn. `format_istanbul_datetime(dt, fmt='%d.%m.%Y %H:%M')`) yazıp tüm 14 noktada `timezone.localtime(dt)` üzerinden formatlama yapmak; `%B` yerine Türkçe ay adları sözlüğü (`Ocak..Aralık`) kullanmak.

### BULGU-02 [YÜKSEK] — Admin Paneli `Bugün Çözülen Sınav` Kartı Her Zaman `0` Gösteriyor
- **Belirti:** Aynı gün içinde `102` statik sınav çözülmüş olmasına rağmen `/admin-panel` ekranında `Bugün Çözülen Sınav` sayısı **`0`** görünmektedir.
- **Kök Neden:** `backend/accounts/selectors.py:256` içindeki `exams_solved_today` alanı `exams.selectors.exam_sessions_completed_today_count()` fonksiyonunu çağırmaktadır; bu fonksiyon artık `410 Gone` olan eski adaptif `StudentExamSession` modelini saymakta, aktif `StudentExamAssignment` (`status='TAMAMLANDI'`) tamamlamalarını saymamaktadır.
- **Önerilen Kod Değişikliği:** `exam_sessions_completed_today_count()` fonksiyonunu `StudentExamAssignment.objects.filter(status='TAMAMLANDI', completed_at__gte=start_of_local_day)` (İstanbul gün başlangıcıyla) sayacak şekilde güncellemek.

### BULGU-03 [ORTA] — `ExamPlayer.jsx` Sınav Gönderimi Sonrası `403` Konsol Hatası Yarış Durumu
- **Belirti:** Canlı tarayıcıda sınav başarıyla gönderilip (`200 OK`) `navigate('/ogrenci-panel')` çağrılmadan hemen önce, `GET /api/exams/student/get-exam-questions/158/` isteği 2 kez daha tetiklenip **`HTTP 403 Forbidden`** ve tarayıcı konsolunda `AxiosError: Request failed with status code 403` (`ExamPlayer.jsx:198`) üretmektedir.
- **Kök Neden:** `frontend/src/pages/student/ExamPlayer.jsx:381-385` içinde `await retrySession()` çağrısı `AuthContext` kullanıcı nesnesini güncellediğinde bileşen henüz unmount olmadan `useEffect` (`fetchExamData`) yeniden tetiklenmekte ve artık `TAMAMLANDI` olan atama için soru çekmeye çalışmaktadır.
- **Önerilen Kod Değişikliği:** `fetchExamData` başına `if (hasSubmittedRef.current) return;` koruması eklemek ve `retrySession()` çağrısını `navigate('/ogrenci-panel', { replace: true })` sonrasına (veya arka plana) almak.

### BULGU-04 [ORTA] — TÜBİTAK 2209-A `ExperimentEventLog` Çift Kayıt ve `0.0 sn` Sunucu Satırları
- **Belirti:** Canlı UI'da bir sınav çözüldüğünde hem frontend `useExperimentLogger` gerçek süreli (`duration_seconds=74.724`, `EXAM_SUBMIT_UI`) kayıt düşmekte hem de backend `static_exam_submit` aynı işlem için `started_at` almadan `duration_seconds=0.0` (`EXAM_SUBMIT`) kaydı oluşturmaktadır. Benzer şekilde `G4`, `G5`, `G6` sunucu loglarında `started_at == finished_at` (`duration_seconds=0.0`) oluşmaktadır.
- **Kök Neden:** `student_register` (`G1`) isteğe bağlı `started_at` parametresini kabul ederken, `static_exam_submit` (`G2`), `instructor_assign_exams` (`G4`), `instructor_grade_writing` (`G5`) ve `instructor_save_level_evaluation` (`G6`) uçları istemciden `started_at` almamakta ve frontend ek olarak `/api/analytics/events/` ucuna ikinci bir kayıt göndermektedir.
- **Önerilen Kod Değişikliği:** Ya bu 4 backend ucunun da `G1` gibi `started_at` alıp tek bir yetkili kayıt üretmesi (frontend'in çift post etmemesi) ya da sunucu audit kayıtları ile UI süre ölçüm kayıtlarının `action_type` / `source` düzeyinde raporlama filtresinde ayrıştırılması.

### BULGU-05 [DÜŞÜK] — `python manage.py test` Sonrası `media/kimlik_dosyalari/` İçinde Artık Dosya (`kimlik.pdf`)
- **Belirti:** `python manage.py test` çalıştırıldığında üretim `backend/media/kimlik_dosyalari/` dizinine `14 B` boyutunda `kimlik.pdf` dosyası bırakılmaktadır (test sonrası bu raporda manuel temizlenmiştir).
- **Kök Neden:** İlgili test sınıfında `@override_settings(MEDIA_ROOT=tmp_dir)` kullanılmaması.
- **Önerilen Kod Değişikliği:** Dosya yükleyen tüm `accounts/tests.py` ve `api/tests.py` testlerinde geçici `MEDIA_ROOT` kullanmak.

### BULGU-06 [DÜŞÜK / BİLGİ] — Not Edilen Küçük Noktalar
1. **Ağ Kesintisinde *Tekrar Gönder* Canlı Simülasyonu:** `ExamPlayer.jsx:386-414, 504-515` kod düzeyinde eksiksiz doğrulanmıştır; ancak test ortamındaki `webview_browser` sandbox'ı `page.route()` desteklemediği için canlı ağ kopması tarayıcıda tetiklenememiştir. Sunum öncesi Chrome DevTools → *Network → Offline* ile 15 saniyelik manuel kontrol önerilir.
2. **`StudentExamAssignment.status` Semantiği:** Başarısız sınavlarda (`%5`, `%65 @ baraj 70`, yazma `45`) UI ve `StudentExamResult` doğru biçimde `RETRY_REQUIRED` / `is_passed=False` göstermekte; ancak veritabanında `StudentExamAssignment.status` alanı `'BASARISIZ'` yerine `'TAMAMLANDI'` yazılmaktadır (`BASARISIZ` choice'ı fiilen kullanılmamaktadır; `assignment-review` yalnızca `TAMAMLANDI` kabul ettiği için bu tercih bilinçliyse dokümante edilmelidir).
3. **Almanca Dinleme Ses Aksanı:** Windows makinede yalnızca `tr-TR` (`Microsoft Tolga`) ve `en-US` (`Microsoft Zira Desktop`) ses paketleri kurulu olduğundan Almanca 18 dinleme kaydı `Zira` ile yavaş ve anlaşılır biçimde sentezlenmiştir. İstenirse Windows Ayarları → *Zaman ve Dil → Konuşma* bölümünden Almanca (`de-DE`) ses paketi eklenerek `generate_tts.ps1` tekrar çalıştırılabilir.
4. **Sertifikalar Rota Adı:** Sol menüdeki `"Sertifikalarım"` düğmesi `/sertifikalar` rotasına gitmektedir (tutarlı ve sorunsuz çalışmaktadır).

---

## 6. Otomatik Test ve Build Çıktıları

### 6.1 Frontend Üretim Derlemesi (`cd frontend && npm run build`)
```text
> tomerfrontend@0.0.0 build
> vite build

vite v5.4.21 building for production...
transforming...
✓ 1872 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.51 kB │ gzip:   0.35 kB
dist/assets/logo-BwLflL6G.png   101.38 kB
dist/assets/index-BFwA_97t.css   74.71 kB │ gzip:  12.44 kB
dist/assets/index-BFclP09m.js   539.65 kB │ gzip: 144.73 kB

(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
- Use build.rollupOptions.output.manualChunks to improve chunking: https://rollupjs.org/configuration-options/#outputmanualchunks
- Adjust chunk size limit for this warning via build.chunkSizeWarningLimit.
✓ built in 5.17s
```

### 6.2 Backend Otomatik Test Paketi (`python manage.py test -v 2` — Gerçek Tam Çıktı)
```text
��p y t h o n . e x e   :   C r e a t i n g   t e s t   d a t a b a s e   f o r   a l i a s   ' d e f a u l t '   ( ' t e s t _ t o m e r _ d b ' ) . . . 
 
 A t   l i n e : 1   c h a r : 1 8 3 
 
 +   . . .   p \ b a c k e n d " ;   &   " c : \ U s e r s \ Y B   e r b a y \ D e s k t o p \ T O M E R _ _ a p p \ b a c k e n d \ v e n v \ S c r i   . . . 
 
 +                                   ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ 
 
         +   C a t e g o r y I n f o                     :   N o t S p e c i f i e d :   ( C r e a t i n g   t e s t   d . . . t _ t o m e r _ d b ' ) . . . : S t r i n g )   [ ] ,   R e m o t e E x c e p t i o n 
 
         +   F u l l y Q u a l i f i e d E r r o r I d   :   N a t i v e C o m m a n d E r r o r 
 
   
 
 
 
 F o u n d   1 3 6   t e s t ( s ) . 
 
 O p e r a t i o n s   t o   p e r f o r m : 
 
     S y n c h r o n i z e   u n m i g r a t e d   a p p s :   c o r s h e a d e r s ,   m e s s a g e s ,   r e s t _ f r a m e w o r k ,   r e s t _ f r a m e w o r k _ s i m p l e j w t ,   s t a t i c f i l e s 
 
     A p p l y   a l l   m i g r a t i o n s :   a c c o u n t s ,   a d m i n ,   a n a l y t i c s ,   a p i ,   a u t h ,   c o m m u n i c a t i o n s ,   c o n t e n t t y p e s ,   e d u c a t i o n ,   e x a m s ,   s e s s i o n s ,   t o k e n _ b l a c k l i s t 
 
 S y n c h r o n i z i n g   a p p s   w i t h o u t   m i g r a t i o n s : 
 
     C r e a t i n g   t a b l e s . . . 
 
         R u n n i n g   d e f e r r e d   S Q L . . . 
 
 R u n n i n g   m i g r a t i o n s : 
 
     A p p l y i n g   c o n t e n t t y p e s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   c o n t e n t t y p e s . 0 0 0 2 _ r e m o v e _ c o n t e n t _ t y p e _ n a m e . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 2 _ a l t e r _ p e r m i s s i o n _ n a m e _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 3 _ a l t e r _ u s e r _ e m a i l _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 4 _ a l t e r _ u s e r _ u s e r n a m e _ o p t s . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 5 _ a l t e r _ u s e r _ l a s t _ l o g i n _ n u l l . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 6 _ r e q u i r e _ c o n t e n t t y p e s _ 0 0 0 2 . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 7 _ a l t e r _ v a l i d a t o r s _ a d d _ e r r o r _ m e s s a g e s . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 8 _ a l t e r _ u s e r _ u s e r n a m e _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 0 9 _ a l t e r _ u s e r _ l a s t _ n a m e _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 1 0 _ a l t e r _ g r o u p _ n a m e _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 1 1 _ u p d a t e _ p r o x y _ p e r m i s s i o n s . . .   O K 
 
     A p p l y i n g   a u t h . 0 0 1 2 _ a l t e r _ u s e r _ f i r s t _ n a m e _ m a x _ l e n g t h . . .   O K 
 
     A p p l y i n g   a c c o u n t s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   a c c o u n t s . 0 0 0 2 _ a l t e r _ s t u d e n t p r o f i l e _ a p p l i c a t i o n _ t y p e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   a c c o u n t s . 0 0 0 3 _ a l t e r _ i n s t r u c t o r p r o f i l e _ d e p a r t m e n t . . .   O K 
 
     A p p l y i n g   a c c o u n t s . 0 0 0 4 _ c u s t o m u s e r _ m u s t _ c h a n g e _ p a s s w o r d _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   a c c o u n t s . 0 0 0 5 _ s t u d e n t p r o f i l e _ c o n f i r m e d _ l e v e l _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   a d m i n . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   a d m i n . 0 0 0 2 _ l o g e n t r y _ r e m o v e _ a u t o _ a d d . . .   O K 
 
     A p p l y i n g   a d m i n . 0 0 0 3 _ l o g e n t r y _ a d d _ a c t i o n _ f l a g _ c h o i c e s . . .   O K 
 
     A p p l y i n g   a n a l y t i c s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   a p i . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   a p i . 0 0 0 2 _ r e m o v e _ k u r s b a s v u r u s u _ b a s v u r u _ p t r _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   a p i . 0 0 0 3 _ k u r s c e v r i m i c i _ o n a y _ b i l g i l e r _ d o g r u _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   a p i . 0 0 0 4 _ a l t e r _ k u r s c e v r i m i c i _ i n d i r i m _ b e l g e s i _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   c o m m u n i c a t i o n s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   c o m m u n i c a t i o n s . 0 0 0 2 _ a l t e r _ a n n o u n c e m e n t _ o p t i o n s _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   c o m m u n i c a t i o n s . 0 0 0 3 _ a n n o u n c e m e n t _ t a r g e t _ s t u d e n t . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 2 _ c o u r s e m a t e r i a l _ u p l o a d e d _ b y _ i n s t r u c t o r t a s k _ t i t l e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 3 _ c o u r s e m a t e r i a l _ s u p p l e m e n t a r y _ f i l e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 4 _ l i v e c l a s s . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 5 _ s t u d e n t c e r t i f i c a t e . . .   O K 
 
     A p p l y i n g   e d u c a t i o n . 0 0 0 6 _ a l t e r _ c o u r s e m a t e r i a l _ l e v e l _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 2 _ l e v e l e x a m _ d u r a t i o n _ l e v e l e x a m _ i s _ a d a p t i v e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 3 _ a l t e r _ l e v e l e x a m _ o p t i o n s _ l e v e l e x a m _ e x a m _ t y p e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 4 _ q u e s t i o n _ a u d i o _ f i l e _ q u e s t i o n _ q u e s t i o n _ t y p e _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 5 _ a l t e r _ q u e s t i o n _ q u e s t i o n _ t y p e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 6 _ a l t e r _ l e v e l e x a m _ l e v e l . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 7 _ s t u d e n t e x a m a s s i g n m e n t . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 8 _ l e v e l e x a m _ l a n g u a g e _ q u e s t i o n _ l a n g u a g e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 0 9 _ r e m o v e _ l e v e l e x a m _ i s _ a d a p t i v e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 0 _ l e v e l e x a m _ i s _ p u b l i s h e d . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 1 _ s t u d e n t w r i t i n g s u b m i s s i o n . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 2 _ s t u d e n t a n s w e r . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 3 _ a l t e r _ s t u d e n t e x a m a s s i g n m e n t _ u n i q u e _ t o g e t h e r _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 4 _ s t u d e n t l e v e l e v a l u a t i o n . . .   O K 
 
     A p p l y i n g   e x a m s . 0 0 1 5 _ s t u d e n t a n s w e r _ i n s t r u c t o r _ f e e d b a c k _ a n d _ m o r e . . .   O K 
 
     A p p l y i n g   s e s s i o n s . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 1 _ i n i t i a l . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 2 _ o u t s t a n d i n g t o k e n _ j t i _ h e x . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 3 _ a u t o _ 2 0 1 7 1 0 1 7 _ 2 0 0 7 . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 4 _ a u t o _ 2 0 1 7 1 0 1 7 _ 2 0 1 3 . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 5 _ r e m o v e _ o u t s t a n d i n g t o k e n _ j t i . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 6 _ a u t o _ 2 0 1 7 1 0 1 7 _ 2 1 1 3 . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 7 _ a u t o _ 2 0 1 7 1 0 1 7 _ 2 2 1 4 . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 0 8 _ m i g r a t e _ t o _ b i g a u t o f i e l d . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 1 0 _ f i x _ m i g r a t e _ t o _ b i g a u t o f i e l d . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 1 1 _ l i n e a r i z e s _ h i s t o r y . . .   O K 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 1 2 _ a l t e r _ o u t s t a n d i n g t o k e n _ u s e r . . .   O K 
 
 t e s t _ a d m i n _ c a n _ l i s t _ a n d _ c r e a t e _ i n s t r u c t o r s _ b u t _ c a n n o t _ u p d a t e _ s t u d e n t _ p r o f i l e   ( a c c o u n t s . t e s t s . A c c o u n t s R B A C S e c u r i t y T e s t s . 
 
 t e s t _ a d m i n _ c a n _ l i s t _ a n d _ c r e a t e _ i n s t r u c t o r s _ b u t _ c a n n o t _ u p d a t e _ s t u d e n t _ p r o f i l e )   . . .   o k 
 
 t e s t _ a n o n y m o u s _ c a n n o t _ a c c e s s _ p r o t e c t e d _ a c c o u n t _ e n d p o i n t s   ( a c c o u n t s . t e s t s . A c c o u n t s R B A C S e c u r i t y T e s t s . t e s t _ a n o n y m o u s _ c a n n o 
 
 t _ a c c e s s _ p r o t e c t e d _ a c c o u n t _ e n d p o i n t s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ f o r b i d d e n _ f r o m _ a d m i n _ i n s t r u c t o r _ m a n a g e m e n t _ a n d _ s t u d e n t _ p r o f i l e _ u p d a t e   ( a c c o u n t s . t e s t s . A c c o u n t s R B A C S e c u r 
 
 i t y T e s t s . t e s t _ i n s t r u c t o r _ f o r b i d d e n _ f r o m _ a d m i n _ i n s t r u c t o r _ m a n a g e m e n t _ a n d _ s t u d e n t _ p r o f i l e _ u p d a t e )   . . .   o k 
 
 t e s t _ s t u d e n t _ f o r b i d d e n _ f r o m _ i n s t r u c t o r _ m a n a g e m e n t _ b u t _ c a n _ u p d a t e _ o w n _ p r o f i l e   ( a c c o u n t s . t e s t s . A c c o u n t s R B A C S e c u r i t y T e s t s . 
 
 t e s t _ s t u d e n t _ f o r b i d d e n _ f r o m _ i n s t r u c t o r _ m a n a g e m e n t _ b u t _ c a n _ u p d a t e _ o w n _ p r o f i l e )   . . .   o k 
 
 t e s t _ t o k e n _ e n d p o i n t _ e n f o r c e s _ a u t h _ r a t e _ t h r o t t l e   ( a c c o u n t s . t e s t s . A c c o u n t s R B A C S e c u r i t y T e s t s . t e s t _ t o k e n _ e n d p o i n t _ e n f o r c e s _ 
 
 a u t h _ r a t e _ t h r o t t l e )   . . .   o k 
 
 t e s t _ a d m i n _ l o g i n _ a n d _ r e s t o r e _ s e s s i o n _ r e t u r n s _ a d m i n _ i d e n t i t y _ o n _ m e _ a n d _ p r o f i l e   ( a c c o u n t s . t e s t s . A d m i n L o g i n A n d S e s s i o n R e s t o 
 
 r e T e s t s . t e s t _ a d m i n _ l o g i n _ a n d _ r e s t o r e _ s e s s i o n _ r e t u r n s _ a d m i n _ i d e n t i t y _ o n _ m e _ a n d _ p r o f i l e )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ r e s t o r e _ s e s s i o n _ v i a _ m e _ r e t u r n s _ 2 0 0 _ a n d _ d e p a r t m e n t   ( a c c o u n t s . t e s t s . A d m i n L o g i n A n d S e s s i o n R e s t o r e T e s t s . t e s t 
 
 _ i n s t r u c t o r _ r e s t o r e _ s e s s i o n _ v i a _ m e _ r e t u r n s _ 2 0 0 _ a n d _ d e p a r t m e n t )   . . .   o k 
 
 t e s t _ s u p e r u s e r _ w i t h _ d e f a u l t _ s t u d e n t _ u s e r _ t y p e _ r e s o l v e s _ a s _ a d m i n _ a n d _ n o t _ c o u n t e d _ a s _ s t u d e n t   ( a c c o u n t s . t e s t s . A d m i n L o g i n A n 
 
 d S e s s i o n R e s t o r e T e s t s . t e s t _ s u p e r u s e r _ w i t h _ d e f a u l t _ s t u d e n t _ u s e r _ t y p e _ r e s o l v e s _ a s _ a d m i n _ a n d _ n o t _ c o u n t e d _ a s _ s t u d e n t )   . . .   o k 
 
 t e s t _ p r o f i l e _ r e s t o r e s _ a d m i n _ i d e n t i t y _ w i t h o u t _ s t u d e n t _ p r o f i l e   ( a c c o u n t s . t e s t s . A u t h e n t i c a t e d P r o f i l e T e s t s . t e s t _ p r o f i l e _ r e s 
 
 t o r e s _ a d m i n _ i d e n t i t y _ w i t h o u t _ s t u d e n t _ p r o f i l e )   . . .   o k 
 
 t e s t _ p r o f i l e _ r e s t o r e s _ i n s t r u c t o r _ d e p a r t m e n t   ( a c c o u n t s . t e s t s . A u t h e n t i c a t e d P r o f i l e T e s t s . t e s t _ p r o f i l e _ r e s t o r e s _ i n s t r u c t o r _ 
 
 d e p a r t m e n t )   . . .   o k 
 
 t e s t _ p r o f i l e _ r e s t o r e s _ s t u d e n t _ i d e n t i t y _ a n d _ c u r r e n t _ d a t a   ( a c c o u n t s . t e s t s . A u t h e n t i c a t e d P r o f i l e T e s t s . t e s t _ p r o f i l e _ r e s t o r e s 
 
 _ s t u d e n t _ i d e n t i t y _ a n d _ c u r r e n t _ d a t a )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ l i f e c y c l e _ t e m p _ p a s s w o r d _ f o r c e _ c h a n g e _ u p d a t e _ d e a c t i v a t e _ d e l e t e _ a n d _ l o g s   ( a c c o u n t s . t e s t s . I n s t r u c t o r M a n a g e 
 
 m e n t F a z 2 T e s t s . t e s t _ i n s t r u c t o r _ l i f e c y c l e _ t e m p _ p a s s w o r d _ f o r c e _ c h a n g e _ u p d a t e _ d e a c t i v a t e _ d e l e t e _ a n d _ l o g s )   . . .   o k 
 
 t e s t _ n o n _ a d m i n _ c a n n o t _ p a t c h _ o r _ d e l e t e _ i n s t r u c t o r   ( a c c o u n t s . t e s t s . I n s t r u c t o r M a n a g e m e n t F a z 2 T e s t s . t e s t _ n o n _ a d m i n _ c a n n o t _ p a 
 
 t c h _ o r _ d e l e t e _ i n s t r u c t o r )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ l o g i n _ w r o n g _ p a s s w o r d _ d o e s _ n o t _ l e a k _ d e a c t i v a t i o n _ s t a t e   ( a c c o u n t s . t e s t s . P 0 A c c o u n t s H a r d e n i n g T e s t s . t e s t _ i n s 
 
 t r u c t o r _ l o g i n _ w r o n g _ p a s s w o r d _ d o e s _ n o t _ l e a k _ d e a c t i v a t i o n _ s t a t e )   . . .   o k 
 
 t e s t _ p r o f i l e _ u p d a t e _ b l o c k s _ s e l f _ a c t i v a t i o n _ a n d _ t a m p e r i n g _ a n d _ v a l i d a t e s _ f i l e s   ( a c c o u n t s . t e s t s . P 0 A c c o u n t s H a r d e n i n g T e s t s . t 
 
 e s t _ p r o f i l e _ u p d a t e _ b l o c k s _ s e l f _ a c t i v a t i o n _ a n d _ t a m p e r i n g _ a n d _ v a l i d a t e s _ f i l e s )   . . .   o k 
 
 t e s t _ s t u d e n t _ d o c u m e n t _ d o w n l o a d _ p e r m i s s i o n s   ( a c c o u n t s . t e s t s . P 0 A c c o u n t s H a r d e n i n g T e s t s . t e s t _ s t u d e n t _ d o c u m e n t _ d o w n l o a d _ p e r m 
 
 i s s i o n s )   . . .   N o t   F o u n d :   / m e d i a / k i m l i k _ d o s y a l a r i / i d . p d f 
 
 o k 
 
 t e s t _ i t e m _ 1 0 _ h a r d _ d e l e t e _ s t u d e n t _ a n d _ i n s t r u c t o r _ p u r g e s _ a l l _ r e c o r d s _ a n d _ f i l e s   ( a c c o u n t s . t e s t s . P 1 A c c e p t a n c e A n d H a r d D e l e t e R 
 
 e g r e s s i o n T e s t s . t e s t _ i t e m _ 1 0 _ h a r d _ d e l e t e _ s t u d e n t _ a n d _ i n s t r u c t o r _ p u r g e s _ a l l _ r e c o r d s _ a n d _ f i l e s )   . . .   o k 
 
 t e s t _ p 1 _ 1 _ l o g o u t _ b l a c k l i s t s _ r e f r e s h _ t o k e n _ a n d _ b l o c k s _ r e f r e s h   ( a c c o u n t s . t e s t s . P 1 A c c e p t a n c e A n d H a r d D e l e t e R e g r e s s i o n T e s t s . t 
 
 e s t _ p 1 _ 1 _ l o g o u t _ b l a c k l i s t s _ r e f r e s h _ t o k e n _ a n d _ b l o c k s _ r e f r e s h )   . . .   o k 
 
 t e s t _ p 1 _ 2 _ m u s t _ c h a n g e _ p a s s w o r d _ l o c k s _ a p i _ a n d _ u n l o c k s _ a f t e r _ c h a n g e   ( a c c o u n t s . t e s t s . P 1 A c c e p t a n c e A n d H a r d D e l e t e R e g r e s s i o n T e 
 
 s t s . t e s t _ p 1 _ 2 _ m u s t _ c h a n g e _ p a s s w o r d _ l o c k s _ a p i _ a n d _ u n l o c k s _ a f t e r _ c h a n g e )   . . .   o k 
 
 t e s t _ p 1 _ 3 _ s t u d e n t _ r e g i s t r a t i o n _ s u p p o r t s _ c 2 _ c a n o n i c a l _ l a n g u a g e _ a n d _ p e n d i n g _ m e s s a g e   ( a c c o u n t s . t e s t s . P 1 A c c e p t a n c e A n d H a r d D e 
 
 l e t e R e g r e s s i o n T e s t s . t e s t _ p 1 _ 3 _ s t u d e n t _ r e g i s t r a t i o n _ s u p p o r t s _ c 2 _ c a n o n i c a l _ l a n g u a g e _ a n d _ p e n d i n g _ m e s s a g e )   . . .   o k 
 
 t e s t _ p 2 _ a d m i n _ c a n _ r e s e t _ i n s t r u c t o r _ p a s s w o r d _ w i t h _ m u s t _ c h a n g e _ f l a g   ( a c c o u n t s . t e s t s . P 2 I n s t r u c t o r R e s e t P a s s w o r d A n d S i g n a l O p t 
 
 i m i z a t i o n T e s t s . t e s t _ p 2 _ a d m i n _ c a n _ r e s e t _ i n s t r u c t o r _ p a s s w o r d _ w i t h _ m u s t _ c h a n g e _ f l a g )   . . .   o k 
 
 t e s t _ p 2 _ l a s t _ l o g i n _ u p d a t e _ d o e s _ n o t _ w r i t e _ t o _ p r o f i l e _ t a b l e s   ( a c c o u n t s . t e s t s . P 2 I n s t r u c t o r R e s e t P a s s w o r d A n d S i g n a l O p t i m i z a t i 
 
 o n T e s t s . t e s t _ p 2 _ l a s t _ l o g i n _ u p d a t e _ d o e s _ n o t _ w r i t e _ t o _ p r o f i l e _ t a b l e s )   . . .   o k 
 
 t e s t _ f o r c e _ p a s s w o r d _ c h a n g e _ e n f o r c e s _ s t a n d a r d _ p a s s w o r d _ p o l i c y   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ f o r 
 
 c e _ p a s s w o r d _ c h a n g e _ e n f o r c e s _ s t a n d a r d _ p a s s w o r d _ p o l i c y )   . . .   o k 
 
 t e s t _ p r o f i l e _ u p d a t e _ r e j e c t s _ p h o n e _ w i t h _ l e t t e r s   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ p r o f i l e _ u p d a t e _ r e 
 
 j e c t s _ p h o n e _ w i t h _ l e t t e r s )   . . .   o k 
 
 t e s t _ s t u d e n t _ r e g i s t e r _ a c c e p t s _ c o m p l i a n t _ t c _ p h o n e _ a n d _ p a s s w o r d   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ s t 
 
 u d e n t _ r e g i s t e r _ a c c e p t s _ c o m p l i a n t _ t c _ p h o n e _ a n d _ p a s s w o r d )   . . .   o k 
 
 t e s t _ s t u d e n t _ r e g i s t e r _ e n f o r c e s _ s t a n d a r d _ p a s s w o r d _ p o l i c y   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ s t u d e n t _ 
 
 r e g i s t e r _ e n f o r c e s _ s t a n d a r d _ p a s s w o r d _ p o l i c y )   . . .   o k 
 
 t e s t _ s t u d e n t _ r e g i s t e r _ r e j e c t s _ i n v a l i d _ p h o n e _ n u m b e r s   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ s t u d e n t _ r e g i 
 
 s t e r _ r e j e c t s _ i n v a l i d _ p h o n e _ n u m b e r s )   . . .   o k 
 
 t e s t _ s t u d e n t _ r e g i s t e r _ r e j e c t s _ i n v a l i d _ t c _ i d e n t i t y _ n u m b e r s   ( a c c o u n t s . t e s t s . S t r i c t I n p u t A n d P a s s w o r d P o l i c y T e s t s . t e s t _ s t u d e n 
 
 t _ r e g i s t e r _ r e j e c t s _ i n v a l i d _ t c _ i d e n t i t y _ n u m b e r s )   . . .   o k 
 
 t e s t _ b u g 0 2 _ r e j e c t e d _ a n d _ p e n d i n g _ s t u d e n t s _ b l o c k e d _ f r o m _ s t u d e n t _ l o g i n   ( a c c o u n t s . t e s t s . S t u d e n t A u t h R e g i s t r a t i o n A n d D a s h b o a r d 
 
 R e g r e s s i o n T e s t s . t e s t _ b u g 0 2 _ r e j e c t e d _ a n d _ p e n d i n g _ s t u d e n t s _ b l o c k e d _ f r o m _ s t u d e n t _ l o g i n )   . . .   o k 
 
 t e s t _ b u g 0 3 _ a n d _ b u g 0 6 _ s t u d e n t _ r e g i s t e r _ v a l i d a t i o n _ p e n d i n g _ s t a t u s _ a n d _ g 1 _ l o g   ( a c c o u n t s . t e s t s . S t u d e n t A u t h R e g i s t r a t i o n A n d D a 
 
 s h b o a r d R e g r e s s i o n T e s t s . t e s t _ b u g 0 3 _ a n d _ b u g 0 6 _ s t u d e n t _ r e g i s t e r _ v a l i d a t i o n _ p e n d i n g _ s t a t u s _ a n d _ g 1 _ l o g )   . . .   o k 
 
 t e s t _ b u g 0 5 _ d a s h b o a r d _ s t a t s _ e x c l u d e _ o r p h a n _ u s e r s _ w i t h o u t _ p r o f i l e s   ( a c c o u n t s . t e s t s . S t u d e n t A u t h R e g i s t r a t i o n A n d D a s h b o a r d R e g 
 
 r e s s i o n T e s t s . t e s t _ b u g 0 5 _ d a s h b o a r d _ s t a t s _ e x c l u d e _ o r p h a n _ u s e r s _ w i t h o u t _ p r o f i l e s )   . . .   o k 
 
 t e s t _ d u p l i c a t e _ s t u d e n t _ r e g i s t r a t i o n _ m i s s i n g _ f i e l d s _ a n d _ d e f a u l t _ t h r o t t l e _ f l a g   ( a c c o u n t s . t e s t s . S t u d e n t A u t h R e g i s t r a t i o n A n d 
 
 D a s h b o a r d R e g r e s s i o n T e s t s . t e s t _ d u p l i c a t e _ s t u d e n t _ r e g i s t r a t i o n _ m i s s i n g _ f i e l d s _ a n d _ d e f a u l t _ t h r o t t l e _ f l a g )   . . .   o k 
 
 t e s t _ t o k e n _ r e f r e s h _ h a n d l e s _ d e l e t e d _ u s e r _ a n d _ b l a c k l i s t e d _ t o k e n _ w i t h _ 4 0 1   ( a c c o u n t s . t e s t s . S t u d e n t A u t h R e g i s t r a t i o n A n d D a s h b o 
 
 a r d R e g r e s s i o n T e s t s . t e s t _ t o k e n _ r e f r e s h _ h a n d l e s _ d e l e t e d _ u s e r _ a n d _ b l a c k l i s t e d _ t o k e n _ w i t h _ 4 0 1 )   . . .   o k 
 
 t e s t _ 3 0 0 _ s e c o n d _ c a p _ a n d _ t e c h n i c a l _ i n t e r r u p t i o n _ r u l e s   ( a n a l y t i c s . t e s t s . E x p e r i m e n t E v e n t L o g T e s t s . t e s t _ 3 0 0 _ s e c o n d _ c a p _ a n d _ t 
 
 e c h n i c a l _ i n t e r r u p t i o n _ r u l e s )   . . .   o k 
 
 t e s t _ p 0 _ a n a l y t i c s _ a d m i n _ e v e n t _ s p o o f i n g _ a n d _ v a l i d a t i o n _ g u a r d s   ( a n a l y t i c s . t e s t s . E x p e r i m e n t E v e n t L o g T e s t s . t e s t _ p 0 _ a n a l y t i c s 
 
 _ a d m i n _ e v e n t _ s p o o f i n g _ a n d _ v a l i d a t i o n _ g u a r d s )   . . .   o k 
 
 t e s t _ p 1 _ 8 _ g 1 _ t o _ g 6 _ r e a l _ t i m e s t a m p s _ a n d _ d u r a t i o n s _ a r e _ r e c o r d e d   ( a n a l y t i c s . t e s t s . E x p e r i m e n t E v e n t L o g T e s t s . t e s t _ p 1 _ 8 _ g 1 _ t o _ 
 
 g 6 _ r e a l _ t i m e s t a m p s _ a n d _ d u r a t i o n s _ a r e _ r e c o r d e d )   . . .   o k 
 
 t e s t _ p e r m i s s i o n s _ f o r _ e v e n t _ e n d p o i n t s   ( a n a l y t i c s . t e s t s . E x p e r i m e n t E v e n t L o g T e s t s . t e s t _ p e r m i s s i o n s _ f o r _ e v e n t _ e n d p o i n t s )   . . . 
 
   o k 
 
 t e s t _ a p p r o v e _ a n d _ r e j e c t _ p e r s i s t _ a n d _ w r i t e _ e x p e r i m e n t _ e v e n t _ l o g s   ( a p i . t e s t s . A d m i n S i n g l e S o u r c e A n d P a g i n a t i o n T e s t s . t e s t _ a p p 
 
 r o v e _ a n d _ r e j e c t _ p e r s i s t _ a n d _ w r i t e _ e x p e r i m e n t _ e v e n t _ l o g s )   . . .   o k 
 
 t e s t _ d a s h b o a r d _ s t a t s _ a n d _ s t u d e n t _ l i s t _ s h a r e _ s i n g l e _ s o u r c e _ w i t h _ p a g i n a t i o n _ a n d _ n o _ n _ p l u s _ o n e   ( a p i . t e s t s . A d m i n S i n g l e S o u r c 
 
 e A n d P a g i n a t i o n T e s t s . t e s t _ d a s h b o a r d _ s t a t s _ a n d _ s t u d e n t _ l i s t _ s h a r e _ s i n g l e _ s o u r c e _ w i t h _ p a g i n a t i o n _ a n d _ n o _ n _ p l u s _ o n e )   . . .   o k 
 
 t e s t _ a d m i n _ c a n _ a c c e s s _ d a s h b o a r d _ a n d _ r e v i e w _ a p p l i c a t i o n s   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ a d m i n _ c a n _ a c c e 
 
 s s _ d a s h b o a r d _ a n d _ r e v i e w _ a p p l i c a t i o n s )   . . .   o k 
 
 t e s t _ a n o n y m o u s _ c a n n o t _ a c c e s s _ a d m i n _ e n d p o i n t s   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ a n o n y m o u s _ c a n n o t _ a c c e s s _ a 
 
 d m i n _ e n d p o i n t s )   . . .   o k 
 
 t e s t _ l e g a c y _ i n s e c u r e _ o g r e n c i _ l o g i n _ e n d p o i n t _ i s _ r e m o v e d   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ l e g a c y _ i n s e c u r e 
 
 _ o g r e n c i _ l o g i n _ e n d p o i n t _ i s _ r e m o v e d )   . . .   o k 
 
 t e s t _ l o o k u p _ e n d p o i n t s _ a l l o w _ a n o n y m o u s _ a c c e s s   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ l o o k u p _ e n d p o i n t s _ a l l o w _ a n 
 
 o n y m o u s _ a c c e s s )   . . .   o k 
 
 t e s t _ s t u d e n t _ a n d _ i n s t r u c t o r _ a r e _ f o r b i d d e n _ f r o m _ a d m i n _ e n d p o i n t s   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ s t u d e n t 
 
 _ a n d _ i n s t r u c t o r _ a r e _ f o r b i d d e n _ f r o m _ a d m i n _ e n d p o i n t s )   . . .   o k 
 
 t e s t _ s t u d e n t _ n o t e _ v i e w _ r e q u i r e s _ s t u d e n t _ r o l e   ( a p i . t e s t s . A p i A n d E d u c a t i o n R B A C S e c u r i t y T e s t s . t e s t _ s t u d e n t _ n o t e _ v i e w _ r e q u i r e 
 
 s _ s t u d e n t _ r o l e )   . . .   o k 
 
 t e s t _ h e a l t h _ e n d p o i n t _ a l l o w s _ a n o n y m o u s _ a n d _ r e t u r n s _ o k   ( a p i . t e s t s . H e a l t h C h e c k A p i T e s t s . t e s t _ h e a l t h _ e n d p o i n t _ a l l o w s _ a n o n y m o 
 
 u s _ a n d _ r e t u r n s _ o k )   . . .   o k 
 
 t e s t _ h e a l t h _ e n d p o i n t _ r e t u r n s _ 5 0 3 _ w h e n _ d a t a b a s e _ f a i l s   ( a p i . t e s t s . H e a l t h C h e c k A p i T e s t s . t e s t _ h e a l t h _ e n d p o i n t _ r e t u r n s _ 5 0 3 _ w h 
 
 e n _ d a t a b a s e _ f a i l s )   . . .   o k 
 
 t e s t _ a p i _ s e r i a l i z e r s _ i m p o r t a b l e _ a n d _ p r o c e s s _ a p p l i c a t i o n _ v a l i d a t e s _ a n d _ c r e a t e s _ p r o f i l e   ( a p i . t e s t s . P 0 A p i A p p l i c a t i o n A n d S e r 
 
 i a l i z e r T e s t s . t e s t _ a p i _ s e r i a l i z e r s _ i m p o r t a b l e _ a n d _ p r o c e s s _ a p p l i c a t i o n _ v a l i d a t e s _ a n d _ c r e a t e s _ p r o f i l e )   . . .   o k 
 
 t e s t _ p 1 _ 6 _ i n s t r u c t o r _ d a s h b o a r d _ s u m m a r y _ h a s _ n o _ f a k e _ u n r e a d _ m e s s a g e s   ( a p i . t e s t s . P 0 A p i A p p l i c a t i o n A n d S e r i a l i z e r T e s t s . t e s t _ p 
 
 1 _ 6 _ i n s t r u c t o r _ d a s h b o a r d _ s u m m a r y _ h a s _ n o _ f a k e _ u n r e a d _ m e s s a g e s )   . . .   o k 
 
 t e s t _ p 2 _ t u r k i s h _ l o c a l e _ t i m e z o n e _ a n d _ o p t i o n a l _ r e d i s _ c a c h e _ c o n f i g   ( a p i . t e s t s . P 2 I n f r a s t r u c t u r e C o n f i g T e s t s . t e s t _ p 2 _ t u r k i s h _ 
 
 l o c a l e _ t i m e z o n e _ a n d _ o p t i o n a l _ r e d i s _ c a c h e _ c o n f i g )   . . .   o k 
 
 t e s t _ c o m p l e t e d _ t a s k _ d i s a p p e a r s _ a f t e r _ p a t c h   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ c o m p l e t e d _ t a s k _ d i s a p p e a r s _ a f t e r 
 
 _ p a t c h )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ c a n _ u p l o a d _ s u p p o r t e d _ t a s k _ f i l e s   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ i n s t r u c t o r _ c a n _ u p l o a d _ s u p p 
 
 o r t e d _ t a s k _ f i l e s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ c a n n o t _ a s s i g n _ t a s k _ o u t s i d e _ d e p a r t m e n t   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ i n s t r u c t o r _ c a n n o t _ a s 
 
 s i g n _ t a s k _ o u t s i d e _ d e p a r t m e n t )   . . .   o k 
 
 t e s t _ l e g a c y _ t a s k _ w i t h o u t _ f i l e _ i s _ r e t u r n e d _ s a f e l y   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ l e g a c y _ t a s k _ w i t h o u t _ f i l e _ 
 
 i s _ r e t u r n e d _ s a f e l y )   . . .   o k 
 
 t e s t _ s t u d e n t _ o n l y _ s e e s _ o w n _ i n c o m p l e t e _ t a s k s   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ s t u d e n t _ o n l y _ s e e s _ o w n _ i n c o m p l e 
 
 t e _ t a s k s )   . . .   o k 
 
 t e s t _ t a s k s _ e n d p o i n t _ p e r m i s s i o n s   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ t a s k s _ e n d p o i n t _ p e r m i s s i o n s )   . . .   o k 
 
 t e s t _ u p l o a d _ r e j e c t s _ u n s u p p o r t e d _ a n d _ o v e r s i z e d _ f i l e s   ( e d u c a t i o n . t e s t s . I n s t r u c t o r T a s k A p i T e s t s . t e s t _ u p l o a d _ r e j e c t s _ u n s u p p o 
 
 r t e d _ a n d _ o v e r s i z e d _ f i l e s )   . . .   o k 
 
 t e s t _ a l l _ c l a s s _ u p l o a d _ v a l i d a t e s _ f i l e s _ a n d _ i n d i v i d u a l _ d o e s _ n o t _ c r e a t e _ c a t e g o r y   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e 
 
 v e l G a t e T e s t s . t e s t _ a l l _ c l a s s _ u p l o a d _ v a l i d a t e s _ f i l e s _ a n d _ i n d i v i d u a l _ d o e s _ n o t _ c r e a t e _ c a t e g o r y )   . . .   o k 
 
 t e s t _ a u t h e n t i c a t e d _ m a t e r i a l _ a n d _ t a s k _ d o w n l o a d _ p e r m i s s i o n s   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G a t e T e s t s . t e s t _ a u 
 
 t h e n t i c a t e d _ m a t e r i a l _ a n d _ t a s k _ d o w n l o a d _ p e r m i s s i o n s )   . . .   o k 
 
 t e s t _ d i r e c t _ m e d i a _ u r l _ r e t u r n s _ 4 0 4 _ e v e n _ w i t h _ d e b u g _ t r u e _ a n d _ s e r i a l i z e r s _ u s e _ p r o t e c t e d _ u r l s   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S 
 
 e c u r i t y A n d L e v e l G a t e T e s t s . t e s t _ d i r e c t _ m e d i a _ u r l _ r e t u r n s _ 4 0 4 _ e v e n _ w i t h _ d e b u g _ t r u e _ a n d _ s e r i a l i z e r s _ u s e _ p r o t e c t e d _ u r l s )   . . . 
 
   N o t   F o u n d :   / m e d i a / m a t e r i a l s / b 1 _ S K j V R f W . p d f 
 
 o k 
 
 t e s t _ i t e m _ 1 1 _ d y n a m i c _ l i v e _ c l a s s _ s t a t u s _ i s _ b r a n c h _ s c o p e d _ a n d _ t o g g l e s   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G a t e T e s 
 
 t s . t e s t _ i t e m _ 1 1 _ d y n a m i c _ l i v e _ c l a s s _ s t a t u s _ i s _ b r a n c h _ s c o p e d _ a n d _ t o g g l e s )   . . .   o k 
 
 t e s t _ l i v e _ c l a s s _ r e j e c t s _ j a v a s c r i p t _ s c h e m e _ a n d _ a c c e p t s _ h t t p s   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G a t e T e s t s . t e s t _ 
 
 l i v e _ c l a s s _ r e j e c t s _ j a v a s c r i p t _ s c h e m e _ a n d _ a c c e p t s _ h t t p s )   . . .   o k 
 
 t e s t _ m a t e r i a l s _ r e q u i r e _ c o n f i r m e d _ l e v e l _ a n d _ f i l t e r _ t o _ c o n f i r m e d _ l e v e l _ o n l y   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G 
 
 a t e T e s t s . t e s t _ m a t e r i a l s _ r e q u i r e _ c o n f i r m e d _ l e v e l _ a n d _ f i l t e r _ t o _ c o n f i r m e d _ l e v e l _ o n l y )   . . .   o k 
 
 t e s t _ p 2 _ i n s t r u c t o r _ c a n _ d e l e t e _ o w n _ m a t e r i a l _ a n d _ t a s k _ w i t h _ o w n e r s h i p _ e n f o r c e m e n t   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L 
 
 e v e l G a t e T e s t s . t e s t _ p 2 _ i n s t r u c t o r _ c a n _ d e l e t e _ o w n _ m a t e r i a l _ a n d _ t a s k _ w i t h _ o w n e r s h i p _ e n f o r c e m e n t )   . . .   o k 
 
 t e s t _ s t u d e n t _ n o t e _ e n f o r c e s _ m a t e r i a l _ a c c e s s _ a n d _ r e j e c t s _ b a d _ m a t e r i a l _ i d   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G a t e 
 
 T e s t s . t e s t _ s t u d e n t _ n o t e _ e n f o r c e s _ m a t e r i a l _ a c c e s s _ a n d _ r e j e c t s _ b a d _ m a t e r i a l _ i d )   . . .   o k 
 
 t e s t _ t a s k _ p a t c h _ f a l s e _ s t r i n g _ d o e s _ n o t _ m a r k _ c o m p l e t e d   ( e d u c a t i o n . t e s t s . P 0 E d u c a t i o n S e c u r i t y A n d L e v e l G a t e T e s t s . t e s t _ t a s k _ p a 
 
 t c h _ f a l s e _ s t r i n g _ d o e s _ n o t _ m a r k _ c o m p l e t e d )   . . .   o k 
 
 t e s t _ c e r t i f i c a t e _ a s s i g n _ l o g s _ g 3 _ e v e n t   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o n P e r f o r m a n c e A n d E v e n t L o g T e s t s . t e s t _ c e r t i f i c a t e _ a s s i 
 
 g n _ l o g s _ g 3 _ e v e n t )   . . .   o k 
 
 t e s t _ c o u r s e _ m a t e r i a l s _ a c c e s s _ l o g s _ g 3 _ e v e n t _ a n d _ h a s _ c o n s t a n t _ q u e r i e s   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o n P e r f o r m a n c e A n d E v e n t 
 
 L o g T e s t s . t e s t _ c o u r s e _ m a t e r i a l s _ a c c e s s _ l o g s _ g 3 _ e v e n t _ a n d _ h a s _ c o n s t a n t _ q u e r i e s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ a r c h i v e _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o n P e r f o r m a n c e A n d E v e n t L o g T e s t s . t e s t _ i n s t 
 
 r u c t o r _ a r c h i v e _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ s t u d e n t _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o n P e r f o r m a n c e A n d E v e n t L o g T e s t s . t e s t 
 
 _ i n s t r u c t o r _ s t u d e n t _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ s t u d e n t _ c a n n o t _ c o m p l e t e _ o t h e r _ s t u d e n t _ t a s k _ a n d _ c a n n o t _ s e e _ o t h e r _ l a n g u a g e _ m a t e r i a l s   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o 
 
 n P e r f o r m a n c e A n d E v e n t L o g T e s t s . t e s t _ s t u d e n t _ c a n n o t _ c o m p l e t e _ o t h e r _ s t u d e n t _ t a s k _ a n d _ c a n n o t _ s e e _ o t h e r _ l a n g u a g e _ m a t e r i a l s )   . 
 
 . .   o k 
 
 t e s t _ s t u d e n t _ c e r t i f i c a t e s _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e d u c a t i o n . t e s t s . P h a s e 3 E d u c a t i o n P e r f o r m a n c e A n d E v e n t L o g T e s t s . t e 
 
 s t _ s t u d e n t _ c e r t i f i c a t e s _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ c e r t i f i c a t e _ e n d p o i n t _ p e r m i s s i o n s   ( e d u c a t i o n . t e s t s . S t u d e n t C e r t i f i c a t e A p i T e s t s . t e s t _ c e r t i f i c a t e _ e n d p o i n t _ p e r m i s s i o n s 
 
 )   . . .   o k 
 
 t e s t _ c r e a t e _ a n d _ r e p l a c e _ c e r t i f i c a t e _ f o r _ s a m e _ l e v e l   ( e d u c a t i o n . t e s t s . S t u d e n t C e r t i f i c a t e A p i T e s t s . t e s t _ c r e a t e _ a n d _ r e p l a c e _ 
 
 c e r t i f i c a t e _ f o r _ s a m e _ l e v e l )   . . .   o k 
 
 t e s t _ r e j e c t s _ i n v a l i d _ p d f _ a n d _ o v e r s i z e d _ f i l e   ( e d u c a t i o n . t e s t s . S t u d e n t C e r t i f i c a t e A p i T e s t s . t e s t _ r e j e c t s _ i n v a l i d _ p d f _ a n d _ o v 
 
 e r s i z e d _ f i l e )   . . .   o k 
 
 t e s t _ r e j e c t s _ u n c o n f i r m e d _ a b o v e _ l e v e l _ a n d _ o t h e r _ d e p a r t m e n t   ( e d u c a t i o n . t e s t s . S t u d e n t C e r t i f i c a t e A p i T e s t s . t e s t _ r e j e c t s _ u n c o 
 
 n f i r m e d _ a b o v e _ l e v e l _ a n d _ o t h e r _ d e p a r t m e n t )   . . .   o k 
 
 t e s t _ s t u d e n t _ l i s t s _ a n d _ d o w n l o a d s _ o n l y _ o w n _ c e r t i f i c a t e s   ( e d u c a t i o n . t e s t s . S t u d e n t C e r t i f i c a t e A p i T e s t s . t e s t _ s t u d e n t _ l i s t s _ a 
 
 n d _ d o w n l o a d s _ o n l y _ o w n _ c e r t i f i c a t e s )   . . .   o k 
 
 t e s t _ b u g 0 1 _ a n d _ b u g 0 4 _ a d a p t i v e _ s t a r t _ s k i p s _ w r i t i n g _ r e u s e s _ s e s s i o n _ a n d _ s u b m i t s _ o n _ p o s t g r e s   ( e x a m s . t e s t s . A d a p t i v e E x a m B u g R e 
 
 g r e s s i o n T e s t s . t e s t _ b u g 0 1 _ a n d _ b u g 0 4 _ a d a p t i v e _ s t a r t _ s k i p s _ w r i t i n g _ r e u s e s _ s e s s i o n _ a n d _ s u b m i t s _ o n _ p o s t g r e s )   . . .   o k 
 
 t e s t _ a d m i n _ c a n _ d e l e t e _ u n u s e d _ e x a m _ w i t h o u t _ r e m o v i n g _ p o o l _ q u e s t i o n s   ( e x a m s . t e s t s . A d m i n E x a m F i l t e r A n d D e l e t e T e s t s . t e s t _ a d m i n 
 
 _ c a n _ d e l e t e _ u n u s e d _ e x a m _ w i t h o u t _ r e m o v i n g _ p o o l _ q u e s t i o n s )   . . .   o k 
 
 t e s t _ a d m i n _ c a n _ f i l t e r _ e x a m s _ a n d _ q u e s t i o n s _ b y _ l a n g u a g e _ a n d _ s e a r c h   ( e x a m s . t e s t s . A d m i n E x a m F i l t e r A n d D e l e t e T e s t s . t e s t _ a d m i n _ 
 
 c a n _ f i l t e r _ e x a m s _ a n d _ q u e s t i o n s _ b y _ l a n g u a g e _ a n d _ s e a r c h )   . . .   o k 
 
 t e s t _ e x a m _ d e l e t e _ b l o c k s _ s t u d e n t _ c r o s s _ b r a n c h _ a n d _ a s s i g n e d _ e x a m s   ( e x a m s . t e s t s . A d m i n E x a m F i l t e r A n d D e l e t e T e s t s . t e s t _ e x a m _ d e 
 
 l e t e _ b l o c k s _ s t u d e n t _ c r o s s _ b r a n c h _ a n d _ a s s i g n e d _ e x a m s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ c a n n o t _ o v e r r i d e _ l a n g u a g e _ f i l t e r _ o n _ a d m i n _ l i s t   ( e x a m s . t e s t s . A d m i n E x a m F i l t e r A n d D e l e t e T e s t s . t e s t _ i n s t r u c t o 
 
 r _ c a n n o t _ o v e r r i d e _ l a n g u a g e _ f i l t e r _ o n _ a d m i n _ l i s t )   . . .   o k 
 
 t e s t _ s t u d e n t _ c a n n o t _ s u b m i t _ o t h e r _ s t u d e n t _ a s s i g n m e n t _ o r _ r e a d _ o t h e r _ s t u d e n t _ s e s s i o n _ r e s u l t   ( e x a m s . t e s t s . C r o s s S t u d e n t I D O R A 
 
 n d O w n e r s h i p S e c u r i t y T e s t s . t e s t _ s t u d e n t _ c a n n o t _ s u b m i t _ o t h e r _ s t u d e n t _ a s s i g n m e n t _ o r _ r e a d _ o t h e r _ s t u d e n t _ s e s s i o n _ r e s u l t )   . . .   
 
 o k 
 
 t e s t _ i n s t r u c t o r _ c a n n o t _ a s s i g n _ a n o t h e r _ b r a n c h _ e x a m   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n s t r u c t o r _ c a n n o t _ a s 
 
 s i g n _ a n o t h e r _ b r a n c h _ e x a m )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ l i s t s _ o n l y _ o w n _ b r a n c h _ e x a m s   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n s t r u c t o r _ l i s t s _ o n l y _ o w n _ 
 
 b r a n c h _ e x a m s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ q u e s t i o n _ c r e a t i o n _ o v e r r i d e s _ c l i e n t _ l a n g u a g e   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n s t r u c t o r 
 
 _ q u e s t i o n _ c r e a t i o n _ o v e r r i d e s _ c l i e n t _ l a n g u a g e )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ w i t h o u t _ b r a n c h _ i s _ f o r b i d d e n   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n s t r u c t o r _ w i t h o u t _ b r a n c h _ 
 
 i s _ f o r b i d d e n )   . . .   o k 
 
 t e s t _ i n v a l i d _ e x a m _ d o e s _ n o t _ f a l l b a c k   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n v a l i d _ e x a m _ d o e s _ n o t _ f a l l b a c k )   . . 
 
 .   o k 
 
 t e s t _ i n v a l i d _ q u e s t i o n _ r o l l s _ b a c k _ a l l _ g r o u p e d _ a n s w e r s   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ i n v a l i d _ q u e s t i o n _ 
 
 r o l l s _ b a c k _ a l l _ g r o u p e d _ a n s w e r s )   . . .   o k 
 
 t e s t _ q u e s t i o n _ p o o l _ i g n o r e s _ c l i e n t _ l a n g u a g e _ a n d _ e n f o r c e s _ i n s t r u c t o r _ b r a n c h   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t 
 
 e s t _ q u e s t i o n _ p o o l _ i g n o r e s _ c l i e n t _ l a n g u a g e _ a n d _ e n f o r c e s _ i n s t r u c t o r _ b r a n c h )   . . .   o k 
 
 t e s t _ s t a t i c _ s u b m i s s i o n _ c o m p l e t e s _ a s s i g n m e n t _ a n d _ r e m o v e s _ d a s h b o a r d _ i t e m   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t 
 
 _ s t a t i c _ s u b m i s s i o n _ c o m p l e t e s _ a s s i g n m e n t _ a n d _ r e m o v e s _ d a s h b o a r d _ i t e m )   . . .   o k 
 
 t e s t _ s t a t i c _ s u b m i s s i o n _ g r o u p s _ m i x e d _ e x a m _ a n s w e r s _ i n _ m o d u l e _ o r d e r   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ s t a t i 
 
 c _ s u b m i s s i o n _ g r o u p s _ m i x e d _ e x a m _ a n s w e r s _ i n _ m o d u l e _ o r d e r )   . . .   o k 
 
 t e s t _ s t u d e n t _ c a n n o t _ r e a d _ o r _ c r e a t e _ a d m i n _ q u e s t i o n s   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ s t u d e n t _ c a n n o t _ r e a d 
 
 _ o r _ c r e a t e _ a d m i n _ q u e s t i o n s )   . . .   o k 
 
 t e s t _ s u b m i s s i o n _ w i t h o u t _ a c t i v e _ a s s i g n m e n t _ r o l l s _ b a c k _ a n s w e r s   ( e x a m s . t e s t s . E x a m S e c u r i t y A n d C o m p l e t i o n T e s t s . t e s t _ s u b m i s s i o 
 
 n _ w i t h o u t _ a c t i v e _ a s s i g n m e n t _ r o l l s _ b a c k _ a n s w e r s )   . . .   o k 
 
 t e s t _ a v a i l a b l e _ e x a m s _ h i d e s _ d r a f t _ a n d _ w r o n g _ l a n g u a g e _ e x a m s   ( e x a m s . t e s t s . F u l l C y c l e A n d P u b l i s h F i l t e r R e g r e s s i o n T e s t s . t e s t _ a v 
 
 a i l a b l e _ e x a m s _ h i d e s _ d r a f t _ a n d _ w r o n g _ l a n g u a g e _ e x a m s )   . . .   o k 
 
 t e s t _ l e v e l _ u p _ r e j e c t s _ a b o v e _ c 2   ( e x a m s . t e s t s . F u l l C y c l e A n d P u b l i s h F i l t e r R e g r e s s i o n T e s t s . t e s t _ l e v e l _ u p _ r e j e c t s _ a b o v e _ c 2 )   . . 
 
 .   o k 
 
 t e s t _ s t a t i c _ p l a c e m e n t _ c o n f i r m s _ l e v e l _ a n d _ w r i t i n g _ n u m e r i c _ s c o r e _ p e r s i s t s _ t o _ r e s u l t s   ( e x a m s . t e s t s . F u l l C y c l e A n d P u b l i s h F i l t 
 
 e r R e g r e s s i o n T e s t s . t e s t _ s t a t i c _ p l a c e m e n t _ c o n f i r m s _ l e v e l _ a n d _ w r i t i n g _ n u m e r i c _ s c o r e _ p e r s i s t s _ t o _ r e s u l t s )   . . .   o k 
 
 t e s t _ c o m p l e t e d _ a d a p t i v e _ s e s s i o n _ a n d _ e v a l u a t i o n _ a r e _ c o n f i r m a t i o n _ e v i d e n c e   ( e x a m s . t e s t s . I n s t r u c t o r E x a m A s s i g n m e n t R u l e T e s t s 
 
 . t e s t _ c o m p l e t e d _ a d a p t i v e _ s e s s i o n _ a n d _ e v a l u a t i o n _ a r e _ c o n f i r m a t i o n _ e v i d e n c e )   . . .   o k 
 
 t e s t _ c o n f i r m e d _ s t u d e n t _ c a n _ o n l y _ r e c e i v e _ m a t c h i n g _ m o d u l e s   ( e x a m s . t e s t s . I n s t r u c t o r E x a m A s s i g n m e n t R u l e T e s t s . t e s t _ c o n f i r m e d _ 
 
 s t u d e n t _ c a n _ o n l y _ r e c e i v e _ m a t c h i n g _ m o d u l e s )   . . .   o k 
 
 t e s t _ d a s h b o a r d _ s u m m a r y _ e x p o s e s _ c o n f i r m e d _ l e v e l _ w i t h o u t _ o v e r w r i t i n g _ e s t i m a t e   ( e x a m s . t e s t s . I n s t r u c t o r E x a m A s s i g n m e n t R u l e T e 
 
 s t s . t e s t _ d a s h b o a r d _ s u m m a r y _ e x p o s e s _ c o n f i r m e d _ l e v e l _ w i t h o u t _ o v e r w r i t i n g _ e s t i m a t e )   . . .   o k 
 
 t e s t _ m i x e d _ u n c o n f i r m e d _ r e q u e s t _ i s _ r e j e c t e d _ w i t h o u t _ p a r t i a l _ a s s i g n m e n t   ( e x a m s . t e s t s . I n s t r u c t o r E x a m A s s i g n m e n t R u l e T e s t s . t e 
 
 s t _ m i x e d _ u n c o n f i r m e d _ r e q u e s t _ i s _ r e j e c t e d _ w i t h o u t _ p a r t i a l _ a s s i g n m e n t )   . . .   o k 
 
 t e s t _ u n c o n f i r m e d _ s t u d e n t s _ c a n _ o n l y _ r e c e i v e _ m a t c h i n g _ p l a c e m e n t _ i n _ a l l _ l a n g u a g e s   ( e x a m s . t e s t s . I n s t r u c t o r E x a m A s s i g n m e n t R u l 
 
 e T e s t s . t e s t _ u n c o n f i r m e d _ s t u d e n t s _ c a n _ o n l y _ r e c e i v e _ m a t c h i n g _ p l a c e m e n t _ i n _ a l l _ l a n g u a g e s )   . . .   o k 
 
 t e s t _ a d a p t i v e _ e x a m _ r e q u i r e s _ a s s i g n m e n t _ a n d _ r e s u l t _ g e t _ n e v e r _ d o w n g r a d e s   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n g R e g r e s s i o n 
 
 T e s t s . t e s t _ a d a p t i v e _ e x a m _ r e q u i r e s _ a s s i g n m e n t _ a n d _ r e s u l t _ g e t _ n e v e r _ d o w n g r a d e s )   . . .   o k 
 
 t e s t _ e v a l u a t i o n _ s u m m a r y _ p a s s i n g _ t h r e s h o l d _ a n d _ d a s h b o a r d _ e s t i m a t e d _ l e v e l _ s e p a r a t i o n   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i 
 
 n g R e g r e s s i o n T e s t s . t e s t _ e v a l u a t i o n _ s u m m a r y _ p a s s i n g _ t h r e s h o l d _ a n d _ d a s h b o a r d _ e s t i m a t e d _ l e v e l _ s e p a r a t i o n )   . . .   o k 
 
 t e s t _ g e n e r a l _ p l a c e m e n t _ w i t h o u t _ l e v e l _ c a n _ b e _ a s s i g n e d _ t o _ u n c o n f i r m e d _ s t u d e n t   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n g R e g r e 
 
 s s i o n T e s t s . t e s t _ g e n e r a l _ p l a c e m e n t _ w i t h o u t _ l e v e l _ c a n _ b e _ a s s i g n e d _ t o _ u n c o n f i r m e d _ s t u d e n t )   . . .   o k 
 
 t e s t _ m u l t i _ w r i t i n g _ g r a d i n g _ w a i t s _ f o r _ a l l _ u s e s _ p a s s i n g _ s c o r e _ a n d _ p r e s e r v e s _ e s t i m a t e   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i 
 
 n g R e g r e s s i o n T e s t s . t e s t _ m u l t i _ w r i t i n g _ g r a d i n g _ w a i t s _ f o r _ a l l _ u s e s _ p a s s i n g _ s c o r e _ a n d _ p r e s e r v e s _ e s t i m a t e )   . . .   o k 
 
 t e s t _ p 1 _ 4 _ 5 _ a n d _ i t e m _ 9 _ e x a m _ q u e s t i o n s _ a s s i g n m e n t _ i d _ a n d _ c o m p l e t e d _ r e v i e w _ s e c u r i t y   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n 
 
 g R e g r e s s i o n T e s t s . t e s t _ p 1 _ 4 _ 5 _ a n d _ i t e m _ 9 _ e x a m _ q u e s t i o n s _ a s s i g n m e n t _ i d _ a n d _ c o m p l e t e d _ r e v i e w _ s e c u r i t y )   . . .   o k 
 
 t e s t _ p r o t e c t e d _ l i s t e n i n g _ a u d i o _ s t r e a m _ a n d _ m e d i a _ b l o c k e d   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n g R e g r e s s i o n T e s t s . t e s t _ p r o t 
 
 e c t e d _ l i s t e n i n g _ a u d i o _ s t r e a m _ a n d _ m e d i a _ b l o c k e d )   . . .   N o t   F o u n d :   / m e d i a / l i s t e n i n g _ a u d i o s / l i s t e n i n g . m p 3 
 
 U n a u t h o r i z e d :   / a p i / e x a m s / q u e s t i o n s / 2 9 / a u d i o / 
 
 F o r b i d d e n :   / a p i / e x a m s / q u e s t i o n s / 2 9 / a u d i o / 
 
 F o r b i d d e n :   / a p i / e x a m s / q u e s t i o n s / 2 9 / a u d i o / 
 
 o k 
 
 t e s t _ q u e s t i o n _ u p d a t e _ p e r s i s t s _ a n d _ d e t a i l _ r e t u r n s _ c o r r e c t _ a n s w e r   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n g R e g r e s s i o n T e s t s . t 
 
 e s t _ q u e s t i o n _ u p d a t e _ p e r s i s t s _ a n d _ d e t a i l _ r e t u r n s _ c o r r e c t _ a n s w e r )   . . .   o k 
 
 t e s t _ u n a n s w e r e d _ m c _ q u e s t i o n s _ c o u n t _ a g a i n s t _ t o t a l _ a n d _ e m p t y _ s u b m i t _ s c o r e s _ z e r o   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i n g R e g 
 
 r e s s i o n T e s t s . t e s t _ u n a n s w e r e d _ m c _ q u e s t i o n s _ c o u n t _ a g a i n s t _ t o t a l _ a n d _ e m p t y _ s u b m i t _ s c o r e s _ z e r o )   . . .   o k 
 
 t e s t _ u n p u b l i s h e d _ e x a m _ c a n n o t _ b e _ a s s i g n e d _ o r _ s u b m i t t e d _ a n d _ i n a c t i v e _ s t u d e n t _ b l o c k e d   ( e x a m s . t e s t s . P 0 E x a m I n t e g r i t y A n d S c o r i 
 
 n g R e g r e s s i o n T e s t s . t e s t _ u n p u b l i s h e d _ e x a m _ c a n n o t _ b e _ a s s i g n e d _ o r _ s u b m i t t e d _ a n d _ i n a c t i v e _ s t u d e n t _ b l o c k e d )   . . .   o k 
 
 t e s t _ p 2 _ e x a m _ p a t c h _ u p d a t e s _ m e t a d a t a _ v a l i d a t e s _ b o u n d s _ a n d _ e n f o r c e s _ b r a n c h   ( e x a m s . t e s t s . P 2 E x a m A n d Q u e s t i o n C r u d T e s t s . t e s t _ p 
 
 2 _ e x a m _ p a t c h _ u p d a t e s _ m e t a d a t a _ v a l i d a t e s _ b o u n d s _ a n d _ e n f o r c e s _ b r a n c h )   . . .   o k 
 
 t e s t _ p 2 _ q u e s t i o n _ p a t c h _ c l e a r s _ o p t i o n s _ w h e n _ s w i t c h e d _ t o _ w r i t i n g _ a n d _ b l o c k s _ c r o s s _ b r a n c h   ( e x a m s . t e s t s . P 2 E x a m A n d Q u e s t i o n C r 
 
 u d T e s t s . t e s t _ p 2 _ q u e s t i o n _ p a t c h _ c l e a r s _ o p t i o n s _ w h e n _ s w i t c h e d _ t o _ w r i t i n g _ a n d _ b l o c k s _ c r o s s _ b r a n c h )   . . .   o k 
 
 t e s t _ a d m i n _ a s s i g n _ e x a m _ e n f o r c e s _ r o l e _ a n d _ i n s t r u c t o r _ b r a n c h   ( e x a m s . t e s t s . P h a s e 1 E x a m R B A C A n d I n t e g r i t y T e s t s . t e s t _ a d m i n _ a s s i 
 
 g n _ e x a m _ e n f o r c e s _ r o l e _ a n d _ i n s t r u c t o r _ b r a n c h )   . . .   o k 
 
 t e s t _ g e t _ s t a t i c _ e x a m _ q u e s t i o n s _ b l o c k s _ f a l l b a c k _ u n p u b l i s h e d _ u n a s s i g n e d _ a n d _ w r o n g _ b r a n c h   ( e x a m s . t e s t s . P h a s e 1 E x a m R B A C A n d I n 
 
 t e g r i t y T e s t s . t e s t _ g e t _ s t a t i c _ e x a m _ q u e s t i o n s _ b l o c k s _ f a l l b a c k _ u n p u b l i s h e d _ u n a s s i g n e d _ a n d _ w r o n g _ b r a n c h )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ l e v e l _ u p _ r e q u i r e s _ r o l e _ b r a n c h _ a n d _ e v a l u a t i o n _ w i t h _ w r i t i n g _ s c o r e   ( e x a m s . t e s t s . P h a s e 1 E x a m R B A C A n d I n t e g r i t y 
 
 T e s t s . t e s t _ i n s t r u c t o r _ l e v e l _ u p _ r e q u i r e s _ r o l e _ b r a n c h _ a n d _ e v a l u a t i o n _ w i t h _ w r i t i n g _ s c o r e )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ s u b m i t _ g r a d e _ e n f o r c e s _ r o l e _ a n d _ b r a n c h   ( e x a m s . t e s t s . P h a s e 1 E x a m R B A C A n d I n t e g r i t y T e s t s . t e s t _ i n s t r u c t o r _ s u b m 
 
 i t _ g r a d e _ e n f o r c e s _ r o l e _ a n d _ b r a n c h )   . . .   o k 
 
 t e s t _ s t u d e n t _ p e n d i n g _ e x a m s _ r e q u i r e s _ s t u d e n t _ r o l e   ( e x a m s . t e s t s . P h a s e 1 E x a m R B A C A n d I n t e g r i t y T e s t s . t e s t _ s t u d e n t _ p e n d i n g _ e x a m 
 
 s _ r e q u i r e s _ s t u d e n t _ r o l e )   . . .   o k 
 
 t e s t _ a d m i n _ e x a m _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g T e s t s . t e s t _ a d m i n _ e x a 
 
 m _ l i s t _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ a d m i n _ q u e s t i o n _ p o o l _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g T e s t s . t e s t _ a d m i n 
 
 _ q u e s t i o n _ p o o l _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ d u p l i c a t e _ s t a t i c _ e x a m _ s u b m i s s i o n _ i s _ r e j e c t e d _ w i t h _ 4 0 0   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g T e s t s . t e 
 
 s t _ d u p l i c a t e _ s t a t i c _ e x a m _ s u b m i s s i o n _ i s _ r e j e c t e d _ w i t h _ 4 0 0 )   . . .   o k 
 
 t e s t _ g 2 _ g 4 _ g 5 _ g 6 _ f l o w s _ r e c o r d _ e x p e r i m e n t _ e v e n t _ l o g s   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g T e s t s . t e s t _ g 2 _ g 
 
 4 _ g 5 _ g 6 _ f l o w s _ r e c o r d _ e x p e r i m e n t _ e v e n t _ l o g s )   . . .   o k 
 
 t e s t _ i n s t r u c t o r _ p e n d i n g _ w r i t i n g s _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g T e s t s . t e 
 
 s t _ i n s t r u c t o r _ p e n d i n g _ w r i t i n g s _ h a s _ n o _ n _ p l u s _ o n e _ q u e r i e s )   . . .   o k 
 
 t e s t _ s t u d e n t _ c a n n o t _ a c c e s s _ a d m i n _ e x a m _ o r _ q u e s t i o n _ d e t a i l _ o r _ t o g g l e   ( e x a m s . t e s t s . P h a s e 3 E x a m s P e r f o r m a n c e C o n s i s t e n c y A n d L o g 
 
 T e s t s . t e s t _ s t u d e n t _ c a n n o t _ a c c e s s _ a d m i n _ e x a m _ o r _ q u e s t i o n _ d e t a i l _ o r _ t o g g l e )   . . .   o k 
 
 t e s t _ d e l e t i n g _ q u e s t i o n _ r e m o v e s _ a u d i o _ f i l e _ o n _ c o m m i t   ( e x a m s . t e s t s . Q u e s t i o n A u d i o C l e a n u p T e s t s . t e s t _ d e l e t i n g _ q u e s t i o n _ r e m o v 
 
 e s _ a u d i o _ f i l e _ o n _ c o m m i t )   . . .   o k 
 
 t e s t _ r o l l e d _ b a c k _ d e l e t e _ p r e s e r v e s _ a u d i o _ f i l e   ( e x a m s . t e s t s . Q u e s t i o n A u d i o C l e a n u p T e s t s . t e s t _ r o l l e d _ b a c k _ d e l e t e _ p r e s e r v e s _ a 
 
 u d i o _ f i l e )   . . .   o k 
 
 t e s t _ u p d a t i n g _ q u e s t i o n _ a u d i o _ r e m o v e s _ o l d _ f i l e _ a n d _ k e e p s _ n e w _ f i l e   ( e x a m s . t e s t s . Q u e s t i o n A u d i o C l e a n u p T e s t s . t e s t _ u p d a t i n g _ q 
 
 u e s t i o n _ a u d i o _ r e m o v e s _ o l d _ f i l e _ a n d _ k e e p s _ n e w _ f i l e )   . . .   o k 
 
 t e s t _ g e t _ f o r b i d s _ n o n _ i n s t r u c t o r _ a n d _ w r o n g _ b r a n c h   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ g e t _ f o r b i d s _ n o n _ i n s t r 
 
 u c t o r _ a n d _ w r o n g _ b r a n c h )   . . .   o k 
 
 t e s t _ g e t _ r e s e t s _ m o d u l e _ s c o r e s _ a f t e r _ l a t e s t _ e v a l u a t i o n   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ g e t _ r e s e t s _ m o d u l 
 
 e _ s c o r e s _ a f t e r _ l a t e s t _ e v a l u a t i o n )   . . .   o k 
 
 t e s t _ g e t _ r e t u r n s _ l a t e s t _ m o d u l e _ s c o r e s _ a n d _ a n s w e r _ f a l l b a c k   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ g e t _ r e t u r n s _ 
 
 l a t e s t _ m o d u l e _ s c o r e s _ a n d _ a n s w e r _ f a l l b a c k )   . . .   o k 
 
 t e s t _ p o s t _ c r e a t e s _ h i s t o r y _ c o m p u t e s _ a v e r a g e _ a n d _ u p d a t e s _ p r o f i l e   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ p o s t _ c r 
 
 e a t e s _ h i s t o r y _ c o m p u t e s _ a v e r a g e _ a n d _ u p d a t e s _ p r o f i l e )   . . .   o k 
 
 t e s t _ p o s t _ v a l i d a t i o n _ e r r o r s _ d o _ n o t _ c r e a t e _ e v a l u a t i o n   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ p o s t _ v a l i d a t i o n _ e 
 
 r r o r s _ d o _ n o t _ c r e a t e _ e v a l u a t i o n )   . . .   o k 
 
 t e s t _ p r o f i l e _ s a v e _ f a i l u r e _ r o l l s _ b a c k _ e v a l u a t i o n   ( e x a m s . t e s t s . S t u d e n t L e v e l E v a l u a t i o n A p i T e s t s . t e s t _ p r o f i l e _ s a v e _ f a i l u r e _ r 
 
 o l l s _ b a c k _ e v a l u a t i o n )   . . .   o k 
 
 t e s t _ c o m b i n e s _ o w n _ r e s u l t s _ w i t h _ s t a t u s e s _ a n d _ n e w e s t _ f i r s t   ( e x a m s . t e s t s . S t u d e n t O w n E v a l u a t i o n L i s t A p i T e s t s . t e s t _ c o m b i n e s _ o w 
 
 n _ r e s u l t s _ w i t h _ s t a t u s e s _ a n d _ n e w e s t _ f i r s t )   . . .   o k 
 
 t e s t _ o m i t s _ p e n d i n g _ u n g r a d e d _ a n d _ o t h e r _ s t u d e n t _ r e c o r d s   ( e x a m s . t e s t s . S t u d e n t O w n E v a l u a t i o n L i s t A p i T e s t s . t e s t _ o m i t s _ p e n d i n g _ 
 
 u n g r a d e d _ a n d _ o t h e r _ s t u d e n t _ r e c o r d s )   . . .   o k 
 
 t e s t _ r e q u i r e s _ s t u d e n t _ a u t h e n t i c a t i o n   ( e x a m s . t e s t s . S t u d e n t O w n E v a l u a t i o n L i s t A p i T e s t s . t e s t _ r e q u i r e s _ s t u d e n t _ a u t h e n t i c a t i o n 
 
 )   . . .   o k 
 
 
 
 - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - 
 
 R a n   1 3 6   t e s t s   i n   1 8 1 . 5 0 8 s 
 
 
 
 O K 
 
 D e s t r o y i n g   t e s t   d a t a b a s e   f o r   a l i a s   ' d e f a u l t '   ( ' t e s t _ t o m e r _ d b ' ) . . . 
 
 
 
     A p p l y i n g   t o k e n _ b l a c k l i s t . 0 0 1 3 _ a l t e r _ b l a c k l i s t e d t o k e n _ o p t i o n s _ a n d _ m o r e . . .   O K 
 
 S y s t e m   c h e c k   i d e n t i f i e d   n o   i s s u e s   ( 0   s i l e n c e d ) . 
 
 
```
