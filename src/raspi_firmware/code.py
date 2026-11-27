# code.py

# ===================================================================
# Haupt-Anwendung für das yourmuesli.at IoT Environmental Monitoring
#
# Gruppe: hvw-resch-jacobs-doleschel
#
# Hardware: Raspberry Pi Pico W
# Sensor: DHT11 (Temperatur & Luftfeuchtigkeit)
# Software: CircuitPython
#
# Struktur nach der Vorlage src/raspi_firmware/code.py:
#   ConfigManager, NetworkManager, TimeKeeper, Sensor, MqttClient,
#   WebServer und das Hauptprogramm am Dateiende.
# ===================================================================

# ----------- Bibliotheken importieren -----------
import time
import json

import board
import digitalio
import rtc
import wifi
import socketpool

import adafruit_dht
import adafruit_ntp
import adafruit_minimqtt.adafruit_minimqtt as MQTT

# Minimaler TOML-Parser aus src/raspi_firmware/lib/toml.py
# (muss auf CIRCUITPY unter lib/toml.py liegen)
import toml


# ===================================================================
# KLASSE: ConfigManager
# ===================================================================
class ConfigManager:
    """
    Verwaltet das Laden und Speichern der Konfiguration aus der 'settings.toml'.

    Die geladenen Werte liegen in self.settings. Änderungen über die
    HTTP-API (POST /config) werden dort sofort übernommen und wirken
    damit ohne Neustart.
    """

    def __init__(self, filepath):
        """
        :param filepath: Der Pfad zur Konfigurationsdatei (z.B. "settings.toml").
        """
        self.filepath = filepath
        self.settings = {}

    def load_settings(self):
        """
        Lädt die Einstellungen aus der TOML-Datei.

        :return: Ein Dictionary mit allen geladenen Einstellungen.
        """
        with open(self.filepath, "r") as file:
            self.settings = toml.load(file)

        return self.settings

    def get(self, key, default=None):
        """Liest einen einzelnen Wert mit Standardwert."""
        return self.settings.get(key, default)

    def save_settings(self, settings):
        """
        Speichert die Einstellungen zurück in die TOML-Datei.

        Standardmäßig ist das CIRCUITPY-Laufwerk für den Pico schreibgeschützt
        (nur der Computer per USB darf schreiben). Das Speichern scheitert dann
        mit einem OSError. Dieser Fehler wird nicht verschluckt, sondern an den
        Aufrufer zurückgemeldet, damit die HTTP-API ihn ausgeben kann.

        Ein Neustart ist nicht nötig: Die neuen Werte stehen bereits in
        self.settings und gelten sofort.

        Hinweis: toml.dump() schreibt nur "schluessel = wert"-Zeilen,
        Kommentare in der settings.toml gehen dabei verloren.

        :param settings: Das Dictionary mit den zu speichernden Einstellungen.
        :return: (True, None) bei Erfolg, sonst (False, Fehlermeldung).
        """
        try:
            with open(self.filepath, "w") as file:
                toml.dump(settings, file)

            return True, None

        except OSError as error:
            # Meist errno 30 (EROFS): CIRCUITPY ist schreibgeschützt
            message = "settings.toml konnte nicht gespeichert werden: " + repr(error)
            print(message)
            return False, message


# ===================================================================
# KLASSE: NetworkManager
# ===================================================================
class NetworkManager:
    """
    Kümmert sich um die Verbindung zum WLAN-Netzwerk.
    """

    def __init__(self, ssid, password):
        """
        :param ssid: Der Name des WLAN-Netzwerks (SSID).
        :param password: Das Passwort für das WLAN-Netzwerk.
        """
        self.ssid = ssid
        self.password = password

    def connect(self, attempts=3, delay=2):
        """
        Stellt die Verbindung zum WLAN her. Versucht es bei einem Fehler
        mehrfach, bevor aufgegeben wird.

        :param attempts: Anzahl der Versuche.
        :param delay: Wartezeit zwischen zwei Versuchen in Sekunden.
        :return: True bei erfolgreicher Verbindung, ansonsten False.
        """
        for attempt in range(1, attempts + 1):

            if self.is_connected():
                return True

            try:
                print("Verbinde mit WLAN", self.ssid, "(Versuch", attempt, ")...")
                wifi.radio.connect(self.ssid, self.password)

                print("WLAN verbunden!")
                print("IP:", self.get_ip())
                return True

            except Exception as error:
                # z.B. ConnectionError bei falschem Passwort oder
                # wenn das Netz nicht gefunden wird (Pico W: nur 2,4 GHz)
                print("WLAN-Verbindung fehlgeschlagen:", repr(error))

                if attempt < attempts:
                    time.sleep(delay)

        return False

    def is_connected(self):
        """
        :return: True, wenn eine WLAN-Verbindung besteht, ansonsten False.
        """
        return wifi.radio.connected

    def get_ip(self):
        """
        :return: Die IP-Adresse als String (z.B. "192.168.1.100").
        """
        return str(wifi.radio.ipv4_address)


# ===================================================================
# KLASSE: TimeKeeper (Ergänzung zur Vorlage)
# ===================================================================
class TimeKeeper:
    """
    Stellt die interne Uhr (RTC) per NTP und liefert UTC-Zeitstempel.

    Der Pico hat keine batteriegepufferte Uhr. Die Uhr wird deshalb einmal
    per NTP gestellt und danach lokal gelesen, damit nicht bei jeder
    Messung ein NTP-Server abgefragt wird.
    """

    RETRY_SECONDS = 30

    def __init__(self, socket_pool):
        self._ntp = adafruit_ntp.NTP(socket_pool, tz_offset=0)
        self._last_attempt = None
        self.synced = False

    def sync(self):
        """Uhr per NTP stellen. Gibt True bei Erfolg zurück."""
        self._last_attempt = time.monotonic()

        try:
            rtc.RTC().datetime = self._ntp.datetime
            self.synced = True
            print("Uhrzeit per NTP synchronisiert")
            return True

        except Exception as error:
            print("NTP-Fehler:", repr(error))
            return False

    def retry_due(self):
        """True, solange die Uhr nicht gestellt ist und der letzte Versuch lange genug her ist."""
        if self.synced:
            return False

        return self._last_attempt is None or time.monotonic() - self._last_attempt >= self.RETRY_SECONDS

    def timestamp(self):
        """
        :return: Zeitstempel in UTC nach ISO 8601 (z.B. "2026-11-26T10:00:00Z")
                 oder None, solange die Uhr noch nicht gestellt ist.
        """
        if not self.synced:
            return None

        now = time.localtime()

        return (
            f"{now.tm_year:04d}-{now.tm_mon:02d}-{now.tm_mday:02d}T"
            f"{now.tm_hour:02d}:{now.tm_min:02d}:{now.tm_sec:02d}Z"
        )


# ===================================================================
# KLASSE: Sensor
# ===================================================================
class Sensor:
    """
    Kapselt die Logik zum Auslesen des DHT11-Sensors.
    """

    def __init__(self, pin_number):
        """
        :param pin_number: Die Nummer des GPIO-Pins (z.B. 22 für GP22).
        """
        pin = getattr(board, "GP" + str(pin_number))
        self._dht = adafruit_dht.DHT11(pin)

    def read_data(self):
        """
        Liest Temperatur und Luftfeuchtigkeit vom Sensor.

        Der DHT11 liefert regelmäßig einen RuntimeError (Checksum, Timing).
        Das ist normal und wird hier abgefangen.

        :return: Ein Dictionary wie {'temperature': 22, 'humidity': 45}
                 oder None, falls das Auslesen fehlschlägt.
        """
        try:
            temperature = self._dht.temperature
            humidity = self._dht.humidity

        except RuntimeError as error:
            print("DHT Fehler:", error)
            return None

        if temperature is None or humidity is None:
            print("DHT Fehler: keine Messwerte")
            return None

        return {
            "temperature": temperature,
            "humidity": humidity
        }


# ===================================================================
# KLASSE: MqttClient
# ===================================================================
class MqttClient:
    """
    Verwaltet die Kommunikation mit dem zentralen MQTT-Broker.

    Alle Methoden fangen Verbindungsfehler ab und geben True/False zurück.
    Nach einem Fehler gilt die Verbindung als getrennt; die Hauptschleife
    ruft dann connect() erneut auf.
    """

    # loop() wartet bis zu einer Sekunde auf eingehende Nachrichten.
    # Da nichts abonniert ist, wird loop() nur für das Keep-Alive benötigt
    # und deshalb nur in diesem Abstand aufgerufen, damit die HTTP-API
    # nicht bei jedem Schleifendurchlauf blockiert wird.
    LOOP_INTERVAL_SECONDS = 10

    def __init__(self, config, socket_pool):
        """
        :param config: Ein Dictionary mit den MQTT-Einstellungen (aus settings.toml).
        :param socket_pool: socketpool.SocketPool des WLAN-Moduls.
        """
        self.device_id = config["device_id"]
        self.telemetry_topic = config["telemetry_topic"]
        self.humidity_topic = config.get("humidity_topic")
        self.status_topic = config["status_topic"]
        self.unit = config["sensor_unit"]

        self.status_ok = config["status_ok"]
        self.status_error = config["status_error"]
        self.status_offline = config["status_offline"]

        # Laut asyncapi.yaml: Status mit QoS 1 und retained
        self.status_qos = config["status_qos"]
        self.status_retain = config["status_retain"]
        lwt_qos = config["lwt_qos"]
        lwt_retain = config["lwt_retain"]

        # Der Broker erlaubt jede Client-ID nur einmal. Die device_id
        # enthält die Nachnamen der Gruppe und ist damit über alle
        # Gruppen hinweg eindeutig.
        client_id = self.device_id

        self.connected = False
        self.last_status = None
        self._ever_connected = False
        self._last_loop = 0

        self._mqtt = MQTT.MQTT(
            broker=config["broker_address"],
            port=config.get("broker_port", 1883),
            username=config["mqtt_username"],
            password=config["mqtt_password"],
            client_id=client_id,
            socket_pool=socket_pool,
            keep_alive=config.get("mqtt_keep_alive", 60)
        )

        # Last Will: sendet der Broker, wenn die Verbindung abbricht
        self._mqtt.will_set(
            self.status_topic,
            json.dumps({"status": self.status_offline, "sensor_id": self.device_id}),
            qos=lwt_qos,
            retain=lwt_retain
        )

    def connect(self):
        """
        Verbindet sich mit dem MQTT-Broker (bzw. erneut) und sendet
        danach den Status "ok". Der Last Will {"status": "offline"} ist
        bereits im Konstruktor hinterlegt.

        :return: True bei Erfolg, sonst False.
        """
        try:
            print("Verbinde mit MQTT...")

            if self._ever_connected:
                self._mqtt.reconnect()
            else:
                self._mqtt.connect()

            self.connected = True
            self._ever_connected = True
            self._last_loop = time.monotonic()

            print("MQTT verbunden!")
            self.publish_status(self.status_ok)
            return True

        except Exception as error:
            self.connected = False
            print("MQTT-Verbindung fehlgeschlagen:", repr(error))
            return False

    def _publish(self, topic, payload, qos=0, retain=False):
        """Sendet eine Nachricht; bei Fehlern gilt die Verbindung als getrennt."""
        if not self.connected:
            return False

        try:
            self._mqtt.publish(topic, payload, qos=qos, retain=retain)
            return True

        except Exception as error:
            self.connected = False
            print("MQTT-Sendefehler:", repr(error))
            return False

    def publish_telemetry(self, data):
        """
        Sendet Temperatur (Pflicht laut asyncapi.yaml) und Luftfeuchtigkeit
        als JSON an die jeweiligen Topics.

        :param data: {'timestamp': ..., 'temperature': ..., 'humidity': ...}
        :return: True, wenn die Temperatur gesendet wurde.
        """
        temperature_message = json.dumps({
            "timestamp": data["timestamp"],
            "sensor_id": self.device_id,
            "value": data["temperature"],
            "unit": self.unit
        })

        if not self._publish(self.telemetry_topic, temperature_message):
            print("Temperatur nicht gesendet (MQTT getrennt)")
            return False

        print("Temperatur gesendet:", self.telemetry_topic)
        print(temperature_message)

        if self.humidity_topic:
            humidity_message = json.dumps({
                "timestamp": data["timestamp"],
                "sensor_id": self.device_id,
                "value": data["humidity"],
                "unit": "%"
            })

            if self._publish(self.humidity_topic, humidity_message):
                print("Luftfeuchtigkeit gesendet:", self.humidity_topic)
                print(humidity_message)

        return True

    def publish_status(self, status):
        """
        Sendet den Status als JSON (retained) an das Status-Topic,
        z.B. {"status": "ok"}, siehe docs/iot-specs/asyncapi.yaml.

        :param status: "ok", "error" oder "offline".
        :return: True bei Erfolg, sonst False.
        """
        payload = json.dumps({"status": status, "sensor_id": self.device_id})

        if self._publish(self.status_topic, payload, qos=self.status_qos, retain=self.status_retain):
            self.last_status = status
            print("Status ->", status)
            return True

        return False

    def loop(self):
        """
        Hält die MQTT-Verbindung aktiv (Keep-Alive). Wird in jedem
        Durchlauf der Hauptschleife aufgerufen, arbeitet aber nur alle
        LOOP_INTERVAL_SECONDS Sekunden.
        """
        if not self.connected:
            return

        if time.monotonic() - self._last_loop < self.LOOP_INTERVAL_SECONDS:
            return

        self._last_loop = time.monotonic()

        try:
            self._mqtt.loop(timeout=1)

        except Exception as error:
            self.connected = False
            print("MQTT-Verbindungsfehler:", repr(error))


# ===================================================================
# KLASSE: WebServer
# ===================================================================
class WebServer:
    """
    Stellt die HTTP-Schnittstelle zur Fernkonfiguration bereit.

    Endpunkte nach docs/iot-specs/openapi.yaml (Version 1.2.0):
      GET  /        -> einfacher Erreichbarkeitstest (Text)
      GET  /config  -> aktuelle Konfiguration als JSON
      POST /config  <- neues Intervall als JSON, z.B. {"reading_interval_seconds": 120}
      GET  /status  -> Gerätestatus als JSON

    Fehlerfälle: unbekannter Pfad 404, falsche Methode 405,
    ungültige Anfrage oder ungültiges JSON 400. Der Server läuft danach weiter.
    """

    PATHS = ("/", "/config", "/status")
    MAX_HEADER_BYTES = 4096
    MAX_BODY_BYTES = 2048

    def __init__(self, config_manager, socket_pool, status_provider):
        """
        :param config_manager: ConfigManager, um Einstellungen zu lesen und zu speichern.
        :param socket_pool: socketpool.SocketPool des WLAN-Moduls.
        :param status_provider: Funktion, die das Dictionary für GET /status liefert.
        """
        self._config = config_manager
        self._pool = socket_pool
        self._status_provider = status_provider
        self._server = None
        self._next_start = 0

    def start(self):
        """
        Startet den Webserver auf Port 80. Schlägt bind() fehl (z.B. Port
        nach einem Neustart noch belegt), wird es einige Sekunden später
        erneut versucht.
        """
        if self._server is not None or time.monotonic() < self._next_start:
            return

        sock = None

        try:
            sock = self._pool.socket(self._pool.AF_INET, self._pool.SOCK_STREAM)
            sock.setsockopt(self._pool.SOL_SOCKET, self._pool.SO_REUSEADDR, 1)
            sock.setblocking(False)
            sock.bind(("0.0.0.0", 80))
            sock.listen(1)

            self._server = sock
            print("HTTP-Server auf Port 80")

        except OSError as error:
            print("HTTP-Start fehlgeschlagen:", error)

            if sock is not None:
                sock.close()

            self._next_start = time.monotonic() + 3

    def poll(self):
        """
        Verarbeitet eine einzelne anstehende HTTP-Anfrage. Blockiert nicht:
        Liegt keine Anfrage an, liefert accept() sofort einen OSError.
        """
        if self._server is None:
            self.start()
            return

        try:
            client, _addr = self._server.accept()
        except OSError:
            return

        try:
            client.settimeout(2)

            try:
                request = self._read_request(client)
            except (ValueError, IndexError) as error:
                # Kaputte Anfragezeile, Header oder Content-Length
                print("HTTP: ungueltige Anfrage:", error)
                request = None

            allow = None

            if request is None:
                status, body, content_type = self._json("400 Bad Request", {"error": "Ungueltige Anfrage"})
            else:
                method, path, body_text = request

                if path not in self.PATHS:
                    status, body, content_type = self._json("404 Not Found", {"error": "Endpunkt nicht gefunden"})
                elif method == "GET":
                    status, body, content_type = self._handle_get_request(path)
                elif method == "POST" and path == "/config":
                    status, body, content_type = self._handle_post_request(body_text)
                else:
                    status, body, content_type = self._json("405 Method Not Allowed", {"error": "HTTP-Methode nicht erlaubt"})
                    # Bei 405 muss laut HTTP-Standard (RFC 9110) der Header Allow
                    # die erlaubten Methoden nennen
                    allow = "GET, POST" if path == "/config" else "GET"

            self._send(client, status, body, content_type, allow)

        except Exception as error:
            # z.B. Timeout beim Lesen oder Verbindung vom Client getrennt
            print("HTTP-Fehler:", repr(error))

        finally:
            client.close()

    def _read_request(self, client):
        """
        Liest eine HTTP-Anfrage vollständig ein. Der Body steht hinter der
        ersten Leerzeile und ist so lang wie im Header Content-Length angegeben;
        er kommt nicht immer in einem Stück an.

        :return: (methode, pfad, body) oder None bei leerer Verbindung.
        """
        data = bytearray()
        buffer = bytearray(512)

        while b"\r\n\r\n" not in data:
            received = client.recv_into(buffer)

            if received == 0:
                return None

            data.extend(buffer[:received])

            if len(data) > self.MAX_HEADER_BYTES:
                raise ValueError("HTTP-Header zu gross")

        header_bytes, _, body_bytes = bytes(data).partition(b"\r\n\r\n")
        header_lines = header_bytes.decode("utf-8").split("\r\n")

        content_length = 0

        for line in header_lines[1:]:
            if line.lower().startswith("content-length:"):
                content_length = int(line.split(":", 1)[1].strip())

        if content_length < 0 or content_length > self.MAX_BODY_BYTES:
            raise ValueError("Ungueltige Content-Length")

        while len(body_bytes) < content_length:
            received = client.recv_into(buffer)

            if received == 0:
                raise ValueError("Body unvollstaendig")

            body_bytes += bytes(buffer[:received])

        parts = header_lines[0].split(" ")

        if len(parts) < 2:
            raise ValueError("Ungueltige Anfragezeile")

        method = parts[0]
        path = parts[1].split("?", 1)[0]
        body = body_bytes[:content_length].decode("utf-8")

        return method, path, body

    @staticmethod
    def _json(status, data):
        return status, json.dumps(data), "application/json"

    def _config_response(self):
        return {
            "device_id": self._config.get("device_id"),
            "reading_interval_seconds": self._config.get("reading_interval_seconds")
        }

    def _handle_get_request(self, path):
        """
        Bearbeitet GET-Anfragen: Text für /, Konfiguration für /config,
        Gerätestatus für /status.
        """
        if path == "/":
            return "200 OK", "pico laeuft", "text/plain"

        if path == "/config":
            return self._json("200 OK", self._config_response())

        return self._json("200 OK", self._status_provider())

    def _handle_post_request(self, body):
        """
        Bearbeitet POST /config. Änderbar ist nur reading_interval_seconds
        (Ganzzahl >= 2, siehe openapi.yaml). Weitere Felder erlaubt das
        Schema ConfigUpdate; sie werden ignoriert und in der Antwort unter
        "ignored_fields" genannt. Die device_id wird so nie geändert.

        Der neue Wert gilt sofort. Anschließend wird versucht, ihn in
        settings.toml zu speichern; ein Fehler dabei wird in der Antwort
        gemeldet (Felder "saved" und "save_error").
        """
        try:
            data = json.loads(body)
        except ValueError:
            return self._json("400 Bad Request", {"error": "Ungueltiges JSON"})

        if not isinstance(data, dict) or "reading_interval_seconds" not in data:
            return self._json("400 Bad Request", {"error": "reading_interval_seconds fehlt"})

        ignored = [key for key in data if key != "reading_interval_seconds"]

        interval = data["reading_interval_seconds"]

        # bool ist in Python ein int-Untertyp und hier nicht erlaubt
        if isinstance(interval, bool) or not isinstance(interval, int) or interval < 2:
            return self._json("400 Bad Request", {"error": "reading_interval_seconds muss eine Ganzzahl >= 2 sein"})

        # Sofort im laufenden Betrieb übernehmen
        self._config.settings["reading_interval_seconds"] = interval
        print("Neues Messintervall:", interval)

        saved, save_error = self._config.save_settings(self._config.settings)

        response = self._config_response()
        response["saved"] = saved

        if save_error:
            response["save_error"] = save_error

        if ignored:
            response["ignored_fields"] = ignored

        return self._json("200 OK", response)

    @staticmethod
    def _send(client, status, body, content_type, allow=None):
        payload = body.encode("utf-8")

        allow_header = f"Allow: {allow}\r\n" if allow else ""

        header = (
            f"HTTP/1.1 {status}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"{allow_header}"
            "Connection: close\r\n"
            f"Content-Length: {len(payload)}\r\n"
            "\r\n"
        ).encode("utf-8")

        client.send(header + payload)


# ===================================================================
# HAUPTPROGRAMM (Main Logic)
# ===================================================================

WIFI_RETRY_SECONDS = 10
MQTT_RETRY_SECONDS = 5

START_TIME = time.monotonic()

# Letzte Werte für GET /status
last_telemetry = None
last_humidity = None


def set_led(on):
    """Onboard-LED: an = MQTT verbunden, aus = keine Verbindung."""
    if led is not None:
        led.value = on


def device_status():
    """Liefert das Dictionary für GET /status (Schema DeviceStatus in openapi.yaml)."""
    return {
        "device_id": config.get("device_id"),
        "uptime_seconds": int(time.monotonic() - START_TIME),
        "wifi_connected": network.is_connected(),
        "mqtt_connected": mqtt.connected,
        "last_telemetry": last_telemetry,
        "last_humidity_percent": last_humidity,
        # Zusätzliches Feld (erlaubt laut openapi.yaml)
        "reading_interval_seconds": config.get("reading_interval_seconds")
    }


def measure_and_publish():
    """Sensor lesen, Messwert senden und Status aktualisieren."""
    global last_telemetry, last_humidity

    data = sensor.read_data()

    if data is None:
        mqtt.publish_status(mqtt.status_error)
        return

    # Zuletzt gemessene Luftfeuchtigkeit
    last_humidity = data["humidity"]

    timestamp = clock.timestamp()

    if timestamp is None:
        print("Keine gueltige Uhrzeit - Messung wird nicht gesendet")
        return

    data["timestamp"] = timestamp

    if mqtt.publish_telemetry(data):
        # last_telemetry = letzte erfolgreich gesendete Temperaturmessung
        last_telemetry = {
            "timestamp": timestamp,
            "value": data["temperature"],
            "unit": mqtt.unit
        }

        if mqtt.last_status != mqtt.status_ok:
            mqtt.publish_status(mqtt.status_ok)

    print("---------------------")


# 1. INITIALISIERUNG
try:
    led = digitalio.DigitalInOut(board.LED)
    led.direction = digitalio.Direction.OUTPUT
except Exception:
    led = None

config = ConfigManager("settings.toml")
config.load_settings()

network = NetworkManager(config.get("wifi_ssid"), config.get("wifi_password"))

# Ohne WLAN sind weder MQTT noch HTTP möglich: so lange versuchen,
# bis die Verbindung steht (LED blinkt währenddessen).
while not network.connect():
    for _ in range(WIFI_RETRY_SECONDS):
        set_led(True)
        time.sleep(0.5)
        set_led(False)
        time.sleep(0.5)

pool = socketpool.SocketPool(wifi.radio)

clock = TimeKeeper(pool)
clock.sync()

sensor = Sensor(config.get("sensor_pin", 22))
mqtt = MqttClient(config.settings, pool)
server = WebServer(config, pool, device_status)
server.start()

# 2. VERBINDUNGSAUFBAU
# Schlägt der erste Versuch fehl, versucht es die Hauptschleife weiter;
# die HTTP-API ist trotzdem erreichbar.
mqtt.connect()
set_led(mqtt.connected)

# 3. HAUPTSCHLEIFE
# Jeder Schritt fängt seine Fehler selbst ab. Die Schleife wartet nie auf
# Wiederverbindungen, damit die HTTP-API erreichbar bleibt.
last_measurement = 0
next_wifi_retry = 0
next_mqtt_retry = time.monotonic() + MQTT_RETRY_SECONDS

while True:
    try:
        now = time.monotonic()

        # WLAN überwachen und bei Bedarf neu verbinden
        if not network.is_connected():

            if mqtt.connected:
                print("WLAN getrennt!")
                mqtt.connected = False

            if now >= next_wifi_retry:
                if network.connect(attempts=1):
                    next_mqtt_retry = now
                else:
                    next_wifi_retry = now + WIFI_RETRY_SECONDS

        # MQTT bedienen bzw. neu verbinden
        if mqtt.connected:
            mqtt.loop()

            if not mqtt.connected:
                next_mqtt_retry = time.monotonic()

        elif network.is_connected() and time.monotonic() >= next_mqtt_retry:
            if not mqtt.connect():
                next_mqtt_retry = time.monotonic() + MQTT_RETRY_SECONDS

        set_led(mqtt.connected)

        # HTTP-Anfragen bearbeiten
        server.poll()

        # Uhrzeit stellen, falls das beim Start fehlgeschlagen ist
        if network.is_connected() and clock.retry_due():
            clock.sync()

        # Messen im eingestellten Intervall; ein über POST /config
        # geändertes Intervall gilt sofort
        interval = config.get("reading_interval_seconds", 60)

        if time.monotonic() - last_measurement >= interval:
            last_measurement = time.monotonic()
            measure_and_publish()

        # Kurze Pause, damit die Schleife nicht unnötig schnell läuft
        time.sleep(0.01)

    except Exception as error:
        # Letzte Absicherung: unerwartete Fehler protokollieren, weiterlaufen
        print("Unerwarteter Fehler in der Hauptschleife:", repr(error))
        time.sleep(1)
