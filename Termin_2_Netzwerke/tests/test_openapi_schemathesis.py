"""
OpenAPI-Tests mit Schemathesis für Termin 2 (OpenAPI 1.2.0).

Schemathesis liest docs/iot-specs/openapi.yaml und erzeugt daraus
automatisch viele Anfragen an GET /config, POST /config und GET /status.
Jede Antwort wird gegen die Spezifikation geprüft: Statuscode,
Content-Type, JSON-Schema der Antwort, kein Serverfehler (5xx),
gültige Daten werden angenommen und ungültige mit 400 abgelehnt.

Aufruf im Repository-Hauptverzeichnis:
    python -m pip install schemathesis
    python -m pytest Termin_2_Netzwerke/tests/test_openapi_schemathesis.py -v

Die URL des Pico kann wie bei test_http_api.py mit der Umgebungsvariable
PICO_BASE_URL überschrieben werden.

Schemathesis setzt beim Testen zufällige, gültige Messintervalle.
Das ursprüngliche Intervall wird deshalb vorher gelesen und am Ende
wiederhergestellt.
"""

import json
import os
import urllib.request
from pathlib import Path

import pytest

schemathesis = pytest.importorskip("schemathesis")
from hypothesis import settings


BASE_URL = os.environ.get(
    "PICO_BASE_URL",
    "http://172.20.10.5"
).rstrip("/")

SPEC_PATH = Path(__file__).resolve().parents[2] / "docs" / "iot-specs" / "openapi.yaml"

# Der Pico beantwortet Anfragen nacheinander; wenige Beispiele pro
# Endpunkt reichen und halten die Laufzeit kurz.
MAX_EXAMPLES = 30

schema = schemathesis.openapi.from_path(SPEC_PATH)


def _get_interval():
    with urllib.request.urlopen(BASE_URL + "/config", timeout=5) as response:
        return json.loads(response.read())["reading_interval_seconds"]


def _set_interval(interval):
    body = json.dumps({"reading_interval_seconds": interval}).encode("utf-8")
    request = urllib.request.Request(
        BASE_URL + "/config",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    urllib.request.urlopen(request, timeout=5).close()


@pytest.fixture(scope="module", autouse=True)
def restore_interval():
    """Ursprüngliches Messintervall nach allen Tests wiederherstellen."""
    original = _get_interval()
    yield
    _set_interval(original)


@schema.parametrize()
@settings(max_examples=MAX_EXAMPLES, deadline=None)
def test_api_matches_openapi(case):
    case.call_and_validate(base_url=BASE_URL, timeout=5)
