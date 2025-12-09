import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import yaml
import paho.mqtt.client as mqtt


# ---------- Chargement de la configuration ----------

def load_config(config_path: str = "config/mqtt_config.yaml") -> dict:
    """
    Charge le fichier de configuration YAML.
    """
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------- Configuration du logging technique ----------

def setup_logging(technical_log_path: str, level: str = "INFO") -> None:
    """
    Initialise le logging technique (logs/ingestion.log).
    """
    log_file = Path(technical_log_path)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()
        ],
    )


# ---------- Fonction utilitaire pour écrire dans le fichier RAW ----------

def append_raw_log(raw_log_path: str, record: dict) -> None:
    """
    Ajoute un enregistrement JSON (une ligne) dans le fichier RAW.

    record doit contenir au minimum :
    - ts_utc
    - topic
    - payload
    """
    raw_file = Path(raw_log_path)
    raw_file.parent.mkdir(parents=True, exist_ok=True)

    try:
        with raw_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as e:
        logging.error("Erreur lors de l'écriture dans le fichier RAW: %s", e)


# ---------- Callbacks MQTT ----------

def on_connect(client: mqtt.Client, userdata, flags, rc):
    """
    Callback exécuté lors de la connexion au broker.
    """
    if rc == 0:
        logging.info("Connecté au broker MQTT avec succès.")
        
        # On récupère les topics configurés dans mqtt_config.yaml
        config = userdata["config"]
        subscriptions = config.get("subscriptions", [])

        if not subscriptions:
            logging.warning("Aucun topic configuré dans 'subscriptions'.")
            return

        for sub in subscriptions:
            topic = sub.get("topic")
            qos = int(sub.get("qos", 0))

            if topic:
                logging.info(f"Abonnement au topic '{topic}' (QoS={qos})")
                client.subscribe(topic, qos=qos)
            else:
                logging.warning("Topic invalide dans la config.")
    else:
        logging.error(f"Échec de la connexion au broker, rc={rc}")



def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage):
    """
    Callback exécuté à chaque message reçu.
    """
    config = userdata["config"]
    storage_conf = config.get("storage", {})

    raw_log_path = storage_conf.get("raw_log_path", "data/raw/mqtt_raw.log")
    broker_host = config.get("broker", {}).get("host", "unknown_broker")

    # Construction de l'enregistrement RAW
    record = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "topic": msg.topic,
        "payload": msg.payload.decode("utf-8", errors="replace"),
        "qos": msg.qos,
        "retain": msg.retain,
        "broker": broker_host,
    }

    logging.debug("Message reçu sur %s: %s", msg.topic, record["payload"])

    append_raw_log(raw_log_path, record)


def on_disconnect(client: mqtt.Client, userdata, rc):
    """
    Callback exécuté lors de la déconnexion du broker.
    """
    logging.info("Déconnecté du broker (rc=%s).", rc)


# ---------- Fonction principale ----------

def main():
    # 1) Charger la configuration
    config = load_config()

    broker_conf = config.get("broker", {})
    logging_conf = config.get("logging", {})
    storage_conf = config.get("storage", {})

    # 2) Initialiser le logging technique
    setup_logging(
        technical_log_path=logging_conf.get("technical_log_path", "logs/ingestion.log"),
        level=logging_conf.get("level", "INFO"),
    )

    logging.info("Démarrage du script d'ingestion MQTT.")

    # 3) Création du client MQTT
    client = mqtt.Client(
        client_id=broker_conf.get("client_id", ""),
        clean_session=broker_conf.get("clean_session", True),
    )

    # On passe la config dans userdata pour y accéder dans les callbacks
    client.user_data_set({"config": config})

    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    # TLS désactivé pour ce TP (configurable)
    tls_enabled = broker_conf.get("tls_enabled", False)
    if tls_enabled:
        # Ici tu pourrais activer TLS si besoin (certificats, etc.)
        logging.info("TLS activé (non configuré dans ce TP).")

    # 4) Connexion au broker
    host = broker_conf.get("host", "localhost")
    port = int(broker_conf.get("port", 1883))
    keepalive = int(broker_conf.get("keepalive", 60))

    logging.info("Connexion au broker MQTT %s:%d ...", host, port)
    client.connect(host, port, keepalive)

    # 5) Boucle réseau bloquante
    try:
        logging.info("Entrée dans la boucle MQTT (Ctrl+C pour arrêter).")
        client.loop_forever()
    except KeyboardInterrupt:
        logging.info("Arrêt demandé par l'utilisateur (Ctrl+C).")
    finally:
        client.disconnect()
        logging.info("Script d'ingestion terminé.")


if __name__ == "__main__":
    main()
