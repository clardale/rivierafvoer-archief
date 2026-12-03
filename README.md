# Rivierafvoer-archief: Rijn en Maas per dag

Per dag, per meetpunt en per grootheid de laagste, de gemiddelde en de hoogste waterstand en afvoer van de
Rijn (36 meetpunten, van Konstanz tot Pannerdense Kop; afvoer waar de bron die meet) en de Maas (9 meetpunten
in Nederland). Reeks sinds 3 november 2026, elke nacht aangevuld.

Waarom dit bestaat: de bronnen geven zelf maar de laatste 30 dagen terug. Wie wil weten hoe laag de Rijn bij Kaub
vorig najaar stond, of hoe vaak de afvoer bij Lobith boven de 3.000 m3/s kwam, kan nergens terug. Dit archief
bewaart elke afgelopen dag.

- `data/rijn-per-dag.csv`: Pegelonline (WSV), stand in cm ten opzichte van het pegelnulpunt (`W`) en afvoer in m3/s (`Q`).
- `data/maas-per-dag.csv`: Waterwebservices (Rijkswaterstaat), stand in cm NAP (`W`) en afvoer in m3/s (`Q`).

Kolommen: `datum` (UTC-dag, alleen volledige dagen), `meetpunt`, `grootheid`, `eenheid`, `laagste`, `gemiddelde`,
`hoogste`, `metingen`. Een dag die in het bestand staat wordt nooit overschreven.

Let op: een afvoer onder 0 op de Maas is meetruis en staat als 0. Een stand bij een stuwpand (Roermond, Belfeld,
Venlo, Sambeek, Grave) zegt weinig; kijk naar de afvoer. Dit is geen scheepvaartadvies.

Licentie van deze bewerking: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); noem
[Rivierpeil](https://rivierpeil.clardale.com) (Rijn) en [Maaspeil](https://maaspeil.clardale.com) (Maas).
De bronnen: Pegelonline van de WSV onder DL-DE->Zero-2.0, Waterwebservices van Rijkswaterstaat (CC0).

```python
import csv, urllib.request
url = "https://raw.githubusercontent.com/clardale/rivierafvoer-archief/main/data/rijn-per-dag.csv"
rijen = list(csv.DictReader(urllib.request.urlopen(url).read().decode().splitlines()))
kaub = [r for r in rijen if r["meetpunt"] == "Kaub" and r["grootheid"] == "W"]
print(min(kaub, key=lambda r: float(r["laagste"])))
```

Eén bestand, `archief.py`, alleen de standaardbibliotheek: `python3 archief.py`. Een dagelijkse GitHub-actie draait het.
