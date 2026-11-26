# Termin 2 – Netzwerke und HTTP-API

**MCI · Industrial Internet of Things (IIoT) · Wintersemester 2026/27**  
**Hardware:** Raspberry Pi Pico W mit DHT11 · **Firmware:** CircuitPython

## 1. Projektübersicht

In Termin 2 wird die MQTT-Sensoranwendung aus Termin 1 um eine lokale **HTTP-API** erweitert. Der Raspberry Pi Pico W misst weiterhin Temperatur und relative Luftfeuchtigkeit und sendet sie an einen MQTT-Broker. Zusätzlich beantwortet er HTTP-Anfragen auf **TCP-Port 80**.

Über die Schnittstelle lassen sich die aktuelle Konfiguration und der Gerätestatus abrufen. Das Messintervall kann zur Laufzeit geändert werden. Die API orientiert sich an der für den Kurs verbindlichen **OpenAPI-Spezifikation Version 1.2.0**.

**Umgesetzte Funktionen:**

- `GET /` als einfacher Erreichbarkeitstest
- `GET /config` zum Auslesen der Konfiguration
- `POST /config` zum Ändern des Messintervalls im laufenden Betrieb
- `GET /status` für Gerätestatus und letzte Sensorwerte
- JSON-Antworten und geeignete HTTP-Statuscodes (`200`, `400`, `404`, `405`)
- Integration von HTTP, MQTT und Sensormessung in der Pico-Hauptschleife
- Automatisierte Tests mit `pytest`
- Automatische Prüfung gegen `openapi.yaml` mit **Schemathesis**

**Testergebnis:** Die **17 automatisierten Testfälle** wurden am 10.11.2026 vom Projektteam gegen den realen Pico W ausgeführt und waren **alle erfolgreich** (`17 passed`). TODO: nach dem Umbau der Firmware auf die Klassenstruktur der Vorlage beide Testdateien (pytest und Schemathesis) erneut am Pico ausführen und Datum aktualisieren.

## 2. Systemarchitektur

```text
                        Lokales WLAN / Hotspot
  +------------------+                         +-----------------------+
  | Laptop           | -- HTTP / TCP 80 ----> | Raspberry Pi Pico W   |
  | Browser / curl   |                         | CircuitPython         |
  | pytest           | <--- JSON / Text ----- | HTTP-Server           |
  +------------------+                         |                       |
                                               | DHT11 an GP22         |
                                               | MQTT-Client           |
                                               +-----------+-----------+
                                                           |
                                                           | MQTT / TCP 1883
                                                           v
                                               +-----------------------+
                                               | Externer MQTT-Broker  |
                                               +-----------------------+

  NTP-Zeitserver -- UDP 123 --> Pico W (UTC-Zeitstempel)
```

Der HTTP-Server wurde in CircuitPython direkt mit `socketpool` umgesetzt. Er läuft auf dem Pico selbst; auf dem Laptop wird dafür keine Serveranwendung benötigt.

## 3. Dateien im Repository

```text
MECH-M-3-IIoT/
├── .gitignore
├── Termin_1_MQTT/
├── Termin_2_Netzwerke/
│   ├── code.py                 # Pico-Firmware: MQTT, DHT11 und HTTP-API
│   ├── settings.toml           # Konfiguration mit Platzhaltern für Zugangsdaten
│   ├── tests/
│   │   ├── test_http_api.py    # Automatisierte HTTP-API-Tests (pytest)
│   │   └── test_openapi_schemathesis.py  # Prüfung gegen openapi.yaml (Schemathesis)
│   └── README.md               # Diese Dokumentation
├── Termin_3_Cloud/
└── src/raspi_firmware/lib/toml.py  # TOML-Parser aus der Kursvorlage (wird auf den Pico kopiert)
```

**Nicht im Git-Repository speichern:** echte WLAN- oder MQTT-Passwörter, `.env` und lokale Messdaten. Die `settings.toml` im Repository enthält nur Platzhalter; die echten Zugangsdaten stehen ausschließlich in der Kopie auf dem Laufwerk `CIRCUITPY`.

## 4. Hardware und Software

| Komponente | Aufgabe |
| --- | --- |
| Raspberry Pi Pico W | WLAN-fähiger Mikrocontroller und HTTP-Server |
| DHT11 an GP22 | Temperatur- und Feuchtigkeitsmessung |
| CircuitPython | Ausführung der Firmware |
| `wifi`, `socketpool`, `board` | Netzwerk und GPIO des Pico |
| `adafruit_dht` | DHT11 auslesen |
| `adafruit_minimqtt` | MQTT-Daten versenden |
| `adafruit_ntp` | UTC-Uhrzeit beziehen |
| Python 3 und `pytest` auf dem Laptop | Automatisierte API-Tests |

Die zusätzlichen CircuitPython-Bibliotheken und ihre Abhängigkeiten müssen passend zur installierten CircuitPython-Version auf dem Pico im Verzeichnis `CIRCUITPY/lib/` liegen. Dazu kommt `toml.py` aus `src/raspi_firmware/lib/`. Die vollständige Liste steht in [Termin 1, Abschnitt 4](../Termin_1_MQTT/README.md#4-dateien-auf-dem-pico).

## 5. Einrichtung und Konfiguration

1. CircuitPython auf dem Pico W installieren.
2. `code.py` und `settings.toml` aus `Termin_2_Netzwerke/` in das Stammverzeichnis des Laufwerks `CIRCUITPY` kopieren.
3. Die benötigten Bibliotheken und `toml.py` in `CIRCUITPY/lib/` bereitstellen.
4. In der `settings.toml` **auf dem Pico** `wifi_ssid`, `wifi_password` und `mqtt_password` eintragen.
5. Pico und Test-Laptop mit demselben erreichbaren WLAN verbinden.
6. Die serielle Ausgabe kontrollieren. Sie zeigt unter anderem die IP-Adresse des Pico und den Start des HTTP-Servers auf Port 80 an.

### Einstellungen (`settings.toml`)

Die Firmware liest die Konfiguration beim Start über `lib/toml.py` ein (Klasse `ConfigManager`). Darin stehen auch die WLAN- und MQTT-Zugangsdaten, im Repository nur als Platzhalter:

```toml
wifi_ssid = "DEIN_WLAN"
wifi_password = "DEIN_WLAN_PASSWORT"
mqtt_password = "In Vorlesung erfragen"
reading_interval_seconds = 2
```

`reading_interval_seconds` muss eine **Ganzzahl ab 2 Sekunden** sein. Weitere Einstellungen umfassen Gerätekennung, Sensor-Pin, Broker, MQTT-Topics, Statusmeldungen und Keep-Alive.

### Speichern der Konfiguration

`POST /config` übernimmt das neue Intervall **sofort im laufenden Betrieb** und versucht danach, es mit `ConfigManager.save_settings()` in `settings.toml` zu speichern. Standardmäßig ist das Laufwerk `CIRCUITPY` für den Pico schreibgeschützt; das Speichern scheitert dann mit einem `OSError`. Dieser Fehler wird in der Antwort gemeldet (`"saved": false` und `"save_error"`) und in der seriellen Konsole ausgegeben. Nach einem Neustart gilt in diesem Fall wieder der Wert aus `settings.toml`. Ein dauerhaftes Speichern per `boot.py` ist nicht umgesetzt.

## 6. HTTP-API

**Basisadresse:** `http://<PICO_IP>`  
**Protokoll:** HTTP ohne TLS · **Port:** 80

| Methode | Pfad | Beschreibung | Antwort |
| --- | --- | --- | --- |
| `GET` | `/` | Erreichbarkeit prüfen | `200`, Text `pico laeuft` |
| `GET` | `/config` | Aktuelle Konfiguration auslesen | `200`, JSON |
| `POST` | `/config` | Messintervall ändern | `200` oder `400`, JSON |
| `GET` | `/status` | Gerätestatus und letzte Messwerte | `200`, JSON |
| Andere Methode auf bekanntem Pfad | – | Methode nicht erlaubt | `405`, JSON, Header `Allow` |
| Unbekannter Pfad | – | Endpunkt nicht gefunden | `404`, JSON |

Die folgenden Beispiele verwenden die **während der Entwicklung genutzte** Pico-IP `172.20.10.5`. Sie kann sich ändern; maßgeblich ist die IP aus der seriellen Ausgabe des Pico.

### 6.1 `GET /` – Verbindung prüfen

```powershell
curl.exe http://172.20.10.5/
```

Erwartete Textantwort:

```text
pico laeuft
```

### 6.2 `GET /config` – Konfiguration auslesen

```powershell
curl.exe http://172.20.10.5/config
```

Beispielantwort:

```json
{
  "device_id": "pico-hvw-resch-jacobs-doleschel-01",
  "reading_interval_seconds": 2
}
```

Die `device_id` stammt aus der konkreten `settings.toml` und kann bei einem anderen Gerät anders lauten.

### 6.3 `POST /config` – Messintervall ändern

Der folgende PowerShell-Befehl setzt das Intervall auf fünf Sekunden:

```powershell
$body = @{ reading_interval_seconds = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://172.20.10.5/config" -Method Post -ContentType "application/json" -Body $body
```

Mit `curl` (in PowerShell `curl.exe` verwenden):

```bash
curl -X POST http://172.20.10.5/config -H "Content-Type: application/json" -d '{"reading_interval_seconds": 5}'
```

Beispielantwort bei schreibgeschütztem `CIRCUITPY`:

```json
{
  "device_id": "pico-hvw-resch-jacobs-doleschel-01",
  "reading_interval_seconds": 5,
  "saved": false,
  "save_error": "settings.toml konnte nicht gespeichert werden: OSError(30, ...)"
}
```

Anschließend kann das neue Intervall mit `GET /config` überprüft werden. Der Sensor sendet ab sofort im neuen Intervall.

**Validierung gemäß OpenAPI 1.2.0:** Nur ganze Zahlen von mindestens `2` werden akzeptiert. Beispiele:

| Übermittelter Wert | Erwarteter HTTP-Status |
| --- | --- |
| `2`, `5`, `120` | `200 OK` |
| `1`, `0`, `-5` | `400 Bad Request` |
| `2.5`, `"5"`, `true`, `null` | `400 Bad Request` |
| Fehlendes Feld oder fehlerhaftes JSON | `400 Bad Request` |
| Nur `device_id` ohne `reading_interval_seconds` | `400 Bad Request` |
| Zusätzliche Felder neben einem gültigen Intervall, z. B. `device_id` | `200 OK`, Felder werden ignoriert und unter `ignored_fields` genannt |

Zusätzliche Felder werden ignoriert statt abgelehnt, weil das Schema `ConfigUpdate` in `openapi.yaml` sie erlaubt. Schemathesis prüft genau das.

Eine fehlgeschlagene Konfigurationsanfrage liefert beispielsweise:

```json
{"error": "reading_interval_seconds muss eine Ganzzahl >= 2 sein"}
```

Die Gerätekennung `device_id` kann nicht über diesen Endpunkt geändert werden.

### 6.4 `GET /status` – Gerätestatus

```powershell
curl.exe http://172.20.10.5/status
```

Beispielantwort (Werte zur Veranschaulichung):

```json
{
  "device_id": "pico-hvw-resch-jacobs-doleschel-01",
  "uptime_seconds": 28,
  "wifi_connected": true,
  "mqtt_connected": true,
  "last_telemetry": {
    "timestamp": "2026-11-10T13:18:53Z",
    "value": 23.2,
    "unit": "°C"
  },
  "last_humidity_percent": 46,
  "reading_interval_seconds": 2
}
```

Die ersten sechs Felder entsprechen den Pflichtfeldern der OpenAPI-Spezifikation:

| Feld | Bedeutung |
| --- | --- |
| `device_id` | Eindeutige Gerätekennung |
| `uptime_seconds` | Laufzeit seit Programmstart |
| `wifi_connected` | Status der WLAN-Verbindung |
| `mqtt_connected` | Status der MQTT-Verbindung laut Firmware |
| `last_telemetry` | Letzte Temperaturmessung mit UTC-Zeitstempel und Einheit `°C` |
| `last_humidity_percent` | Letzte gemessene relative Luftfeuchtigkeit |

Vor der ersten erfolgreichen Messung können `last_telemetry` und `last_humidity_percent` den Wert `null` haben. `last_telemetry` ist die letzte **erfolgreich gesendete** Temperaturmessung. Das Feld `reading_interval_seconds` ist eine zusätzliche Information, die laut `openapi.yaml` erlaubt ist.

## 7. Automatisierte Tests mit `pytest`

Die Tests befinden sich unter `tests/test_http_api.py` und werden **auf dem Laptop gegen den laufenden Pico** ausgeführt, nicht auf dem Mikrocontroller.

### Installation

```powershell
python -m pip install pytest
```

Alternativ kann eine vorhandene Python-Umgebung benutzt werden, in der `pytest` installiert ist.

### Tests starten

Im Hauptverzeichnis des Repositorys (`MECH-M-3-IIoT`):

```powershell
python -m pytest .\Termin_2_Netzwerke\tests\test_http_api.py -v
```

Wenn die virtuelle Python-Umgebung von Termin 3 genutzt wird:

```powershell
.\Termin_3_Cloud\.venv\Scripts\python.exe -m pytest .\Termin_2_Netzwerke\tests\test_http_api.py -v
```

Die Testdatei verwendet standardmäßig `http://172.20.10.5`. Die Adresse kann ohne Codeänderung in PowerShell überschrieben werden:

```powershell
$env:PICO_BASE_URL = "http://172.20.10.5"
python -m pytest .\Termin_2_Netzwerke\tests\test_http_api.py -v
```

### Abgedeckte Testfälle

| Test | Prüfung |
| --- | --- |
| `test_root` | `GET /` antwortet mit HTTP 200 |
| `test_get_config` | Geräte-ID und Ganzzahl-Intervall ab 2 Sekunden |
| `test_get_status` | Pflichtfelder, Typen und Temperatur-Zeitstempel |
| `test_post_config` | Intervall ändern, auslesen und wiederherstellen |
| `test_404` | Unbekannter Pfad führt zu 404 |
| `test_405` | Nicht erlaubte Methode führt zu 405 |
| `test_invalid_config` | Sieben ungültige Werte werden separat getestet |
| `test_missing_config_field` | Fehlender Konfigurationsparameter führt zu 400 |
| `test_malformed_json` | Fehlerhaftes JSON führt zu 400 |
| `test_device_id_not_changeable` | Änderung allein über `device_id` wird abgewiesen |
| `test_server_still_responds` | Server funktioniert nach ungültigen Anfragen weiter |

Die Parametrisierung von `test_invalid_config` erzeugt sieben einzelne Testdurchläufe. Insgesamt werden somit **17 Tests** ausgeführt.

**Zuletzt gemeldetes Ergebnis (10.11.2026):**

```text
17 passed
```

Der Test `test_post_config` stellt das ursprüngliche Messintervall in einem `finally`-Block wieder her. Die Tests prüfen die genannten Anwendungsfälle; die vollständige Prüfung gegen die OpenAPI-Spezifikation übernimmt Schemathesis (Abschnitt 7.1).

### 7.1 OpenAPI-Tests mit Schemathesis

[Schemathesis](https://schemathesis.readthedocs.io/) liest die verbindliche Spezifikation `docs/iot-specs/openapi.yaml` und erzeugt daraus automatisch Anfragen an `GET /config`, `POST /config` und `GET /status`, auch mit zufälligen gültigen und ungültigen Werten. Jede Antwort wird gegen die Spezifikation geprüft:

- kein Serverfehler (`5xx`)
- dokumentierter Statuscode und Content-Type
- Antwort-JSON passt zum Schema (`Config`, `ConfigUpdate`, `DeviceStatus`)
- gültige Anfragen werden angenommen, ungültige mit `400` abgelehnt
- nicht erlaubte Methoden liefern `405` mit `Allow`-Header

Installation und Aufruf im Hauptverzeichnis des Repositorys:

```powershell
python -m pip install schemathesis
$env:PICO_BASE_URL = "http://172.20.10.5"
python -m pytest .\Termin_2_Netzwerke\tests\test_openapi_schemathesis.py -v
```

Die Testdatei liest vorher das aktuelle Messintervall und stellt es am Ende wieder her, weil Schemathesis zufällige gültige Intervalle setzt. Pro Endpunkt werden 30 Beispiele erzeugt (`MAX_EXAMPLES` in der Testdatei), damit der Pico nicht überlastet wird.

Alternativ kann die Kommandozeile von Schemathesis verwendet werden. Sie testet etwas gründlicher, stellt das Intervall aber **nicht** wieder her:

```powershell
schemathesis run .\docs\iot-specs\openapi.yaml --url http://172.20.10.5 --workers 1 --max-examples 30
```

Danach das Intervall wieder auf den gewünschten Wert setzen (siehe `POST /config` oben).

Schemathesis hat bei der Entwicklung zwei Abweichungen von der Spezifikation gefunden, die behoben wurden: Zusätzliche Felder in `POST /config` wurden abgelehnt, obwohl `ConfigUpdate` sie erlaubt, und bei `405` fehlte der `Allow`-Header.

## 8. Technische Umsetzung

- Die Firmware folgt der Struktur der Kursvorlage `src/raspi_firmware/code.py`; die HTTP-API steckt in der Klasse `WebServer` (`start()`, `poll()`, `_handle_get_request()`, `_handle_post_request()`).
- HTTP-Listen-Socket auf `0.0.0.0:80`, bereitgestellt über `socketpool`.
- `accept()` verwendet einen nicht blockierenden Socket, damit die Hauptschleife nicht dauerhaft auf einen HTTP-Client wartet.
- `loop()` von MiniMQTT wartet bis zu einer Sekunde auf eingehende Nachrichten. Da nichts abonniert ist, wird es nur alle 10 Sekunden für das Keep-Alive aufgerufen. HTTP-Anfragen werden dadurch in der Regel ohne Verzögerung beantwortet.
- `SO_REUSEADDR` und ein verzögerter erneuter Startversuch helfen bei Socket-Problemen nach einem Neustart.
- HTTP-Header und Request-Body werden getrennt eingelesen. Die Implementierung berücksichtigt `Content-Length` und in mehreren Paketen eintreffende Anfragen.
- Header und Body sind auf 4096 beziehungsweise 2048 Bytes begrenzt. Eine kaputte Anfragezeile oder `Content-Length` wird mit `400` beantwortet.
- Client-Verbindungen werden nach der Bearbeitung geschlossen.
- Das Messintervall wird in jedem Schleifendurchlauf aus dem `ConfigManager` gelesen; eine Änderung über `POST /config` gilt daher sofort.

Die Firmware und der HTTP-Server werden im selben CircuitPython-Prozess ausgeführt. Die Verarbeitung ist nicht parallel; längere Netzwerkoperationen können daher die Reaktionszeit beeinflussen.

## 9. Netzwerkintegration und Firewall

Die örtliche IT-Abteilung muss das 2,4-GHz-WLAN und erforderliche Verbindungen freigeben. Bei Firewall-Whitelists sind folgende Kommunikationswege relevant:

| Richtung | Kommunikationspartner | Protokoll / Port | Zweck |
| --- | --- | --- | --- |
| Pico → MQTT-Broker | `158.180.44.197` | TCP `1883` | MQTT-Messwerte und Gerätestatus |
| Pico → DNS-Resolver | DNS-Server aus DHCP | UDP/TCP `53` | Namen des NTP-Servers auflösen |
| Pico → NTP-Server | `0.adafruit.pool.ntp.org` (Standard von `adafruit_ntp`) | UDP `123` | UTC-Zeitsynchronisation |
| Laptop → Pico | Lokaler Test-/Administrationsrechner | TCP `80` | HTTP-API aufrufen |
| Laptop (Docker-Empfänger) → MQTT-Broker | `158.180.44.197` | TCP `1883` | Messwerte für Datenbank und Dashboard (Termin 3) |

Alle Verbindungen gehen vom Gerät nach außen, nur die HTTP-API wird von innen (Laptop → Pico) aufgerufen. Eingehende Verbindungen aus dem Internet sind nicht nötig.

Worauf die IT-Abteilung achten muss:

- **WLAN-Typ:** Der Pico W kann nur 2,4-GHz-Netze mit WPA2-Personal (Passwort). Netze mit Anmeldung per Benutzerkonto (WPA2-Enterprise / 802.1X) oder mit einer Login-Webseite (Captive Portal, z. B. Gäste-WLAN) funktionieren nicht. Gegebenenfalls ein eigenes IoT-WLAN bereitstellen.
- **DNS wird gebraucht:** Der NTP-Server wird über seinen Namen angesprochen. Ohne DNS bekommt der Pico keine Uhrzeit; er misst dann weiter, sendet aber keine Messwerte, weil ohne gültige Zeit kein Zeitstempel erzeugt werden kann.
- **NTP-Pool hat wechselnde IP-Adressen:** Hinter `pool.ntp.org` stehen viele Server, deren Adressen sich ändern. Eine Whitelist nur nach IP-Adresse reicht dafür nicht. Besser den Namen freigeben oder einen internen NTP-Server der Firma verwenden (Adresse dann im Code an `adafruit_ntp.NTP(..., server=...)` übergeben).
- **Port 1883 ist kein Standard-Webport:** Firmen-Firewalls lassen oft nur 80/443 nach außen zu. TCP 1883 zum Broker muss für den Pico und für den Rechner mit dem Docker-Empfänger ausdrücklich freigegeben werden.
- **Lokaler Zugriff auf die HTTP-API:** Laptop und Pico müssen sich im Netz erreichen. **Client Isolation**, getrennte VLANs oder interne Firewalls dürfen TCP 80 zum Pico nicht blockieren.
- **Feste Adresse:** Die IP des Pico kann sich durch DHCP ändern. Eine DHCP-Reservierung anhand der MAC-Adresse erleichtert den Zugriff und die Firewall-Regeln.
- **Gerät registrieren:** In vielen Firmennetzen müssen neue Geräte mit ihrer MAC-Adresse angemeldet werden. Die MAC-Adresse lässt sich in der seriellen Konsole (REPL) mit `import wifi; print(wifi.radio.mac_address)` abfragen.
- Nur die Ports und Ziele freigeben, die in der Tabelle stehen.

### Zugriff auf die HTTP-API aus der Ferne

Die HTTP-API ist im Moment nur im selben WLAN erreichbar. Möglichkeiten für einen Zugriff von außen:

| Möglichkeit | Vorteil | Gefahren und Hindernisse |
| --- | --- | --- |
| **Portweiterleitung** am Router auf Port 80 des Pico | Einfach einzurichten | Die API hat **keine Anmeldung und kein TLS**: Jeder im Internet könnte das Intervall ändern oder den Pico mit Anfragen überlasten. Die Firmen-Firewall blockiert eingehende Verbindungen meist. Bei Mobilfunk oder Carrier-Grade-NAT gibt es oft gar keine öffentliche IP. **Nicht empfohlen.** |
| **VPN** in das Standortnetz | Pico bleibt unsichtbar aus dem Internet, Zugriff nur für angemeldete Personen | Braucht VPN-Server und Zustimmung der IT-Abteilung an jedem Standort |
| **Gateway / Reverse Proxy** im Standortnetz (z. B. Raspberry Pi) mit TLS und Anmeldung | Verschlüsselung und Zugangskontrolle, die der Pico selbst nicht leisten kann | Zusätzliches Gerät, das gewartet und abgesichert werden muss |
| **Konfiguration über MQTT** statt HTTP (Pico abonniert ein Config-Topic) | Keine eingehende Verbindung nötig, funktioniert durch jede Firewall, die MQTT nach außen erlaubt | Broker braucht dann Zugriffsrechte pro Topic, sonst kann jede Gruppe die Konfiguration ändern. Im Projekt nicht umgesetzt |

Allgemein gilt: Klartext-HTTP und MQTT auf Port 1883 sind **unverschlüsselt**. Passwörter und Messwerte können im Netz mitgelesen werden. Für einen produktiven Einsatz wären MQTT über TLS (Port 8883), eigene Zugangsdaten pro Gerät und eine Anmeldung an der HTTP-API nötig. Diese Absicherungen sind im Projekt nicht umgesetzt.

## 10. Fehlerbehebung

| Problem | Mögliche Ursache / Lösung |
| --- | --- |
| `curl` läuft in einen Timeout | Pico-IP und WLAN prüfen; HTTP-Hauptschleife oder blockierende Operationen kontrollieren |
| `Connection refused` | Server nicht gestartet oder Port 80 nicht gebunden; serielle Pico-Ausgabe lesen |
| `404 Not Found` | Pfad falsch geschrieben |
| `405 Method Not Allowed` | Unzulässige HTTP-Methode verwendet |
| `400 Bad Request` bei `/config` | Intervall fehlt, ist kleiner als 2, keine Ganzzahl oder JSON fehlerhaft |
| `pytest` nicht gefunden | Richtige virtuelle Umgebung aktivieren oder `python -m pip install pytest` |
| API im Hotspot erreichbar, aber nicht im Standortnetz | Firewall, VLANs oder Client Isolation überprüfen |
| Messintervall nach Neustart zurückgesetzt | Erwartetes Verhalten bei schreibgeschütztem `CIRCUITPY` (`"saved": false` in der Antwort) |

## 11. Projektstand und Grenzen

**Erfolgreich umgesetzt und getestet:** HTTP-Endpunkte, Pflichtfelder, ganzzahliges Messintervall ab 2 Sekunden, Fehlerantworten, 17 automatisierte Testfälle und Prüfung gegen `openapi.yaml` mit Schemathesis.

**Bewusste Einschränkungen:**

- Die Konfiguration wird über HTTP sofort geändert; dauerhaft gespeichert wird sie nur, wenn `CIRCUITPY` für den Pico beschreibbar ist (kein `boot.py` umgesetzt).
- Die HTTP-API verfügt weder über TLS noch über Authentifizierung.
- Ein vollständiger Sicherheitstest oder Belastungstest wurde nicht durchgeführt.

**Vor der endgültigen Git-Abgabe noch prüfen:** In der `settings.toml` im Repository dürfen nur Platzhalter stehen, keine echten WLAN- oder MQTT-Passwörter.

## 12. Referenzen

- [MCI – Termin 2: Netzwerke und Aufgabenstellung](https://jhumci.github.io/MECH-M-3-IIoT/docs/Termin_2_Netzwerke)
- [Verbindliche OpenAPI-Spezifikation, Version 1.2.0](https://github.com/jhumci/MECH-M-3-IIoT/blob/main/docs/iot-specs/openapi.yaml)
- [MQTT-/Datenkonventionen](https://github.com/jhumci/MECH-M-3-IIoT/blob/main/docs/iot-specs/conventions.md)

---

**Einordnung:** Die MQTT-Grundlagen sind in [`../Termin_1_MQTT/`](../Termin_1_MQTT/) dokumentiert. Datenspeicherung, Streamlit-Dashboard und Docker Compose gehören zu [`../Termin_3_Cloud/`](../Termin_3_Cloud/).
