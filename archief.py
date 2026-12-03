"""Houdt een dagarchief bij van Rijn en Maas: per dag laagste, gemiddelde en hoogste stand en afvoer.

De bronnen geven zelf maar 30 dagen terug (Pegelonline en Waterwebservices). Dit script bewaart elke
afgelopen dag, zodat er na een jaar een jaar staat. Alleen standaardbibliotheek; draai het één keer per dag:

    python3 archief.py

Een dag die al in het bestand staat wordt nooit overschreven. Dagen zijn UTC-dagen en alleen volledige
dagen (vandaag telt pas morgen mee).
"""

from __future__ import annotations

import csv
import json
import sys
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

GEGEVENS = Path(__file__).parent / "data"
KOLOMMEN = ["datum", "meetpunt", "grootheid", "eenheid", "laagste", "gemiddelde", "hoogste", "metingen"]
USER_AGENT = "rivierafvoer-archief (open dagarchief van Rijn en Maas; github.com/clardale/rivierafvoer-archief)"
PEGEL = "https://pegelonline.wsv.de/webservices/rest-api/v2/"
WATERWEBSERVICES = "https://ddapi20-waterwebservices.rijkswaterstaat.nl/ONLINEWAARNEMINGENSERVICES/"
# Vulwaarden van de bron (99999 en dergelijke) zijn geen meting.
GRENS = {"W": 5000.0, "Q": 20000.0, "WATHTE": 5000.0}
MAAS = [
    ("eijsden.grens", "Eijsden grens", True),
    ("maastricht.sintpieter", "Maastricht Sint Pieter", True),
    ("roermond.boven", "Roermond", False),
    ("belfeld.boven", "Belfeld", False),
    ("venlo", "Venlo", True),
    ("sambeek.boven", "Sambeek", False),
    ("grave.boven", "Grave", False),
    ("megen.maas", "Megen", True),
    ("lith.boven", "Lith", False),
]


def _haal(url: str, lichaam: dict | None = None) -> object:
    verzoek = urllib.request.Request(
        url,
        json.dumps(lichaam).encode() if lichaam is not None else None,
        {"User-Agent": USER_AGENT, **({"Content-Type": "application/json"} if lichaam is not None else {})},
    )
    with urllib.request.urlopen(verzoek, timeout=60) as antwoord:
        return json.load(antwoord)


def per_dag(punten: list[tuple[datetime, float]], vandaag: date) -> dict[date, tuple[float, float, float, int]]:
    """Laagste, gemiddelde, hoogste en aantal per UTC-dag; vandaag en later vallen weg (niet volledig)."""
    dagen: dict[date, list[float]] = defaultdict(list)
    for tijd, waarde in punten:
        dag = tijd.astimezone(timezone.utc).date()
        if dag < vandaag:
            dagen[dag].append(waarde)
    return {d: (min(w), sum(w) / len(w), max(w), len(w)) for d, w in dagen.items()}


def rijn(vandaag: date) -> list[list[str]]:
    stations = _haal(PEGEL + "stations.json?waters=RHEIN&includeTimeseries=true")
    rijen = []
    for st in stations:
        for ts in st.get("timeseries", []):
            if ts["shortname"] not in ("W", "Q"):
                continue
            url = f"{PEGEL}stations/{st['uuid']}/{ts['shortname']}/measurements.json?start=P30D"
            punten = [
                (datetime.fromisoformat(m["timestamp"]), float(m["value"]))
                for m in _haal(url)
                if m.get("value") is not None and abs(m["value"]) < GRENS[ts["shortname"]]
            ]
            eenheid = "cm" if ts["shortname"] == "W" else "m3/s"
            for dag, (lo, gem, hi, n) in per_dag(punten, vandaag).items():
                rijen.append([dag.isoformat(), st["shortname"].title(), ts["shortname"], eenheid, f"{lo:.1f}", f"{gem:.1f}", f"{hi:.1f}", str(n)])
    return rijen


def maas(nu: datetime) -> list[list[str]]:
    rijen = []
    for code, naam, heeft_afvoer in MAAS:
        for grootheid in ("WATHTE", "Q") if heeft_afvoer else ("WATHTE",):
            tijd = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S.000+00:00")  # noqa: E731
            antwoord = _haal(
                WATERWEBSERVICES + "OphalenWaarnemingen",
                {
                    "Locatie": {"Code": code},
                    "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Compartiment": {"Code": "OW"}, "Grootheid": {"Code": grootheid}}},
                    "Periode": {"Begindatumtijd": tijd(nu - timedelta(days=30)), "Einddatumtijd": tijd(nu)},
                },
            )
            punten = []
            for w in antwoord.get("WaarnemingenLijst") or []:
                meta = w.get("AquoMetadata", {})
                # Eijsden en Sint Pieter melden TAW en NAP; alleen NAP is vergelijkbaar. Verwachtingen zijn geen meting.
                if meta.get("Hoedanigheid", {}).get("Code") == "TAW" or meta.get("ProcesType") == "verwachting":
                    continue
                for m in w.get("MetingenLijst") or []:
                    waarde = m["Meetwaarde"].get("Waarde_Numeriek")
                    if waarde is not None and abs(waarde) < GRENS[grootheid]:
                        punten.append((datetime.fromisoformat(m["Tijdstip"]), float(waarde)))
            eenheid = "cm NAP" if grootheid == "WATHTE" else "m3/s"
            for dag, (lo, gem, hi, n) in per_dag(punten, nu.date()).items():
                # Een afvoer onder 0 is meetruis, zoals op maaspeil.clardale.com.
                if grootheid == "Q":
                    lo, gem, hi = max(lo, 0.0), max(gem, 0.0), max(hi, 0.0)
                rijen.append([dag.isoformat(), naam, "Q" if grootheid == "Q" else "W", eenheid, f"{lo:.1f}", f"{gem:.1f}", f"{hi:.1f}", str(n)])
    return rijen


def voeg_toe(bestand: Path, nieuw: list[list[str]]) -> int:
    """Voegt rijen toe waarvan (datum, meetpunt, grootheid) nog niet in het bestand staat; geeft het aantal."""
    bestaand: list[list[str]] = []
    if bestand.exists():
        with bestand.open(newline="", encoding="utf-8") as f:
            bestaand = list(csv.reader(f))[1:]
    gezien = {tuple(r[:3]) for r in bestaand}
    erbij = [r for r in nieuw if tuple(r[:3]) not in gezien]
    alles = sorted(bestaand + erbij, key=lambda r: (r[1], r[2], r[0]))
    bestand.parent.mkdir(exist_ok=True)
    with bestand.open("w", newline="", encoding="utf-8") as f:
        schrijver = csv.writer(f, lineterminator="\n")
        schrijver.writerow(KOLOMMEN)
        schrijver.writerows(alles)
    return len(erbij)


def main() -> int:
    nu = datetime.now(timezone.utc)
    mislukt = 0
    for naam, ophalen in (("rijn-per-dag.csv", lambda: rijn(nu.date())), ("maas-per-dag.csv", lambda: maas(nu))):
        try:
            print(f"{naam}: {voeg_toe(GEGEVENS / naam, ophalen())} nieuwe regels")
        except Exception as fout:  # een bron die even weg is mag de andere niet tegenhouden
            mislukt += 1
            print(f"{naam}: mislukt ({fout})", file=sys.stderr)
    return 1 if mislukt else 0


if __name__ == "__main__":
    sys.exit(main())
