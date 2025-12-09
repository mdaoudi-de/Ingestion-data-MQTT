import csv
import json
import re
import time
from pathlib import Path

RAW_FILE = Path("data/raw/mqtt_raw.log")
OUT_FILE = Path("data/prepared/sensors_prepared.csv")


def strip_ansi(text):
    """Supprime les codes ANSI comme \u001b[0;36m."""
    return re.sub(r"\x1B\[[0-9;]*[mK]", "", text)


def extract_home_energy(payload_clean):
    """Extrait sensor_type, value, unit à partir d'une ligne 'HOME Energy ...'."""
    label_match = re.search(r"'HOME Energy ([^']+)'", payload_clean)
    if not label_match:
        return None, None, None

    label = label_match.group(1).strip()

    SENSOR_MAP = {
        "Voltage": ("voltage", "V"),
        "Current": ("current", "A"),
        "Power": ("power", "W"),
        "Daily Energy": ("energy_daily", "kWh"),
        "Total Energy": ("energy_total", "kWh"),
        "Frequency": ("frequency", "Hz"),
        "Power Factor": ("power_factor", ""),
    }

    if label not in SENSOR_MAP:
        return None, None, None

    sensor_type, default_unit = SENSOR_MAP[label]

    val_match = re.search(r"Sending state\s+([-+]?\d*\.?\d+)", payload_clean)
    if not val_match:
        return None, None, None

    value = float(val_match.group(1))

    unit_match = re.search(
        r"Sending state\s+[-+]?\d*\.?\d+\s*([A-Za-z%]+)", payload_clean
    )
    unit = unit_match.group(1) if unit_match else default_unit

    return sensor_type, value, unit


def process_line(line, writer):
    """Transforme UNE ligne RAW en UNE ligne PREPARED si on sait la traiter."""
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return

    ts = rec.get("ts_utc")
    topic = rec.get("topic")
    payload = rec.get("payload", "")

    if not ts or not topic:
        return

    # Topic température
    if topic == "airtracker-93411/temperature":
        try:
            value = float(payload)
        except ValueError:
            return

        writer.writerow([ts, topic, "temperature", value, "°C"])
        return

    # Topic énergie debug
    if topic == "pleum/energy/debug":
        clean = strip_ansi(payload)
        sensor_type, value, unit = extract_home_energy(clean)
        if sensor_type is None:
            return

        writer.writerow([ts, topic, sensor_type, value, unit])


def main():
    if not RAW_FILE.exists():
        print(f"❌ Fichier RAW introuvable : {RAW_FILE}")
        return

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    print("✔ Nettoyage LIVE démarré.")
    print("➡ Ctrl+C pour arrêter.\n")

    with OUT_FILE.open("w", encoding="utf-8", newline="") as fout:
        writer = csv.writer(fout, delimiter=";")
        writer.writerow(["ts_utc", "topic", "sensor_type", "value", "unit"])

        with RAW_FILE.open("r", encoding="utf-8") as fin:
            fin.seek(0, 0)  # on peut aussi commencer au début du fichier

            try:
                while True:
                    line = fin.readline()
                    if not line:
                        time.sleep(0.2)
                        continue

                    process_line(line.strip(), writer)
            except KeyboardInterrupt:
                print("\n⛔ Arrêt du nettoyage live.")
                print(f"✔ Fichier PREPARED : {OUT_FILE}")


if __name__ == "__main__":
    main()
