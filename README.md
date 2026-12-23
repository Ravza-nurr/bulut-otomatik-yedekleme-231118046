# Bulut Tabanlı Otomatik Yedekleme Servisi (AWS S3)

**Ders:** Bulut Bilişim  
**Proje No:** 4 - Otomatik Yedekleme Servisi  
**Öğrenci No:** 231118046  
**GitHub Deposu:** https://github.com/Ravza-nurr/bulut-otomatik-yedekleme-231118046  

---

## 1. Projenin Amacı ve Kapsamı
Bu proje, yerel sistemde bulunan veritabanı (`uygulama.db`) ve kritik dosyaların belirlenen zaman aralıklarında otomatik olarak sıkıştırılıp **Amazon Web Services (AWS) S3** nesne depolama servisine yedeklenmesini sağlar. Sistem; veri bütünlüğünü garanti altına almak için **SHA-256** özet (hash) doğrulaması uygular, eski yedekleri **S3 Yaşam Döngüsü (Lifecycle) kuralları** ile otomatik temizler ve ihtiyaç duyulduğunda yedeklerin buluttan indirilip doğrulanarak geri yüklenmesini (restore) gerçekleştirir.

## 2. Sistem Mimarisi

```mermaid
flowchart LR
    A[Yerel Veritabanı<br/>uygulama.db] --> B[Python Yedekleme Motoru<br/>backup.py]
    S[Zamanlayıcı<br/>scheduler.py] -->|Periyodik Tetikleme| B
    B -->|ZIP Sıkıştırma & SHA-256| C[AWS IAM Kimlik Doğrulama<br/>.env Gizli Anahtar]
    C -->|HTTPS / Boto3| D[(AWS S3 Bucket<br/>Private - Public Access Blocked)]
    D --> E[Lifecycle Kuralı<br/>7 Gün Sonra Otomatik Silme]
    D -->|İndirme & SHA-256 Doğrulama| F[Geri Yükleme Betiği<br/>restore.py]
    F --> G[Doğrulanmış Veritabanı<br/>restored/uygulama.db]
