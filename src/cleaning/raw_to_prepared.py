import csv
import json
import re
from pathlib import Path

def strip_ansi(text):
    """Supprime les codes ANSI comme \u001b[0;36m."""
    return re.sub(r'\x1B\[[0-9;]*[mK]', '', text)

def extract_home_energy(payload_clean):
    """
    Extrait:
    - label HOME Energy ...
    - value
    - unit

    Retourne (sensor_type, value, unit) ou (None, None, None)
    """

    # 1) Extraire le label 'HOME Energy ...'
    label_match = re.search(r"'HOME Energy ([^']+)'", payload_clean)
    if not label_match:
        return None, None, None

    label = label_match.group(1).strip()  # ex: "Voltage", "Total Energy"

    # TABLE DE MAPPING → sensor_type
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

    # 2) Extraire la valeur (premier float après "Sending state")
    val_match = re.search(r"Sending state\s+([-+]?\d*\.?\d+)", payload_clean)
    if not val_match:
        return None, None, None

    value = float(val_match.group(1))

    # 3) Extraire l'unité (le mot juste après la valeur)
    # Exemple : "Sending state 235.10001 V"
    unit_match = re.search(r"Sending state\s+[-+]?\d*\.?\d+\s*([A-Za-z%]+)", payload_clean)
    if unit_match:
        unit = unit_match.group(1)
    else:
        unit = default_unit

    return sensor_type, value, unit


def process_raw_to_prepared(raw_path, output_path):
    raw_file = Path(raw_path)
    out_file = Path(output_path)

    if not raw_file.exists():
        print(f"❌ RAW file not found : {raw_path}")
        return

    out_file.parent.mkdir(parents=True, exist_ok=True)

    with raw_file.open("r", encoding="utf-8") as fin, \
         out_file.open("w", encoding="utf-8", newline="") as fout:

        writer = csv.writer(fout, delimiter=";")
        writer.writerow(["ts_utc", "topic", "sensor_type", "value", "unit"])

        for line in fin:
            line = line.strip()
            if not line:
                continue

            try:
                rec = json.loads(line)
            except:
                continue

            ts = rec.get("ts_utc")
            topic = rec.get("topic")
            payload = rec.get("payload", "")

            if not ts or not topic:
                continue

            # TOPIC 1 : TEMPERATURE
            if topic == "airtracker-93411/temperature":
                try:
                    value = float(payload)
                except:
                    continue

                writer.writerow([
                    ts,
                    topic,
                    "temperature",
                    value,
                    "°C"
                ])
                continue

            # TOPIC 2 : ENERGY / DEBUG
            if topic == "pleum/energy/debug":

                # Nettoyage du payload (suppression des codes ANSI)
                clean_payload = strip_ansi(payload)

                # Vérifier si c'est un message HOME Energy
                sensor_type, value, unit = extract_home_energy(clean_payload)

                if sensor_type is None:
                    # On ignore les lignes PZEM AC: ... et autres inutiles
                    continue

                writer.writerow([
                    ts,
                    topic,
                    sensor_type,
                    value,
                    unit
                ])

    print(f"✔️ PREPARED file generated: {output_path}")



if __name__ == "__main__":
    RAW = "data/raw/mqtt_raw.log"
    OUT = "data/prepared/sensors_prepared.csv"

    process_raw_to_prepared(RAW, OUT)
