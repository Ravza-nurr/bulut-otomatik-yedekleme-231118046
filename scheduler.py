import time
import schedule
from backup import run_backup

INTERVAL_MINUTES = 1  # Normal kullanımda 60 (saatlik) veya 1440 (günlük) yapılabilir


def job():
    print(f"\n[ZAMANLAYICI] Otomatik yedekleme başlatılıyor...")
    run_backup()


def start_scheduler(interval_minutes: int = INTERVAL_MINUTES):
    print(f"[ZAMANLAYICI] Otomatik yedekleme servisi başlatıldı.")
    print(f"[ZAMANLAYICI] Periyot: Her {interval_minutes} dakikada bir (Durdurmak için Ctrl+C)")

    # Başlangıçta bir kez hemen yedek al
    job()

    schedule.every(interval_minutes).minutes.do(job)

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[ZAMANLAYICI] Servis kullanıcı tarafından durduruldu.")


if __name__ == "__main__":
    start_scheduler()
