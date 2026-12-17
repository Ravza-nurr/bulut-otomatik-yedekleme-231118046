import sqlite3
from datetime import datetime

DB_PATH = "uygulama.db"


def create_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kayitlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            baslik TEXT NOT NULL,
            aciklama TEXT,
            olusturma_tarihi TEXT NOT NULL
        )
    """)

    ornek_veriler = [
        ("Müşteri Listesi", "Aktif 120 kayıt içerir.", datetime.now().isoformat()),
        ("Sipariş Özeti", "Aralık ayı satış verileri.", datetime.now().isoformat()),
        ("Sistem Logları", "Uygulama başlangıç doğrulaması.", datetime.now().isoformat()),
    ]

    cursor.executemany(
        "INSERT INTO kayitlar (baslik, aciklama, olusturma_tarihi) VALUES (?, ?, ?)",
        ornek_veriler,
    )

    conn.commit()
    conn.close()
    print(f"[BAŞARILI] '{DB_PATH}' oluşturuldu ve örnek veriler eklendi.")


if __name__ == "__main__":
    create_db()
