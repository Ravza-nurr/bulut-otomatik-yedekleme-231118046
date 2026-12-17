import hashlib
import logging
import os
import time
import zipfile
from datetime import datetime

import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv

load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION", "eu-central-1")
BUCKET_NAME = os.getenv("AWS_S3_BUCKET_NAME")

SOURCE_FILE = "uygulama.db"
BACKUP_DIR = "backups"
LOG_FILE = "backup_history.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8",
)


def calculate_sha256(file_path: str) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def create_zip_backup(source_path: str, backup_dir: str) -> str:
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    zip_name = f"backup_{timestamp}.zip"
    zip_path = os.path.join(backup_dir, zip_name)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(source_path, arcname=os.path.basename(source_path))

    return zip_path


def upload_to_s3(file_path: str, s3_key: str, file_hash: str) -> bool:
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION,
    )

    try:
        s3_client.upload_file(
            file_path,
            BUCKET_NAME,
            s3_key,
            ExtraArgs={"Metadata": {"sha256": file_hash}},
        )
        return True
    except NoCredentialsError:
        print("[HATA] AWS kimlik bilgileri bulunamadı. .env dosyasını kontrol edin.")
        logging.error("AWS kimlik bilgileri bulunamadı.")
        return False
    except ClientError as e:
        print(f"[HATA] S3 yükleme hatası: {e}")
        logging.error(f"S3 yükleme hatası: {e}")
        return False


def run_backup() -> bool:
    if not os.path.exists(SOURCE_FILE):
        msg = f"Yedeklenecek dosya bulunamadı: {SOURCE_FILE}"
        print(f"[HATA] {msg}")
        logging.error(msg)
        return False

    if not BUCKET_NAME:
        msg = ".env dosyasında AWS_S3_BUCKET_NAME tanımlı değil."
        print(f"[HATA] {msg}")
        logging.error(msg)
        return False

    start_time = time.time()
    zip_path = create_zip_backup(SOURCE_FILE, BACKUP_DIR)
    file_size_kb = os.path.getsize(zip_path) / 1024
    file_hash = calculate_sha256(zip_path)
    s3_key = f"backups/{os.path.basename(zip_path)}"

    print(f"[BİLGİ] Yedek oluşturuldu: {zip_path} ({file_size_kb:.2f} KB)")
    print(f"[BİLGİ] SHA-256: {file_hash}")
    print(f"[BİLGİ] S3'e yükleniyor -> s3://{BUCKET_NAME}/{s3_key}")

    success = upload_to_s3(zip_path, s3_key, file_hash)
    elapsed = time.time() - start_time

    if success:
        msg = f"BAŞARILI | Dosya: {s3_key} | Boyut: {file_size_kb:.2f} KB | Süre: {elapsed:.2f} sn | SHA256: {file_hash}"
        print(f"[BAŞARILI] {elapsed:.2f} saniyede S3'e yüklendi!")
        logging.info(msg)
        return True

    return False


if __name__ == "__main__":
    run_backup()
