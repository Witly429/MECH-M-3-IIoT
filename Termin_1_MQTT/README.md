# Termin 1 – MQTT-Sensordatenübertragung mit dem Raspberry Pi Pico W

**MCI · Industrial Internet of Things · Wintersemester 2026/27**

## 1. Projektübersicht

Im ersten Termin wird ein **Raspberry Pi Pico W** als MQTT-Sensorknoten verwendet. Ein angeschlossener **DHT11-Sensor** erfasst Temperatur und relative Luftfeuchtigkeit. Die Messwerte werden in einem konfigurierbaren Intervall als JSON-Nachrichten an den MQTT-Broker des Kurses gesendet.

Zusätzlich veröffentlicht das Gerät seinen aktuellen Status (`ok` bzw. `error`). Über ein **Last Will and Testament (LWT)** veröffentlicht der Broker bei einem unerwarteten Verbindungsabbruch den Status `offline`.

Die Firmware wurde im weiteren Projektverlauf um einen HTTP-Server für **Termin 2 – Netzwerke** ergänzt. `code.py` und `settings.toml` in diesem Ordner sind identisch mit denen in `Termin_2_Netzwerke/`; die HTTP-Schnittstelle ist nicht Schwerpunkt dieser README.

### Umgesetzte Funktionen

- WLAN-Verbindung des Pico W über CircuitPython, mit automatischer Wiederverbindung.
- Auslesen des DHT11-Sensors (Temperatur und Luftfeuchtigkeit); Lesefehler werden abgefangen.
- Zeitstempel in UTC über NTP und die interne Uhr (RTC), Ausgabe im ISO-8601-Format.
- Versand der Messwerte als JSON über zwei getrennte MQTT-Topics.
- Gerätestatus auf einem eigenen MQTT-Topic (`ok`, `error`, `offline`), retained mit QoS 1.
- MQTT-Last-Will `{"status": "offline"}`.
- Eindeutige MQTT-Client-ID (abgeleitet aus der `device_id`).
- Alle veränderlichen Werte, auch WLAN- und MQTT-Zugangsdaten, in `settings.toml`.
- Struktur nach der Kursvorlage `src/raspi_firmware/code.py` (Klassen `ConfigManager`, `NetworkManager`, `Sensor`, `MqttClient`, `WebServer`).

## 2. Systemarchitektur

```mermaid
flowchart LR
    S["DHT11<br/>Temperatur / Feuchtigkeit"] --> P["Raspberry Pi Pico W<br/>CircuitPython"]
    P -->|WLAN / MQTT Publish| B["Externer MQTT-Broker"]
    B -->|MQTT Subscribe| C["MQTT Explorer / Cloud-Empfänger"]
    N["NTP-Zeitquelle"] -->|UTC| P
```

**Datenfluss:** Der Pico liest den Sensor aus, ergänzt die Werte um Sensor-ID und UTC-Zeitstempel und veröffentlicht sie beim Broker. Andere Anwendungen können die Daten abonnieren. In **Termin 3** übernimmt ein Python-Empfänger das Speichern und Visualisieren der Messwerte.

## 3. Hardware und Software

| Bestandteil | Verwendung |
|---|---|
| Raspberry Pi Pico W | Mikrocontroller mit WLAN (nur 2,4 GHz) |
| DHT11 + 10 kΩ Pull-up | Messung von Temperatur und relativer Luftfeuchtigkeit |
| CircuitPython | Laufzeitumgebung auf dem Pico W |
| `adafruit_dht` | Auslesen des DHT11 |
| `adafruit_minimqtt` (+ `adafruit_connection_manager`, `adafruit_ticks`) | MQTT-Client |
| `adafruit_ntp` | UTC-Zeitsynchronisation |
| `toml.py` aus `src/raspi_firmware/lib/` | Einlesen und Speichern der `settings.toml` |
| MQTT Explorer (optional) | Überprüfung der veröffentlichten MQTT-Nachrichten |

**Verkabelung** (siehe [Materialien](https://jhumci.github.io/MECH-M-3-IIoT/docs/Materialien.html)):

| Pico W | DHT11 |
|---|---|
| Pin 36 – 3V3(OUT) | Pin 1 – VCC |
| Pin 29 – GP22 | Pin 2 – DATA |
| – | Pin 3 – nicht verbunden |
| Pin 28 – GND | Pin 4 – GND |

Zusätzlich ein 10 kΩ-Widerstand zwischen VCC und DATA (entfällt bei DHT11-Modulen mit 3 Pins).

## 4. Dateien auf dem Pico

```text
CIRCUITPY/
├── code.py           # aus Termin_2_Netzwerke/code.py
├── settings.toml     # aus Termin_2_Netzwerke/settings.toml, mit echten Zugangsdaten
└── lib/
    ├── toml.py                         # aus src/raspi_firmware/lib/
    ├── adafruit_dht.mpy
    ├── adafruit_ntp.mpy
    ├── adafruit_connection_manager.mpy
    ├── adafruit_ticks.mpy
    └── adafruit_minimqtt/              # ganzer Ordner
```

Die Adafruit-Bibliotheken stammen aus dem [Adafruit CircuitPython Bundle](https://circuitpython.org/libraries), dessen Version zur installierten CircuitPython-Version passen muss.

## 5. Einrichtung des Pico W

### 5.1 CircuitPython und Bibliotheken

1. CircuitPython für den [Pico W](https://circuitpython.org/board/raspberry_pi_pico_w/) installieren: `BOOTSEL` gedrückt halten, USB einstecken, `.uf2`-Datei auf `RPI-RP2` kopieren.
2. Das Laufwerk `CIRCUITPY` öffnen und die Bibliotheken aus Abschnitt 4 nach `lib/` kopieren.
3. `code.py` und `settings.toml` ins Hauptverzeichnis von `CIRCUITPY` kopieren.
4. In der `settings.toml` **auf dem Pico** die Zugangsdaten eintragen (siehe 5.2).
5. Das Gerät startet `code.py` automatisch beim Start bzw. beim Speichern neu.

**Hinweis:** Die Firmware ist für **CircuitPython**, nicht für MicroPython, geschrieben.

### 5.2 Konfiguration in `settings.toml`

Alle veränderlichen Werte stehen in `settings.toml` und werden beim Start über `lib/toml.py` eingelesen. Im Repository stehen bei den Zugangsdaten **nur Platzhalter**. Die echten Werte werden nur in der Kopie auf `CIRCUITPY` eingetragen:

```toml
wifi_ssid = "DEIN_WLAN"
wifi_password = "DEIN_WLAN_PASSWORT"
mqtt_username = "bobm"
mqtt_password = "In Vorlesung erfragen"
```

Die wichtigsten weiteren Schlüssel:

| Schlüssel | Bedeutung |
|---|---|
| `device_id` | Eindeutige Gerätekennung, wird in den Nachrichten und als MQTT-Client-ID verwendet |
| `broker_address`, `broker_port` | MQTT-Broker (`158.180.44.197`, `1883`) |
| `telemetry_topic`, `humidity_topic`, `status_topic` | MQTT-Topics |
| `reading_interval_seconds` | Sendeintervall in Sekunden (Ganzzahl ≥ 2) |
| `sensor_pin` | GPIO des DHT11 (22 = GP22) |
| `status_qos`, `status_retain`, `lwt_qos`, `lwt_retain` | QoS 1 und retained laut `asyncapi.yaml` |

## 6. MQTT-Kommunikation

### 6.1 Broker und Topics

Der Broker ist über `158.180.44.197:1883` (TCP, ohne TLS) erreichbar. Der Pico verwendet MQTT nur als **Publisher**; es wird nichts abonniert.

| Zweck | Topic |
|---|---|
| Temperatur | `iiot/group/hvw-resch-jacobs-doleschel/sensor/temperature/state` |
| Luftfeuchtigkeit | `iiot/group/hvw-resch-jacobs-doleschel/sensor/humidity/state` |
| Gerätestatus | `iiot/group/hvw-resch-jacobs-doleschel/status` |

Zum Beobachten aller drei Topics im MQTT Explorer: `iiot/group/hvw-resch-jacobs-doleschel/#`

### 6.2 JSON-Payload für Sensormesswerte

Temperatur und Luftfeuchtigkeit werden jeweils in einer separaten Nachricht übertragen. Die folgenden Werte sind **Beispiele für das Format**, keine protokollierten Messungen.

**Temperatur:**

```json
{
  "timestamp": "2026-11-10T12:00:00Z",
  "sensor_id": "pico-hvw-resch-jacobs-doleschel-01",
  "value": 23,
  "unit": "°C"
}
```

**Luftfeuchtigkeit:**

```json
{
  "timestamp": "2026-11-10T12:00:00Z",
  "sensor_id": "pico-hvw-resch-jacobs-doleschel-01",
  "value": 45,
  "unit": "%"
}
```

`timestamp` ist ein UTC-Zeitstempel im ISO-8601-Format. Das abschließende `Z` steht für UTC. Solange die Uhr noch nicht per NTP gestellt ist, sendet der Pico keine Messwerte.

### 6.3 Gerätestatus, Retain und Last Will

```json
{
  "status": "ok",
  "sensor_id": "pico-hvw-resch-jacobs-doleschel-01"
}
```

| Status | Bedeutung |
|---|---|
| `ok` | MQTT-Verbindung hergestellt bzw. erfolgreiche Messung nach einem Fehler |
| `error` | Der DHT11 konnte nicht ausgelesen werden (`RuntimeError`) |
| `offline` | Last Will, vom Broker bei unerwartetem Verbindungsverlust gesendet |

Das Status-Topic wird mit **QoS 1 und Retain** veröffentlicht. Ein neu verbundener Subscriber erhält dadurch sofort den zuletzt gemeldeten Status. Der `offline`-Status wird vor dem Verbindungsaufbau als Last Will hinterlegt. Die Messwertnachrichten werden mit QoS 0 und ohne Retain gesendet.

### 6.4 Keep-Alive, Client-ID und Wiederverbindung

- **Client-ID:** Der Broker erlaubt jede Client-ID nur einmal. Die Firmware verwendet die `device_id`, die die Nachnamen der Gruppe enthält und damit über alle Gruppen hinweg eindeutig ist.
- **Keep-Alive:** `mqtt_keep_alive = 60`. Da nichts abonniert ist, ruft die Firmware `loop()` von MiniMQTT nur alle 10 Sekunden auf, damit die Hauptschleife (und die HTTP-API) nicht bei jedem Durchlauf bis zu einer Sekunde wartet.
- **Wiederverbindung:** Bricht WLAN oder MQTT ab, versucht die Hauptschleife alle 10 s (WLAN) bzw. 5 s (MQTT) einen Neuaufbau, ohne zu blockieren. Nach erfolgreicher Wiederverbindung wird wieder `ok` gesendet.

## 7. Aufbau des Programms

Die Firmware folgt der Struktur der Kursvorlage `src/raspi_firmware/code.py`:

| Klasse | Aufgabe |
|---|---|
| `ConfigManager` | `settings.toml` laden und speichern (`lib/toml.py`) |
| `NetworkManager` | WLAN verbinden, Verbindungsstatus, IP-Adresse |
| `TimeKeeper` (Ergänzung) | Uhr per NTP stellen, UTC-Zeitstempel erzeugen |
| `Sensor` | DHT11 auslesen, Lesefehler abfangen |
| `MqttClient` | Verbindung mit Last Will, Telemetrie und Status senden, Keep-Alive |
| `WebServer` | HTTP-API (Termin 2) |

Ablauf des Hauptprogramms:

1. Konfiguration aus `settings.toml` laden.
2. WLAN verbinden (die Onboard-LED blinkt, bis die Verbindung steht).
3. Uhr per NTP stellen, Sensor, MQTT-Client und Webserver anlegen.
4. Mit dem Broker verbinden und `ok` senden (LED leuchtet bei bestehender MQTT-Verbindung).
5. Hauptschleife: Verbindungen überwachen, HTTP-Anfragen bearbeiten, im eingestellten Intervall messen und senden; bei einem Sensorfehler `error` senden.

## 8. Funktionstest

### 8.1 Serielle Ausgabe prüfen

Den Pico per USB mit einem seriellen Monitor (z. B. Mu Editor, 115200 Baud) öffnen. Beim Start sind Meldungen ähnlich diesen zu erwarten:

```text
Verbinde mit WLAN DEIN_WLAN (Versuch 1 )...
WLAN verbunden!
IP: <IP-ADRESSE>
Uhrzeit per NTP synchronisiert
HTTP-Server auf Port 80
Verbinde mit MQTT...
MQTT verbunden!
Status -> ok
Temperatur gesendet: iiot/group/hvw-resch-jacobs-doleschel/sensor/temperature/state
...
```

### 8.2 Nachrichten mit MQTT Explorer prüfen

1. MQTT Explorer öffnen und Broker `158.180.44.197`, Port `1883` eintragen.
2. Mit den MQTT-Zugangsdaten verbinden.
3. Das Topic `iiot/group/hvw-resch-jacobs-doleschel/#` beobachten.
4. Kontrollieren, dass Temperatur- und Feuchtigkeitsnachrichten mit gültigem JSON ankommen.
5. Prüfen, ob auf dem Status-Topic `{"status": "ok", ...}` steht und als *retained* markiert ist.
6. Den Pico von der Stromversorgung trennen: Nach Ablauf des Keep-Alive (bis ca. 90 s) erscheint `{"status": "offline", ...}`.

### 8.3 Manuelle Testübersicht

| Test | Erwartetes Ergebnis |
|---|---|
| Pico startet bei gültiger Konfiguration | WLAN und MQTT werden verbunden |
| Temperaturmessung | JSON-Nachricht auf dem Temperatur-Topic |
| Feuchtigkeitsmessung | JSON-Nachricht auf dem Feuchtigkeits-Topic |
| Status beim Verbindungsaufbau | `ok` auf dem Status-Topic (retained) |
| Sensorauslesefehler | `error` bei abgefangenem `RuntimeError` |
| Nächste erfolgreiche Messung nach Fehler | `ok` wird erneut veröffentlicht |
| Pico wird vom Strom getrennt | Broker veröffentlicht LWT `offline` |
| WLAN-Router kurz aus | Pico verbindet sich selbst neu und sendet `ok` |

Die Tabelle beschreibt die erwarteten Ergebnisse zur Nachprüfung; sie ist **kein automatisch ausgeführtes Testprotokoll**.

## 9. Fehlerbehebung

| Problem | Mögliche Ursache und Prüfung |
|---|---|
| `ImportError: no module named 'toml'` | `toml.py` aus `src/raspi_firmware/lib/` fehlt in `CIRCUITPY/lib/`. |
| `ImportError` für `adafruit_...` | Bibliothek fehlt in `lib/` oder das Bundle passt nicht zur CircuitPython-Version. |
| Keine WLAN-Verbindung | `wifi_ssid`/`wifi_password` in `settings.toml`, Empfang und 2,4-GHz-Band prüfen. |
| Keine MQTT-Verbindung | Broker-Adresse, Port, `mqtt_username`, `mqtt_password` und Firewall prüfen. |
| Verbindung bricht ständig ab | Doppelte Client-ID: `device_id` muss eindeutig sein. |
| `DHT Fehler` in der Konsole | Einzelne Fehler sind normal; bei Dauerfehlern Verkabelung, Pull-up und Datenpin prüfen. |
| „Keine gueltige Uhrzeit“ | NTP-Server nicht erreichbar (UDP 123); die Firmware versucht es alle 30 s erneut. |

## 10. Sicherheit und Git

Die Zugangsdaten dürfen nicht in `code.py`, der README oder einem Git-Commit stehen. Die `settings.toml` im Repository enthält deshalb nur Platzhalter; die echten Werte stehen ausschließlich auf dem Pico. Vor einem Commit mit `git diff` prüfen, dass keine echten Zugangsdaten in `settings.toml` gelandet sind.

Eine `.gitignore` schützt nicht rückwirkend vor Zugangsdaten, die bereits in früheren Commits enthalten waren. In diesem Fall müssen die betroffenen Zugangsdaten ausgetauscht und die Git-Historie gesondert bereinigt werden.

**Netzwerksicherheit:** MQTT auf Port `1883` ist unverschlüsselt. Zugangsdaten und Messwerte werden im Klartext übertragen.

## 11. Abgrenzung zu Termin 2 und 3

- **Termin 1 – MQTT:** Diese Dokumentation behandelt Sensorauslesung, WLAN, Zeitstempel, MQTT-Publishing, Status und Last Will.
- **Termin 2 – Netzwerke:** Dieselbe Firmware enthält einen HTTP-Server mit `GET /`, `GET /config`, `POST /config` und `GET /status`, siehe [Termin 2](../Termin_2_Netzwerke/README.md).
- **Termin 3 – Cloud:** Ein Python-MQTT-Empfänger speichert die veröffentlichten Daten in CSV und SQLite; ein Streamlit-Dashboard visualisiert sie, siehe [Termin 3](../Termin_3_Cloud/README.md).

## 12. Referenz

- [MCI – Industrial Internet of Things: Kurs-Repository](https://github.com/jhumci/MECH-M-3-IIoT)
- [Adafruit CircuitPython](https://circuitpython.org/)
