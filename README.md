# MCI – Industrial Internet of Things (IIoT)

**Projekt:** Temperatur- und Luftfeuchtigkeitsüberwachung mit Raspberry Pi Pico W  
**Lehrveranstaltung:** Industrial Internet of Things (MCI, WS 2026)  
**Technologien:** CircuitPython, DHT11, MQTT, HTTP, Python, SQLite, Streamlit, Docker Compose

## Gruppe

| | |
| --- | --- |
| **Mitglieder** | Hannah Resch, Nicolas Jacobs, Sebastian Hann von Weyhern, Dominik Doleschel|
| **MQTT-Gruppe** | `iiot/group/hvw-resch-jacobs-doleschel` |
| **Geräte-ID** | `pico-hvw-resch-jacobs-doleschel-01` |
| **Topics** | `iiot/group/hvw-resch-jacobs-doleschel/sensor/temperature/state`, `.../sensor/humidity/state`, `.../status` |

## Video

TODO: Link zur Bildschirmaufnahme (ohne Login abrufbar, z. B. „nicht gelistet“ auf YouTube).

## Erreichter Stand

| Teil | Beanspruchte Stufe | Begründung |
| --- | --- | --- |
| **Termin 3 – Cloud** | **Sehr gut + Bonus** | Live-Daten per MQTT, Speicherung in SQLite (zusätzlich CSV), automatische Erkennung neuer Gruppen/Sensoren über `iiot/group/+/sensor/+/state`, Geräteübersicht mit Anzahl, letztem Kontakt und Status aus `iiot/group/+/status`, Kennzahlen Mittelwert/Minimum/Maximum |
| **Termin 2 – Tests** | **Sehr gut** | Prüfung der HTTP-API gegen `openapi.yaml` mit dem OpenAPI-Werkzeug Schemathesis, zusätzlich 17 `pytest`-Tests (`Termin_2_Netzwerke/tests/`) |

**Was nicht bzw. nur eingeschränkt funktioniert:**

- Änderungen über `POST /config` werden nur dauerhaft gespeichert, wenn `CIRCUITPY` für den Pico beschreibbar ist; ein `boot.py` dafür ist nicht umgesetzt.
- In `measurements` fehlt die Spalte `group_name`; verwenden zwei Gruppen dieselbe `sensor_id`, werden ihre Messwerte im Dashboard vermischt.
- Kein abgesicherter Fernzugriff auf die HTTP-API (siehe [Netzwerk und Sicherheit](#9-netzwerk-und-sicherheit)).

## 1. Projektüberblick

Das Projekt erfasst Temperatur und relative Luftfeuchtigkeit über einen DHT11 am Raspberry Pi Pico W. Der Pico verbindet sich mit einem WLAN, versieht die Messwerte mit UTC-Zeitstempeln und überträgt sie an einen MQTT-Broker. Eine HTTP-API auf dem Pico ermöglicht das Auslesen des Gerätestatus sowie das Ändern des Messintervalls während der Laufzeit.

Ein separater Python-MQTT-Empfänger abonniert die Sensordaten und Statusmeldungen, speichert die Messwerte als CSV und in einer SQLite-Datenbank und registriert neue Sensoren automatisch. Ein Streamlit-Dashboard visualisiert die Daten und zeigt Geräteaktivität und statistische Kennzahlen. Die Cloud-Anwendung wird mit Docker Compose gestartet.

Die Entwicklung ist in drei aufeinander aufbauende Termine unterteilt:

| Termin | Schwerpunkt | Dokumentation |
| --- | --- | --- |
| **1 – MQTT** | Pico W, DHT11, WLAN, MQTT-Telemetrie und Gerätestatus | [Termin 1](Termin_1_MQTT/README.md) |
| **2 – Netzwerke** | HTTP-API (`/config`, `/status`), OpenAPI und automatisierte Tests | [Termin 2](Termin_2_Netzwerke/README.md) |
| **3 – Cloud** | MQTT-Empfänger, CSV, SQLite, Streamlit und Docker Compose | [Termin 3](Termin_3_Cloud/README.md) |

## 2. Systemarchitektur

```text
DHT11 (Temperatur / Feuchtigkeit)
              |
              v
   Raspberry Pi Pico W (CircuitPython)
       |                    |
       | MQTT / TCP 1883    | HTTP / TCP 80 (lokales Netz)
       v                    v
 Externer MQTT-Broker    GET /config, POST /config,
       |                 GET /status, GET /
       |
       | MQTT-Subscription
       v
  Python-MQTT-Empfänger (Docker)
       |
       +------> CSV-Datei
       |
       +------> SQLite-Datenbank <------ Streamlit-Dashboard (Docker)
                                           |
                                           v
                                   http://localhost:8501
```

Der Pico verwendet außerdem NTP zur Ermittlung von UTC-Zeitstempeln. Der MQTT-Broker ist extern; er wird nicht als Teil von Docker Compose betrieben.

## 3. Repository-Struktur

```text
MECH-M-3-IIoT/
├── README.md                       # Projektübersicht (diese Datei)
├── .gitignore                      # Ausnahmen für Git
├── Termin_1_MQTT/
│   ├── README.md
│   ├── code.py                      # Pico-Firmware (identisch mit Termin 2)
│   └── settings.toml               # Konfiguration (identisch mit Termin 2)
├── Termin_2_Netzwerke/
│   ├── README.md
│   ├── code.py                      # Aktuelle Firmware mit HTTP-API
│   ├── settings.toml               # Konfiguration, Zugangsdaten nur als Platzhalter
│   └── tests/
│       ├── test_http_api.py        # 17 pytest-Testdurchläufe
│       └── test_openapi_schemathesis.py  # Prüfung gegen openapi.yaml (Schemathesis)
├── Termin_3_Cloud/
│   ├── README.md
│   ├── compose.yaml                # Docker-Compose-Datei der Cloud-Lösung
│   ├── .env.example                # Vorlage für .env (MQTT-Zugangsdaten)
│   ├── mqtt_receiver.py
│   ├── dashboard.py
│   ├── settings.toml
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .dockerignore
├── docs/                           # Kursunterlagen und Spezifikationen (openapi.yaml, asyncapi.yaml)
└── src/                            # Firmware-Vorlagen des Kurses; lib/toml.py wird auf den Pico kopiert
```

**Wo liegt was?** Die Firmware liegt in `Termin_2_Netzwerke/code.py`, die HTTP-API-Tests in `Termin_2_Netzwerke/tests/` und die Container-Lösung in `Termin_3_Cloud/` (Compose-Datei: `Termin_3_Cloud/compose.yaml`). Die Firmware folgt der Klassenstruktur der Kursvorlage `src/raspi_firmware/code.py`; die Vorlage selbst liegt unverändert unter `src/`. Von dort wird nur `src/raspi_firmware/lib/toml.py` auf den Pico kopiert.

**Nur lokal, nicht in Git:** echte WLAN-/MQTT-Passwörter (nur in der `settings.toml` auf dem Pico), `.env`, virtuelle Python-Umgebungen sowie der Ordner `Termin_3_Cloud/data/` mit CSV- und SQLite-Dateien.

`code.py` und `settings.toml` in `Termin_1_MQTT/` und `Termin_2_Netzwerke/` sind identisch. Auf den Pico wird die Fassung aus `Termin_2_Netzwerke/` kopiert.

## 4. Hardware und Voraussetzungen

- Raspberry Pi Pico W mit CircuitPython
- DHT11 mit 10 kΩ Pull-up: VCC an Pin 36 (3V3), DATA an Pin 29 (GP22), GND an Pin 28 (Details: [Termin 1](Termin_1_MQTT/README.md#3-hardware-und-software))
- WLAN mit Zugang zum externen MQTT-Broker
- Passende CircuitPython-Bibliotheken (`adafruit_dht`, `adafruit_ntp`, `adafruit_minimqtt`, `adafruit_connection_manager`, `adafruit_ticks`) und `toml.py` aus `src/raspi_firmware/lib/`
- Für API-Tests: Python 3 mit `pytest` und `schemathesis` auf dem Computer
- Für die Cloud-Anwendung: Docker Engine / Docker Desktop mit Docker Compose

## 5. Pico W einrichten

1. CircuitPython auf dem Pico W installieren und das Laufwerk `CIRCUITPY` öffnen.
2. Die aktuelle Firmware (`Termin_2_Netzwerke/code.py`) und `Termin_2_Netzwerke/settings.toml` in das Stammverzeichnis von `CIRCUITPY` kopieren.
3. Die benötigten CircuitPython-Bibliotheken und `src/raspi_firmware/lib/toml.py` nach `CIRCUITPY/lib/` kopieren.
4. In der `settings.toml` **auf dem Pico** die Zugangsdaten für das vorhandene WLAN und den Broker eintragen:

   ```toml
   wifi_ssid = "DEIN_WLAN"              # nur 2,4-GHz-Netze
   wifi_password = "DEIN_WLAN_PASSWORT"
   mqtt_username = "bobm"
   mqtt_password = "In Vorlesung erfragen"
   ```

5. Den Pico starten und auf der seriellen Konsole (115200 Baud) die WLAN-Verbindung, IP-Adresse und MQTT-Verbindung prüfen. Die Onboard-LED blinkt, solange das WLAN nicht verbunden ist, und leuchtet bei bestehender MQTT-Verbindung.

**Wichtig:** Die echten Zugangsdaten nur in die Kopie auf `CIRCUITPY` eintragen. Die `settings.toml` im Repository enthält Platzhalter und darf nicht mit echten Passwörtern committet werden.

Alle Einstellungen (Zugangsdaten, `device_id`, MQTT-Topics, Sensorpin, Messintervall) werden beim Start aus der Pico-`settings.toml` geladen. Der Startwert für `reading_interval_seconds` beträgt gemäß der umgesetzten HTTP-API mindestens **2** (Ganzzahl).

Weitere Details: [Termin 1](Termin_1_MQTT/README.md) und [Termin 2](Termin_2_Netzwerke/README.md).

## 6. HTTP-API und Tests (Termin 2)

Der Pico stellt im lokalen WLAN auf TCP-Port **80** folgende Endpunkte bereit:

| Methode | Endpunkt | Zweck |
| --- | --- | --- |
| `GET` | `/` | Einfacher Erreichbarkeitstest |
| `GET` | `/config` | Aktuelle Konfiguration lesen |
| `POST` | `/config` | Messintervall während der Laufzeit ändern |
| `GET` | `/status` | Gerätestatus, Laufzeit, Verbindungen und letzte Messwerte |

Beispiel (Pico-IP gegebenenfalls anpassen):

```powershell
curl.exe http://172.20.10.5/status
```

Die API orientiert sich an der verbindlichen **OpenAPI-Spezifikation 1.2.0**. Ungültige Konfigurationswerte werden mit HTTP 400 abgewiesen. Das Intervall muss eine Ganzzahl von mindestens 2 Sekunden sein. Änderungen über `POST /config` gelten sofort. Anschließend versucht die Firmware, sie in `settings.toml` zu speichern; ist `CIRCUITPY` schreibgeschützt (Standard), meldet die Antwort `"saved": false` mit `"save_error"`, und nach einem Neustart gilt wieder der alte Wert.

```bash
curl -X POST http://172.20.10.5/config -H "Content-Type: application/json" -d '{"reading_interval_seconds": 10}'
```

Automatisierte Tests aus dem Repository-Hauptordner ausführen:

```powershell
python -m pip install pytest schemathesis
python -m pytest .\Termin_2_Netzwerke\tests -v
```

Das führt die 17 `pytest`-Tests und die Schemathesis-Prüfung gegen `docs/iot-specs/openapi.yaml` aus. Details in [Termin 2, Abschnitt 7.1](Termin_2_Netzwerke/README.md#71-openapi-tests-mit-schemathesis).

**Letzter bestätigter Testlauf:** 17 von 17 `pytest`-Tests bestanden (10.11.2026, realer Pico, Firmware vor dem Umbau auf die Klassenstruktur; TODO: beide Testdateien mit der aktuellen Firmware am Pico wiederholen). Der Computer muss den Pico über das WLAN erreichen können. In der Testdatei ist eine Beispiel-IP hinterlegt; alternativ kann `PICO_BASE_URL` gesetzt werden.

## 7. Cloud-Anwendung mit Docker Compose starten (Termin 3)

**Voraussetzungen:** Git und Docker Desktop (bzw. Docker Engine mit Compose-Plugin). Der Rechner braucht ausgehenden Zugriff auf den Broker `158.180.44.197:1883`.

Vom Klonen bis zum laufenden System (PowerShell):

```powershell
git clone https://github.com/Witly429/MECH-M-3-IIoT.git
cd MECH-M-3-IIoT\Termin_3_Cloud
Copy-Item .env.example .env
notepad .env
docker compose up -d --build
docker compose ps
```

Unter Linux/macOS statt `Copy-Item` bzw. `notepad`: `cp .env.example .env` und einen beliebigen Editor verwenden.

In der `.env` das MQTT-Passwort eintragen (Benutzername `bobm` ist vorbelegt):

```dotenv
MQTT_USERNAME=bobm
MQTT_PASSWORD=DEIN_MQTT_PASSWORT
```

Die `.env` steht in `.gitignore` und bleibt außerhalb von Git. Ohne `.env` bricht `docker compose up` mit „env file not found“ ab. Die Broker-Adresse, Topic-Wildcards und Pfade stehen in `Termin_3_Cloud/settings.toml`.

`docker compose ps` muss die Dienste `mqtt_receiver` und `dashboard` als `running` anzeigen.

Dashboard im Browser öffnen: **http://localhost:8501**

Zur Fehlersuche und zum Beenden:

```powershell
docker compose logs --tail=50 mqtt_receiver
docker compose logs --tail=50 dashboard
docker compose down
```

Docker Compose startet zwei Dienste: `mqtt_receiver` und `dashboard`. Beide greifen auf den eingebundenen Host-Ordner `Termin_3_Cloud/data/` zu; darin bleiben die Messwerte bei einem normalen Container-Neustart erhalten. Beim ersten Start wird der Ordner gegebenenfalls neu angelegt. Er ist nicht Teil des Repositorys.

**Bestätigter Projektstand:** Beide Container wurden unter Docker Desktop erfolgreich gestartet; MQTT-Empfang und Dashboard wurden geprüft. Ein vollständiger Persistenztest nach `docker compose down` und anschließendem Start ist bei der Endabnahme zusätzlich empfehlenswert.

Weitere Details: [Termin 3](Termin_3_Cloud/README.md).

## 8. Datenspeicherung und Dashboard

Der MQTT-Empfänger liest Sensormeldungen über Wildcard-Topics wie `iiot/group/+/sensor/+/state` und Statusmeldungen über `iiot/group/+/status`.

Die SQLite-Datenbank enthält die Tabellen:

- `measurements`: Messwerte mit Zeitstempel, Gerätekennung, Sensortyp, Wert und Einheit
- `sensors`: automatisch erkannte Geräte und Messkanäle mit `first_seen` und `last_seen`
- `group_status`: zuletzt empfangene MQTT-Statusmeldungen

Das Dashboard zeigt die Sensorübersicht und die letzte Aktivität, erlaubt die Auswahl von Gruppe, Gerät und Messgröße und visualisiert Zeitverlauf, letzten Messwert, Mittelwert, Minimum und Maximum. Die Ansicht aktualisiert sich etwa alle fünf Sekunden.

## 9. Netzwerk und Sicherheit

| Verbindung | Richtung | Protokoll / Port | Zweck |
| --- | --- | --- | --- |
| Pico → MQTT-Broker | Ausgehend | TCP 1883 | Sensordaten und Status |
| Pico → DNS-Resolver | Ausgehend | UDP/TCP 53 | Namen des NTP-Servers auflösen |
| Pico → NTP-Server (`0.adafruit.pool.ntp.org`) | Ausgehend | UDP 123 | UTC-Zeitstempel |
| Laptop → Pico | Im lokalen Netz | TCP 80 | HTTP-API und Konfiguration |
| Laptop (Docker-Empfänger) → MQTT-Broker | Ausgehend | TCP 1883 | Daten für Datenbank und Dashboard |
| Browser → Dashboard | Lokal auf dem Host | TCP 8501 | Visualisierung |

Ausführlich, inklusive WLAN-Anforderungen und Möglichkeiten für Fernzugriff: [Termin 2, Abschnitt 9](Termin_2_Netzwerke/README.md#9-netzwerkintegration-und-firewall).

Die Geräte müssen entsprechend den lokalen Firewall- und WLAN-Regeln erreichbar sein. Die HTTP-API verwendet **kein TLS und keine Authentifizierung** und sollte nicht ungeschützt ins Internet freigegeben werden. Auch das hier verwendete MQTT-Setup auf Port 1883 ist ohne zusätzliche TLS-Konfiguration unverschlüsselt.

Vor einem öffentlichen GitHub-Push sicherstellen, dass **keine Passwörter (auch nicht in `settings.toml`), Tokens, `.env`- oder Messdaten-Dateien** im Repository oder in seiner Git-Historie enthalten sind.

## 10. Bekannte Grenzen

- Ohne beschreibbares `CIRCUITPY` gilt eine Änderung über `POST /config` nur bis zum nächsten Neustart.
- Die HTTP-API ist lokal erreichbar; ein abgesicherter Fernzugriff (z. B. VPN) ist nicht implementiert.
- In der aktuellen Tabelle `measurements` ist kein `group_name` gespeichert. Falls verschiedene Gruppen dieselbe `sensor_id` und denselben `sensor_type` verwenden, könnten die Messwerte in der Analyse vermischt werden.
- Der Dashboard-Gerätestatus kombiniert MQTT-Status und Zeit seit dem letzten Messwert. Diese Heuristik ersetzt keine kontinuierliche Ende-zu-Ende-Erreichbarkeitsprüfung.

## 11. Quellen und Kursmaterial

- [MCI – Kursübersicht und Bewertung](https://jhumci.github.io/MECH-M-3-IIoT/)
- [MCI – Termin 2: Netzwerke](https://jhumci.github.io/MECH-M-3-IIoT/docs/Termin_2_Netzwerke)
- [MCI – Termin 3: Cloud](https://jhumci.github.io/MECH-M-3-IIoT/docs/Termin_3_Cloud.html)
- [OpenAPI-Spezifikation](https://github.com/jhumci/MECH-M-3-IIoT/blob/main/docs/iot-specs/openapi.yaml)
- [Original-Repositories des Kurses](https://github.com/jhumci/MECH-M-3-IIoT)

Die detaillierten Einrichtungsschritte und die terminbezogenen Anforderungen befinden sich jeweils in den Unterordnern.
