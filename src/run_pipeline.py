import subprocess
import sys
import time

INGEST_SCRIPT = "src/ingestion/mqtt_ingestion.py"
CLEAN_SCRIPT = "src/cleaning/raw_to_prepared_live.py"

processes = []

def start_script(path: str):
    """Lance un script Python en sous-processus."""
    return subprocess.Popen([sys.executable, path])

def stop_all():
    print("\n⛔ Arrêt des processus...")
    for p in processes:
        try:
            p.terminate()
        except:
            pass
    time.sleep(1)
    print("✔️ Pipeline arrêtée proprement.")
    sys.exit(0)

if __name__ == "__main__":
    print("🚀 Lancement du pipeline (Ingestion puis Cleaning)")
    print("➡️ Ctrl+C pour tout arrêter.\n")

    # 1) Lancer ingestion EN PREMIER
    p_ingest = start_script(INGEST_SCRIPT)
    processes.append(p_ingest)

    # 2) attendre un peu que mqtt_raw.log soit créé
    time.sleep(1.5)

    # 3) Lancer cleaning ensuite
    p_clean = start_script(CLEAN_SCRIPT)
    processes.append(p_clean)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop_all()
