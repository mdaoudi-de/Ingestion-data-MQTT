import json
from collections import defaultdict
from pathlib import Path

RAW_FILE = Path("data/raw/mqtt_raw.log")
OUTPUT_FILE = Path("analysis/topics_summary.txt")

KEYWORDS = ("temp", "humid", "energy", "power", "solar", "watt", "pv", "volt")

def main():
    if not RAW_FILE.exists():
        print(f"❌ Fichier RAW introuvable : {RAW_FILE}")
        return

    topic_counts = defaultdict(int)
    examples = {}

    with RAW_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            topic = record.get("topic")
            payload = record.get("payload")
            if not topic:
                continue

            topic_counts[topic] += 1

            # garder un exemple de payload
            if topic not in examples and payload:
                examples[topic] = payload

    # On crée le dossier analysis/ si nécessaire
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as out:
        out.write("=== Résumé des topics détectés (capteurs potentiels) ===\n\n")

        # tri : plus fréquents en premier
        for topic, count in sorted(topic_counts.items(), key=lambda x: x[1], reverse=True):
            low = topic.lower()
            if any(k in low for k in KEYWORDS):
                out.write(f"Topic MQTT     : {topic}\n")
                out.write(f"Messages reçus : {count}\n")
                out.write(f"Exemple payload: {examples.get(topic)}\n")
                out.write("-" * 60 + "\n")

    print(f"✔️ Analyse terminée. Résultats disponibles dans : {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
