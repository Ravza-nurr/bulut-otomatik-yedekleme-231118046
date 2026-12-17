import hashlib
import os
import sqlite3
import zipfile
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION", "eu-central-1")
BUCKET_NAME = os.getenv("AWS_S3_BUCKET_NAME")

RESTORE_DIR = "restored"


def get_s3_client():
    return boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION,
    )


def calculate_sha256(file_path: str) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def list_backups(s3_client):
    response = s3_client.list_objects_v2(Bucket=BUCKET_NAME, Prefix="backups/")
    contents = response.get("Contents", [])
    return sorted(contents, key=lambda x: x["LastModified"], reverse=True)


def verify_sqlite_db(db_path: str):
    if not os.path.exists(db_path):
        print(f"[UYARI] '{db_path}' bulunamadı.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, baslik, aciklama, olusturma_tarihi FROM kayitlar")
    rows = cursor.fetchall()
    conn.close()

    print(f"\n[DOĞRULAMA] Geri yüklenen veritabanında {len(rows)} kayıt bulundu:")
    for row in rows:
        print(f"  - #{row[0]} | {row[1]} | {row[2]}")


def restore_backup():
    if not BUCKET_NAME:
        print("[HATA] .env dosyasında AWS_S3_BUCKET_NAME tanımlı değil.")
        return

    s3_client = get_s3_client()

    try:
        backups = list_backups(s3_client)
    except ClientError as e:
        print(f"[HATA] S3 listeleme hatası: {e}")
        return

    if not backups:
        print("[BİLGİ] S3 bucket içinde henüz yedek bulunmuyor.")
        return

    print("\n--- S3'teki Mevcut Yedekler ---")
    for idx, item in enumerate(backups, start=1):
        size_kb = item["Size"] / 1024
        last_mod = item["LastModified"].strftime("%Y-%m-%d %H:%M:%S")
        print(f"{idx}. {item['Key']} ({size_kb:.2f} KB) - {last_mod}")

    choice = input("\nGeri yüklemek istediğiniz yedeğin numarasını girin (En yeni için 1): ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(backups)):
        print("[HATA] Geçersiz seçim.")
        return

    selected_key = backups[int(choice) - 1]["Key"]
    os.makedirs(RESTORE_DIR, exist_ok=True)
    local_zip_path = os.path.join(RESTORE_DIR, os.path.basename(selected_key))

    print(f"\n[BİLGİ] İndiriliyor -> s3://{BUCKET_NAME}/{selected_key}")
    head = s3_client.head_object(Bucket=BUCKET_NAME, Key=selected_key)
    expected_hash = head.get("Metadata", {}).get("sha256")

    s3_client.download_file(BUCKET_NAME, selected_key, local_zip_path)
    actual_hash = calculate_sha256(local_zip_path)

    print(f"[BİLGİ] Beklenen SHA-256 : {expected_hash}")
    print(f"[BİLGİ] İndirilen SHA-256: {actual_hash}")

    if expected_hash and expected_hash == actual_hash:
        print("[BAŞARILI] Bütünlük doğrulaması geçti! Dosya bozulmamış.")
    else:
        print("[UYARI] SHA-256 eşleşmedi veya metadata bulunamadı!")

    with zipfile.ZipFile(local_zip_path, "r") as zf:
        zf.extractall(RESTORE_DIR)

    restored_db_path = os.path.join(RESTORE_DIR, "uygulama.db")
    print(f"[BAŞARILI] Yedek '{RESTORE_DIR}/' klasörüne çıkarıldı.")
    verify_sqlite_db(restored_db_path)


if __name__ == "__main__":
    restore_backup()

