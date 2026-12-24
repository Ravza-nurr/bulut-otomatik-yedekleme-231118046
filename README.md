# Otomatik Yedekleme Servisi

**Bulut Bilişim Dersi – Proje 4 Raporu**  
**Öğrenci:** Ravza Nur Duran – 231118046  
**Teknolojiler:** Python · SQLite · AWS S3 · IAM · Boto3 · SHA-256 · Schedule  
**GitHub Deposu:** https://github.com/Ravza-nurr/bulut-otomatik-yedekleme-231118046  

> 📄 **PDF Raporu:** [Otomatik_Yedekleme_Servisi_Raporu.pdf](./Otomatik_Yedekleme_Servisi_Raporu.pdf)  
> 🎥 **Proje Tanıtım Videosu:** [YouTube üzerinden izle](https://youtu.be/GXbCU1QNDqg)

---

## 1. Giriş ve Projenin Amacı

### 1.1. Problem Tanımı

Modern yazılım sistemlerinde verilerin sürekliliği, gizliliği ve bütünlüğü, sistem güvenilirliğinin temel belirleyicilerindendir. Verilerin yalnızca yerel diskte veya tek bir fiziksel ortamda saklanması; donanım arızası, işletim sistemi çökmesi, hatalı silme veya üzerine yazma, doğal afet ve fidye yazılımı (ransomware) gibi tehditler karşısında geri dönüşü olmayan veri kaybı riski doğurur.

Manuel yedekleme insan hatasına açıktır ve düzenli aralıklarla uygulanması güçtür; kontrolsüz biriken eski yedekler yerel ve uzak depolamada kapasite ve maliyet artışına yol açar. Yedeklerin bozulmadan saklandığının doğrulanmaması ise geri yüklemenin gerçek bir veri kaybı anında başarısız olmasına neden olabilir. Bu nedenle periyodik olarak buluta yedek alan, bütünlüğü kriptografik özetlerle doğrulayan ve süresi dolan arşivleri otomatik temizleyen bir mimariye ihtiyaç vardır.

### 1.2. Amaç ve Kapsam

Projenin amacı, yerel bir veritabanının belirlenen aralıklarla sıkıştırılarak Amazon Web Services (AWS) S3 nesne depolama servisine yedeklenmesi, eski yedeklerin yaşam döngüsü kurallarıyla (Lifecycle Rules) silinmesi ve gerektiğinde bütünlük doğrulamasıyla geri yüklenmesidir. Sistem, uçtan uca bir yedekleme ve felaket kurtarma (disaster recovery) akışını kapsar. Temel hedefler şunlardır:

- **Yedekleme ve sıkıştırma:** SQLite3 veritabanının (`uygulama.db`) tarih-saat damgalı ZIP arşivlerine dönüştürülmesi.
- **Otomatik zamanlama:** Sürecin `scheduler.py` ile tanımlı periyotlarda insan müdahalesi olmadan yürütülmesi.
- **Güvenli depolama ve bütünlük:** Arşivlerin herkese açık erişime kapalı bir S3 kovasında saklanması, SHA-256 özetinin nesne metaverisinde tutulması.
- **Yaşam döngüsü ve maliyet:** 7 günlük saklama süresini aşan yedeklerin `eski-yedekleri-sil` kuralıyla sonlandırılması ve bütçe alarmıyla harcamaların izlenmesi.
- **Doğrulanabilir geri yükleme:** `restore.py` ile yedeklerin listelenmesi, seçilen arşivin SHA-256 doğrulamasından geçirilmesi ve veritabanı kayıtlarının okunması.

### 1.3. Kullanılan Teknolojiler ve Bulut Servisleri

Sunucu yönetimi yükünü azaltmak, nesne depolamadaki yerleşik yaşam döngüsü otomasyonundan yararlanmak ve Python üzerinden programatik entegrasyon kurmak için aşağıdaki bileşenler seçilmiştir.

**Tablo 1. Teknolojiler ve görevleri**

| Bileşen | Teknoloji / Servis | Seçim nedeni ve görevi |
| :--- | :--- | :--- |
| Programlama dili | Python 3 | Modüler betik geliştirme; `sqlite3`, `zipfile`, `hashlib` ve `logging` standart kütüphaneleri. |
| Nesne depolama | Amazon S3 | Yüksek dayanıklılık ve ölçeklenebilirlik sunan, sunucu yönetimi gerektirmeyen yönetilen servis. |
| Otomatik temizleme | S3 Lifecycle Rules | Saklama süresi dolan yedek nesnelerinin bulut tarafında silinmesi. |
| Kimlik ve erişim | AWS IAM | Root hesap yerine ayrı bir IAM kullanıcısı (`backup-bot`) ile kimlik doğrulama. |
| Maliyet izleme | AWS Budgets | Aylık 1,00 USD eşikli Zero-Spend Budget uyarısı. |
| Bulut SDK | Boto3 | S3 API işlemleri: `upload_file`, `list_objects_v2`, `head_object`, `download_file`. |
| Zamanlayıcı | `schedule` | Yedekleme betiğini tanımlı dakika/saat periyotlarında tetikleyen hafif kütüphane. |
| Konfigürasyon | `python-dotenv` (`.env`) | Erişim anahtarları ve kova ayarlarının kaynak koddan ayrıştırılması. |
| Test veritabanı | SQLite3 | Yedekleme ve geri yükleme senaryolarındaki dosya tabanlı ilişkisel veritabanı. |
| Sürüm kontrolü | Git ve GitHub | Commit geçmişinin tutulması; `.gitignore` ile gizli dosyaların korunması. |

---

## 2. Sistem Mimarisi

### 2.1. Genel Mimari Tasarım

Servis, yerel istemci katmanı ile AWS bulut altyapısı arasında **gevşek bağlı (loosely coupled)** ve **modüler** bir yapıda kurgulanmıştır. Veri kaynağı, zamanlama, sıkıştırma ve özetleme, kimlik doğrulama, depolama, yaşam döngüsü ve geri yükleme sorumlulukları ayrı bileşenlerdedir. Böylece bir bileşendeki değişiklik (örneğin yerel zamanlayıcının AWS EventBridge ve Lambda ile, SQLite’ın başka bir veritabanıyla değiştirilmesi) diğer katmanları en az düzeyde etkiler.

![AWS S3 tabanlı otomatik yedekleme servisinin mimarisi ve veri akışı](./images/mimari-diyagram.jpg)

*Şekil 1. AWS S3 tabanlı otomatik yedekleme servisinin mimarisi ve veri akışı.*

### 2.2. Mimari Bileşenlerin Görevleri

- **Veri kaynağı (`create_sample_db.py`, `uygulama.db`):** Yedeklenecek iş verisini temsil eder. Betik, `id`, `baslik`, `aciklama` ve `olusturma_tarihi` alanlarına sahip `kayitlar` tablosunu oluşturur ve doğrulama için üç örnek kayıt (*Müşteri Listesi*, *Sipariş Özeti*, *Sistem Logları*) ekler.
- **Zamanlama (`scheduler.py`):** Başlatıldığında ilk yedeği hemen alır, ardından `INTERVAL_MINUTES` aralığıyla yedeklemeyi tekrarlar. Değer, test ve gösterim için 1 dakikadır; üretimde 60 (saatlik) veya 1440 (günlük) yapılabilir. Döngü saniyede bir `schedule.run_pending()` çağırarak CPU tüketimini düşük tutar ve `Ctrl+C` (`KeyboardInterrupt`) ile güvenli biçimde kapanır.
- **Yedekleme ve bütünlük (`backup.py`):** Veritabanını `ZIP_DEFLATED` yöntemiyle `backup_YYYY-MM-DD_HH-MM-SS.zip` adlı arşive dönüştürüp `backups/` dizinine yazar; bu adlandırma kronolojik sıralamayı kolaylaştırır. SHA-256 özetini hesaplar ve arşivi `boto3` ile S3’e yüklerken özeti `ExtraArgs={"Metadata": {"sha256": file_hash}}` parametresiyle nesne metaverisine yazar. Böylece doğrulama için harici bir veritabanı gerekmez. Dosya adı, boyut, süre, özet ve hatalar (`NoCredentialsError`, `ClientError`) `logging` modülüyle UTF-8 olarak `backup_history.log` dosyasına kaydedilir.
- **Kimlik doğrulama ve konfigürasyon (`.env`, AWS IAM):** AWS erişim bilgileri ve kova adı çalışma zamanında yerel `.env` dosyasından okunur; S3 erişimi `backup-bot` kullanıcısıyla sağlanır (bkz. Bölüm 3.3).
- **Depolama ve yaşam döngüsü (S3, Lifecycle Rules):** Arşivler, herkese açık erişimi engellenmiş kovada `backups/` öneki altında saklanır; 7 günü dolduran nesneler kural gereği sonlandırılır (bkz. Bölüm 3.1–3.2).
- **Geri yükleme ve doğrulama (`restore.py`):** `backups/` altındaki nesneleri `list_objects_v2` ile alıp son değiştirilme tarihine göre yeniden eskiye listeler. Seçilen arşivin beklenen özetini `head_object` ile okur, dosyayı `restored/` dizinine indirir ve yerel olarak hesapladığı özetle karşılaştırır. Eşleşme sonrasında arşivi açar ve SQLite kayıtlarının okunabildiğini doğrular. `backup.py` ve `restore.py` içindeki `calculate_sha256()` fonksiyonu, bellek tüketimini sınırlamak için dosyayı 8192 baytlık bloklarla okur.

### 2.3. Uçtan Uca Veri Akışı ve Hata Yönetimi

1. **Tetikleme:** `backup.py` elle çalıştırılır veya `scheduler.py`, `run_backup()` fonksiyonunu çağırır.
2. **Ön kontrol ve paketleme:** `uygulama.db` ve kova yapılandırmasının (`.env`) varlığı doğrulanır; dosya sıkıştırılır.
3. **Bütünlük özeti:** ZIP boyutu ölçülür ve yükleme öncesi referans SHA-256 özeti hesaplanır.
4. **Bulut aktarımı:** Arşiv ve özet metaverisi HTTPS üzerinden `s3://yedekleme-servisi-231118046/backups/` konumuna yüklenir.
5. **Günlükleme:** Süre ve sonuç kaydedilir; kimlik bilgisi veya AWS API hataları yakalanarak kullanıcıya ve günlüğe bildirilir.
6. **Yaşam döngüsü:** S3, yerel uygulamadan bağımsız olarak süresi dolan nesneleri sonlandırır.
7. **Geri yükleme:** `restore.py` seçilen yedeği indirir, özetleri karşılaştırır ve kayıtları doğrular.

---

## 3. Bulut Yapılandırması ve Güvenlik Önlemleri

### 3.1. S3 Kova Yapılandırması ve Erişim Güvenliği

Yedekler için `yedekleme-servisi-231118046` adlı özel (private) kova oluşturulmuş, arşivler Standard depolama sınıfında tutulmuştur. Yanlış izinler nedeniyle verilerin internete açılması riskine karşı **Block all public access** ayarı etkinleştirilmiştir. Bu ayar; erişim kontrol listeleri (ACL), kova politikaları ve erişim noktası politikaları üzerinden herkese açık erişim tanımlanmasını engeller. Yedeklere yalnızca yetkili IAM kimlik bilgileriyle doğrulanmış istemciler erişebilir.

![Kova için Block all public access: On ayarı](./images/block-public-access.png)

*Şekil 2. Kova için “Block all public access: On” ayarı.*

### 3.2. S3 Yaşam Döngüsü Kuralı

Yedeklerin süresiz saklanmasının yaratacağı kapasite ve maliyet artışı, ek bir silme betiği veya sunucu görevi yerine S3’ün yerleşik **Lifecycle Configuration** özelliğiyle yönetilmiştir.

**Tablo 2. `eski-yedekleri-sil` kuralının yapılandırması**

| Parametre | Değer | Açıklama |
| :--- | :--- | :--- |
| Kural adı (Rule name) | `eski-yedekleri-sil` | Eski yedeklerin temizlenmesi. |
| Durum (Status) | Enabled | Kural etkindir. |
| Kapsam (Scope) | Entire bucket | Kovadaki tüm nesneler. |
| Güncel sürüm eylemi | Expires (7 gün) | Oluşturulmadan 7 gün sonra süre sonu silme. |
| Eski sürüm / çok parçalı yükleme | Tanımlanmadı (-) | Sürümleme ve parçalı yükleme temizliği kapsam dışıdır. |

Yaşam döngüsü kuralları günde bir kez eşzamansız çalışır; 7 günü dolduran nesne sonraki değerlendirme döngüsünde sonlandırılır. Depolama sınıfı geçişi (transition) yerine süre sonu silme (expiration) seçildiğinden, konsoldaki 128 KB’lık varsayılan geçiş eşiği küçük arşivlerin silinmesini etkilemez.

![Etkin durumdaki eski-yedekleri-sil yaşam döngüsü kuralı](./images/lifecycle-rules.png)

*Şekil 3. Etkin durumdaki `eski-yedekleri-sil` yaşam döngüsü kuralı.*

### 3.3. IAM ve Gizli Anahtar Güvenliği

- **Root hesap izolasyonu:** Yedekleme ve geri yüklemede Root hesap kullanılmamış; programatik erişim anahtarlı ayrı `backup-bot` IAM kullanıcısı oluşturulmuştur. Test ortamında bu kullanıcıya `AmazonS3FullAccess` politikası atanmıştır. Üretimde en az yetki (least privilege) ilkesi gereği politika yalnızca hedef kova ve `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` eylemleriyle sınırlandırılmalıdır.
- **Ortam değişkenleri:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` ve `AWS_S3_BUCKET_NAME` koda sabit olarak yazılmamış, `python-dotenv` ile `.env` dosyasından okunmuştur.
- **Sürüm kontrol güvenliği:** `.env`, `venv/`, `backups/`, `restored/`, `*.zip`, `*.tar.gz`, `*.db` ve `*.log` girdileri `.gitignore` dosyasına eklenmiştir.
- **Aktarım güvenliği ve bütünlük:** `boto3` API istekleri HTTPS (TLS) üzerinden yürütülür; SHA-256 özeti aktarım ve depolamadaki bozulmaların saptanmasını sağlar.
- **Harcama güvenliği:** Hatalı döngü veya beklenmedik kullanıma karşı aylık 1,00 USD eşikli **My Zero-Spend Budget** uyarısı tanımlanmıştır.

---

## 4. Kurulum ve Uygulama Kod Yapısı

### 4.1. Proje Dizin Yapısı ve Modüller

Uygulama, her biri tek sorumluluğa odaklanan betiklerden oluşur. Proje kök dizini `bulut-otomatik-yedekleme-231118046/` yapısındadır.

**Tablo 3. Dosya ve klasörlerin görevleri**

| Dosya / klasör | Konum | Görev ve işlev |
| :--- | :--- | :--- |
| `create_sample_db.py` | GitHub | `kayitlar` tablosunu ve 3 örnek kaydı oluşturur. |
| `backup.py` | GitHub | Sıkıştırma, SHA-256 özetleme, S3’e yükleme ve günlükleme. |
| `restore.py` | GitHub | S3 listeleme, indirme, özet karşılaştırma ve veritabanı doğrulama. |
| `scheduler.py` | GitHub | İlk yedeği hemen alır, ardından periyodik olarak tekrarlar. |
| `requirements.txt` | GitHub | `boto3`, `python-dotenv` ve `schedule` bağımlılıkları. |
| `.gitignore` | GitHub | Gizli ve geçici dosyaları Git dışında tutar. |
| `README.md` | GitHub | Mimari diyagram, kurulum ve rapor özeti. |
| `.env` | Yerel | AWS erişim anahtarları ve ayarlar. |
| `uygulama.db` | Yerel | Örnek SQLite3 veritabanı. |
| `backups/`, `restored/` | Yerel | Üretilen ZIP arşivleri ve S3’ten geri yüklenen dosyalar. |
| `backup_history.log` | Yerel | Tarih damgalı işlem günlükleri. |

### 4.2. Kurulum ve Çalıştırma Adımları

Projeyi temiz bir ortamda kurmak için önce depo klonlanır, sanal ortam oluşturulur ve bağımlılıklar yüklenir:

```bash
git clone https://github.com/Ravza-nurr/bulut-otomatik-yedekleme-231118046.git
cd bulut-otomatik-yedekleme-231118046
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Linux / macOS
pip install -r requirements.txt
```

Ardından proje kök dizininde, kişisel AWS kimlik ve kova bilgilerini içeren `.env` dosyası hazırlanır:

```env
AWS_ACCESS_KEY_ID=<AWS_ACCESS_KEY_ID>
AWS_SECRET_ACCESS_KEY=<AWS_SECRET_ACCESS_KEY>
AWS_REGION=eu-central-1
AWS_S3_BUCKET_NAME=yedekleme-servisi-231118046
```

Son olarak test veritabanı oluşturulur ve servisler çalıştırılır:

```bash
python create_sample_db.py   # Örnek veritabanını oluşturur
python backup.py             # Manuel yedek alır ve S3'e yükler
python scheduler.py          # Zamanlanmış yedeklemeyi başlatır
python restore.py            # Yedekleri listeler, indirir, doğrular
```

### 4.3. Sürüm Kontrolü ve Geliştirme Süreci

Düzenli commit geçmişi gereksinimi doğrultusunda proje mantıksal aşamalarla GitHub’a aktarılmıştır:

1. **İlk iskelet ve güvenlik (`3cae009`):** Klasör yapısı, `.gitignore`, `requirements.txt`, taslak `README.md`.
2. **Veritabanı ve yedekleme motoru (`4f7681d`):** `create_sample_db.py`, SHA-256 destekli `backup.py` ve ilk S3 yükleme doğrulaması.
3. **Geri yükleme ve zamanlayıcı (`676bb08`):** `restore.py` ve `scheduler.py` geliştirme ve testi.
4. **Dokümantasyon finali:** Mermaid mimari diyagramı, performans tablosu, maliyet analizi ve yapay zekâ beyanını içeren `README.md`.

---

## 5. Test Senaryoları ve Ölçüm Sonuçları

Testler; manuel yedekleme, zamanlanmış yedekleme ve geri yükleme doğrulama senaryolarından oluşur. 17 ve 23 Aralık 2026 oturumlarının sonuçları **önceki testlerdir**. 24 Aralık 2026’da yalnızca manuel yedekleme testi yinelenmiştir.

### 5.1. Güncel Manuel Yedekleme Testi (24 Aralık 2026)

Test, öğrencinin kendi bilgisayarında gerçekleştirilmiştir.

**Tablo 4. 24 Aralık 2026 manuel yedekleme sonucu**

| Ölçüt | Sonuç |
| :--- | :--- |
| ZIP dosyası | `backup_2026-12-24_13-43-09.zip` |
| Boyut | 0,58 KB |
| SHA-256 | `1f8b48553d3df248c73abbaf4586ac7f5663c4bd67a9400302b9e59f17b17968` |
| AWS S3 yüklemesi | Başarılı |
| İşlem süresi | 0,99 saniye |

### 5.2. Önceki Manuel Yedekleme Testi (23 Aralık 2026)

`python backup.py` komutuyla 0,60 KB boyutunda `backup_2026-12-23_21-51-15.zip` arşivi üretilmiş, `6911abc3dd205f2474d778cc4762a3d468287622cc97576df62d19ccdc8f83ce` özetiyle işaretlenerek 1,23 saniyede S3’e başarıyla yüklenmiştir.

![23 Aralık 2026 manuel yedekleme ve S3 yükleme terminal çıktısı](./images/backup-terminal.png)

*Şekil 4. 23 Aralık 2026 manuel yedekleme ve S3 yükleme terminal çıktısı.*

### 5.3. Otomatik Zamanlanmış Yedekleme Testi (23 Aralık 2026)

`INTERVAL_MINUTES = 1` ile başlatılan servis ilk yedeği hemen almış, ardından birer dakikalık aralıklarla müdahalesiz yedeklemeye devam etmiştir. Üç ardışık otomatik çalışmanın süreleri 0,70, 0,96 ve 0,98 saniyedir (ortalama 0,88 sn) ve aynı günkü manuel yüklemeden (1,23 sn) kısadır. Ağ gecikmesindeki değişimler ile DNS çözümleme ve TLS bağlantı kurulum maliyetlerindeki azalma olası nedenlerdir; bu etkiler ayrıca ölçülmemiştir.

![scheduler.py ile 1 dakika arayla alınan üç yedek (23 Aralık 2026)](./images/scheduler-terminal.png)

*Şekil 5. `scheduler.py` ile 1 dakika arayla alınan üç yedek (23 Aralık 2026).*

### 5.4. Geri Yükleme ve Bütünlük Doğrulama Testi (23 Aralık 2026)

`restore.py`, `backups/` altındaki 4 arşivi yeniden eskiye listelemiş ve o anda en güncel olan `backup_2026-12-23_21-51-15.zip` seçilmiştir. `head_object` ile okunan beklenen SHA-256 değeri, indirilen arşivden hesaplanan değerle birebir eşleşmiştir. Arşiv `restored/` dizinine çıkarılmış ve 3 kaydın tamamının (*Müşteri Listesi*, *Sipariş Özeti*, *Sistem Logları*) okunabildiği doğrulanmıştır.

Listedeki `18:51:16` ile dosya adındaki `21-51-15` arasındaki yaklaşık 3 saatlik fark, dosya adının yerel saate (`UTC+03:00`), `boto3`’ün döndürdüğü `LastModified` alanının `UTC`’ye göre üretilmesinden kaynaklanır.

![restore.py ile listeleme, SHA-256 doğrulaması ve SQLite3 kayıt kontrolü (23 Aralık 2026)](./images/restore-terminal.png)

*Şekil 6. `restore.py` ile listeleme, SHA-256 doğrulaması ve SQLite3 kayıt kontrolü (23 Aralık 2026).*

### 5.5. Performans ve Doğrulama Özeti

**Tablo 5. Test sonuçları (17–24 Aralık 2026)**

| Test senaryosu | Dosya adı | Boyut | Süre | Durum |
| :--- | :--- | :--- | :--- | :--- |
| Manuel (17.12) | `backup_2026-12-17_09-40-12.zip` | 0,60 KB | 1,91 sn | Başarılı |
| Otomatik (17.12) | `backup_2026-12-17_09-42-32.zip` | 0,60 KB | 2,41 sn | Başarılı |
| Manuel (23.12) | `backup_2026-12-23_21-51-15.zip` | 0,60 KB | 1,23 sn | Başarılı |
| Otomatik 1 (23.12) | `backup_2026-12-23_21-52-19.zip` | 0,60 KB | 0,70 sn | Başarılı |
| Otomatik 2 (23.12) | `backup_2026-12-23_21-53-20.zip` | 0,60 KB | 0,96 sn | Başarılı |
| Otomatik 3 (23.12) | `backup_2026-12-23_21-54-21.zip` | 0,60 KB | 0,98 sn | Başarılı |
| Geri yükleme (23.12) | `backup_2026-12-23_21-51-15.zip` | 0,60 KB | Ölçülmedi* | Başarılı (3/3 kayıt) |
| Manuel (24.12) | `backup_2026-12-24_13-43-09.zip` | 0,58 KB | 0,99 sn | Başarılı |

*\*`restore.py` içinde süre sayacı bulunmadığından geri yükleme süresi kaydedilmemiştir.*

17 Aralık değerleri terminal kayıtlarından, 23 Aralık değerleri ekran çıktılarından alınmıştır. 17–23 Aralık arasındaki süresi ölçülen 6 yüklemenin ortalaması **1,37 sn** (en düşük 0,70; en yüksek 2,41 sn) olup 24 Aralık ölçümü bu ortalamaya dahil değildir. Bu altı arşivin boyutu 611 B (yaklaşık 0,60 KB), SHA-256 özeti ise `6911abc3dd205f2474d778cc4762a3d468287622cc97576df62d19ccdc8f83ce` olarak özdeştir; `uygulama.db` içeriği ve değiştirilme zamanı bu testler arasında değiştirilmemiştir. Sonuç, bu koşullarda sıkıştırma ve özetleme hattının deterministik çalıştığını göstermektedir. 24 Aralık arşivinin boyutu ve özeti farklıdır.

---

## 6. Bulut Konsol Kanıtları ve Maliyet Analizi

### 6.1. S3 Konsol Doğrulaması

23 Aralık oturumundan önce, 21 Aralık 2026’da alınan konsol görüntüsünde 17 Aralık tarihli iki arşiv Standard sınıfında, 611,0 B boyutunda ve `UTC+03:00` saatiyle görülmektedir.

![backups/ altındaki yedek arşivlerinin konsol görünümü (21 Aralık 2026)](./images/s3-buckets.png)

*Şekil 7. `backups/` altındaki yedek arşivlerinin konsol görünümü (21 Aralık 2026).*

### 6.2. Bütçe Uyarısı ve Harcama Özeti

Beklenmedik maliyetleri izlemek için AWS Billing and Cost Management altında aylık maliyet bütçesi (Cost budget) tanımlanmıştır: limit **1,00 USD** (başlangıç `2026-12-01`), gerçekleşen harcama **0,00 USD** (`%0,00`), Health status: **Healthy**, Thresholds: **OK**. Ekran görüntüsünde bildirim e-postası doğrulama durumu “0/1 email verified” olarak görünmektedir.

![My Zero-Spend Budget uyarısı ve harcama durumu](./images/zero-spend-budget.png)

*Şekil 8. My Zero-Spend Budget uyarısı ve harcama durumu.*

### 6.3. Maliyet Analizi ve Kapasite Projeksiyonu

Temmuz 2025’te güncellenen AWS Free Tier modelinde yeni hesaplara, 12 aylık ücretsiz kota yerine 6 ay geçerli ücretsiz plan (Free Plan) ve başlangıçta 100 USD (platform görevleriyle 200 USD’ye kadar) kredi tanımlanmaktadır. 17–23 Aralık testlerinde S3’e gönderilen 7 arşiv (süresi ölçülen 6 yükleme ve ayrıca `backup_2026-12-23_21-50-49.zip`) yaklaşık 4,18 KB’dir. Anılan bütçe görüntüsünde harcama 0,00 USD’dir.

Üretim ölçeği için `eu-central-1` (Frankfurt) S3 Standard liste fiyatı (0,0245 USD/GB-ay) esas alınarak 7 günlük kuralın olduğu ve olmadığı senaryolar karşılaştırılmıştır.

**Tablo 6. Depolama projeksiyonu ve tahmini aylık maliyet**

| Günlük sıkıştırılmış yedek | 7 günlük kuralla depolama | Aylık maliyet (kural var) | 1 yıl sonunda depolama (kural yok) | Aylık maliyet (kural yok) |
| :--- | :--- | :--- | :--- | :--- |
| ~0,60 KB (test) | ~4,18 KB (7 arşiv) | $0,00 | ~0,21 MB (365 arşiv) | $0,00 |
| 100 MB | 0,70 GB | $0,02 | 36,50 GB | $0,89 |
| 1 GB | 7,00 GB | $0,17 | 365,00 GB | $8,94 |
| 10 GB | 70,00 GB | $1,72 | 3.650,00 GB | $89,43 |

Tutarlar yalnızca depolama kapasitesine dayalı tahminlerdir. API istek ücretleri (`us-east-1` referansıyla 1.000 PUT/LIST için 0,005 USD, 1.000 GET için 0,0004 USD) günlük yedeklemede ihmal edilebilir; DELETE ve yaşam döngüsü silme işlemleri ücretsizdir. Uzun süreli arşivlemede S3 Standard-IA (0,0135 USD/GB-ay) veya Glacier sınıfları tasarruf sağlayabilir. 1 yıl sonunda 7 günlük kural, depolama hacmini ve aylık depolama maliyetini yaklaşık 52 kat (365/7 ≈ 52,14) azaltarak doğrusal artışı önler.

---

## 7. Sonuç ve Geliştirme Önerileri

### 7.1. Genel Değerlendirme ve Kazanımlar

Proje 4 kapsamında zamanlanmış yedekleme, S3’e aktarım ve geri yüklemede SHA-256 ile veritabanı doğrulaması geliştirilmiş ve önceki testlerde uçtan uca çalıştırılmıştır. Yaşam döngüsü kuralı yapılandırılıp etkinleştirilmiştir; bu raporda bir nesnenin kural tarafından silindiğine ilişkin gözlem yer almamaktadır. 24 Aralık’ta manuel yedekleme yeniden doğrulanmıştır.

- **Bulut depolama ve otomasyon:** `boto3` ile S3 API’lerinin programatik yönetimi ve yaşam döngüsüyle saklama süresi tanımlanması.
- **Güvenlik ve anahtar yönetimi:** Block all public access, ayrı IAM kullanıcısı ve `.env` + `.gitignore` ile anahtarların koddan ayrılması.
- **Doğrulanabilir kurtarma:** Önceki testte indirilen yedeğin kriptografik kontrolü ve veritabanı okuma doğrulaması.
- **Maliyet kontrolü:** Yaşam döngüsü kuralı ve bütçe alarmı; bütçe görüntüsünde harcama 0,00 USD.

### 7.2. Sınırlılıklar ve Gelecek Geliştirme Önerileri

- **Kalıcı zamanlama:** `scheduler.py` istemci bilgisayarın açık kalmasına bağlıdır; `cron`, Windows Görev Zamanlayıcı veya AWS EventBridge ve Lambda kullanılabilir.
- **En az yetki:** `AmazonS3FullAccess` yerine Bölüm 3.3’te belirtilen sınırlı IAM politikası tanımlanmalıdır.
- **Şifreleme:** Hassas veriler için yükleme öncesi istemci tarafında AES-256 veya AWS KMS ile ek şifreleme katmanı sağlanabilir.
- **İzleme ve bildirim:** Yedekleme hatası veya özet uyuşmazlığında Amazon SNS ya da e-posta bildirimi; `restore.py`’ye süre ölçümü ve günlükleme eklenebilir.
- **Veritabanı desteği:** PostgreSQL (`pg_dump`) ve MySQL (`mysqldump`) desteği eklenebilir; büyük veritabanlarında artımlı yedekleme ağ kullanımını düşürebilir.
- **Teslim sonrası temizlik:** Değerlendirme tamamlandıktan sonra `backup-bot` erişim anahtarı silinecek, S3 kovası boşaltılıp kaldırılacaktır.

---

## 8. Yapay Zekâ Kullanım Beyanı

Ders teslim ilkeleri doğrultusunda, projenin geliştirme ve raporlama sürecinde **Google Gemini** yapay zekâ asistanından şu aşamalarda destek alınmıştır:

- **Mimari planlama ve teknoloji seçimi:** Proje 4 gereksinimlerine uygun mimarinin (AWS S3, IAM, Lifecycle Rules, `boto3`) belirlenmesi ve geliştirme adımlarının planlanması.
- **Kod tasarımı ve dokümantasyon:** Dört Python betiğinin kod iskeletleri, Mermaid mimari diyagramı ve rapor/README metin taslakları.

Raporun yeniden düzenlenmesi, dilinin sadeleştirilmesi ve Word/PDF biçimine getirilmesinde **Anthropic Claude** yapay zekâ asistanından destek alınmıştır.

AWS hesabı ve bulut kaynaklarının (S3 kovası, yaşam döngüsü kuralı, Block all public access, IAM erişim anahtarı, bütçe) kurulması, yerel ortam kurulumu, testlerin yürütülmesi, ekran görüntülerinin alınması, GitHub commit süreçleri, rapor son kontrolü ve sesli demo anlatımı öğrenci tarafından gerçekleştirilmiştir.

---

## Kaynakça

1. Amazon Web Services. *Amazon Simple Storage Service (S3) User Guide & Pricing Documentation*. Erişim: Aralık 2026.
2. Amazon Web Services. *AWS Free Tier Program & FAQs*. Erişim: Aralık 2026.
3. Amazon Web Services. *AWS Identity and Access Management (IAM) & AWS Budgets Documentation*.
4. Boto3 Documentation. *AWS SDK for Python (Boto3) – S3 Service Reference*.
5. Python Software Foundation. *Python 3 Standard Library Documentation (`sqlite3`, `zipfile`, `hashlib`, `logging`)*.
