# Bulut Tabanlı Otomatik Yedekleme Servisi (AWS S3)

**Ders:** Bulut Bilişim  
**Proje No:** 4 - Otomatik Yedekleme Servisi  
**Öğrenci No:** 231118046  

## Proje Amacı
Yerel sistemdeki veritabanı ve kritik dosyaların belirlenen zaman aralıklarında otomatik olarak sıkıştırılıp AWS S3 nesne depolama servisine yedeklenmesi, eski yedeklerin S3 Yaşam Döngüsü (Lifecycle) kuralları ile otomatik temizlenmesi ve ihtiyaç halinde yedeklerin bütünlük doğrulaması (SHA-256) yapılarak geri yüklenmesi.

## Kullanılan Teknolojiler
- **Programlama Dili:** Python 3
- **Bulut Depolama:** Amazon Web Services (AWS) S3
- **Bulut SDK:** Boto3
- **Güvenlik:** AWS IAM (En Az Yetki Prensibi), `.env` gizli anahtar yönetimi, S3 Block Public Access

## Kurulum Adımları
1. Depoyu klonlayın:
   ```bash
   git clone <REPO_LINKI>
   cd bulut-otomatik-yedekleme-231118046