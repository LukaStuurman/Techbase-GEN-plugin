# Praktijkvalidatie v1.33.15

Getest op **9 december 2026**, tegen v1.33.14, commit
`b3075d8a2314d52323f3f5204f8e0424cf96294e`. Alle hier genoemde eindproeven gebruiken
de definitieve productcode, inclusief de laatste verbetering van de zichtbare
foutmelding. Compacte resultaten, auditgegevens en hashes staan in
[USABILITY_1_33_15.json](USABILITY_1_33_15.json).

## Resultaat en omgeving

De native integratieproeven zijn geslaagd. De afzonderlijke clusteringrekenstap
kost op de echte Den Dungen-invoer **19,7% minder tijd**.
De volledige lokale clusteringfase kost gemiddeld **9,7% minder tijd**.
Alle **15 uitvoer-featuretabellen** en alle pixels van de overzichtskaart blijven
exact gelijk. Ook opslagherstel, heropenen, gewijzigd doelzoeken, drie
ontwerpstroomberekeningen en herhaald verplaatsen/ongedaan maken zijn geslaagd.

Getest met echte **QGIS 3.40.6-Bratislava**, Python 3.13.5, native OGR/GeoPackage,
Processing-algoritmen, workerprocessen en Qt-widgets op Linux. Qt draait
`offscreen`, Matplotlib met `Agg`; het rekenbudget is vier threads.
De dataset bevat **2.763 aansluitingen**, **63 stations** en **26.206,2 A**.
De eerder voorbereide XML/Excel-resultaten, BAG-woningtypen, sleuven,
scopepolygoon en afzonderlijke buurtgebiedlaag zijn lokaal gekopieerd.

Het originele QGZ is nooit geopend. Voor en na alle eindproeven zijn
**70 oorspronkelijke resultaatbestanden** gehasht: ongewijzigd.
Alle definitieve kandidaatruns en gebruiksscenario's komen overeen met dezelfde
hashes van **77 product-Pythonbestanden**. De baseline is gecontroleerd tegen
de onveranderde v1.33.14-code.

## Tijdvergelijking

Elke volledige run gebruikt een vers proces en een nieuwe uitvoermap.
De klok loopt rond `WorkflowRunner.cluster`, inclusief berekeningen,
vectorrendering, layouts en QGZ/PDF/PNG-export. XML/Excel-import, eerdere
ontwerpstroomvoorbereiding, live BAG-download en onafhankelijke controles na
afloop vallen erbuiten. Instellingen zijn identiek, afgezien van de drie
paden naar lokale uitvoer-, scope- en buurtgebiedkopieën. De eindmetingen
draaiden na elkaar zonder andere zware lokale tests.

| Run | Volledige lokale clusteringfase | Clusteringrekenstap binnen die run |
|---|---:|---:|
| v1.33.14-baseline | 59,231 s | 26,061 s |
| v1.33.15, definitieve kandidaat | 52,796 s | 19,934 s |
| v1.33.15, onafhankelijke herhaling | 54,174 s | 19,710 s |

Het nieuwe gemiddelde is **53,485 s**.
Er is één volledige baseline en er zijn twee definitieve kandidaatruns;
de spreiding blijft zichtbaar. Dit is een waarneming op deze gegevens en
omgeving, geen algemene prestatiegarantie.

### Afzonderlijke rekenproef

Dezelfde vastgelegde echte solverinvoer draaide zes keer in verse processen,
zonder profiler, kaarten of netwerk, in de volgorde A/B/B/A/A/B.

| Versie | Drie tijden | Mediaan |
|---|---|---:|
| v1.33.14 | 25,116 / 25,124 / 25,588 s | 25,124 s |
| v1.33.15 | 19,925 / 20,173 / 20,410 s | 20,173 s |

De balanslus hergebruikt al berekende kosten na een afzonderlijke
biaswijziging en maakt vaste indexgegevens minder vaak opnieuw aan.
Alle zes resultaatarrays en alle meldingen blijven exact gelijk, inclusief
de toedeling/afstanden van 2.763 aansluitingen, het eigenaarschap van
**49.084 netknopen** en de **32 gekozen nieuwe kandidaten**.

Vijftien gerichte solvertests zijn groen. Vier nieuwe golden-regressies
dekken beide balanspaden, inclusief normalisatie, gelijke kosten,
fractionele belastingen, dubbele kandidaatwortels, routegrenzen en
onmogelijke toedelingen. Cache- en schedulingregressies blijven groen.

## Exacte uitvoer en onafhankelijke netwerkcontrole

De eerste definitieve kandidaat is vergeleken met v1.33.14; de herhaling
met de eerste kandidaat. Alle schema's, FID's, attribuutwaarden en
geometriebytes in **15 featuretabellen** zijn exact gelijk. De kaarten
bevatten **8.823 × 6.583 pixels**, met 600dpi-metadata
(599,9988 dpi na de PNG-eenheidsomrekening); iedere RGBA-pixel is gelijk.

De pixelhash is
`7db0832e4e0105e6055daa77617bea9b644a0281d7f927f59238bfcb1d68c3ef`.

De nieuwe QGZ-projecten zijn werkelijk heropend: alle vectorlagen zijn geldig
en beide layouts, **Scope** en **Clustering overzicht**, zijn aanwezig.
GeoPackage, QGZ, QPT, PDF en PNG zijn geproduceerd. Een onafhankelijke
controle bouwt verbindingen opnieuw op uit opgeslagen lijnvertices en
controleert stationankers en oorspronkelijke snapafstanden.

| Controle | Alle drie eindruns |
|---|---:|
| Aansluitingen en unieke bronidentificaties | 2.763 behouden |
| Totale ontwerpstroom / stations | 26.206,2 A / 63 |
| Grootste stationsbenutting | 99,774% |
| Langste route bij grens 850 m | 783,2503 m |
| Onbereikbare aansluitingen | 0 |
| Gedeelde uitvoerroute tussen clusters | 0 m |
| Uitvoerroute buiten het fysieke netwerk | 0 m |

## Opslagfouten, herstel en heropenen

Met echte gekopieerde aansluitingen en scope is eerst normaal opgeslagen.
Daarna is de te bewaren scope 2 m verschoven en de routegrens 25 m gewijzigd.
Afzonderlijk zijn een JSON-vervangingsfout en een mislukte QGZ-opslag
geïnjecteerd.

| Fout | v1.33.14 | Definitieve v1.33.15 |
|---|---|---|
| JSON kan niet worden vervangen | JSON/QGZ blijven oud, maar nieuwe scopekopie, planvlaggen en laagvolgorde veranderen al. | Vorige bestanden en projecttoestand blijven intact; nieuwe mislukte scopekopie wordt opgeruimd. |
| QGZ-opslag mislukt | Nieuwe JSON is al gepubliceerd terwijl het QGZ oud blijft; ook scopekopie en planvlaggen blijven gewijzigd. | Vorige JSON en QGZ blijven bytegelijk; lagen, vlaggen, entries, volgorde en bestaande invoer blijven intact. |

Na verwijderen van beide fouten slagen retry en heropenen. De nieuwe geometrie
en instelling blijven correct; er is precies één actieve scope. Opnieuw
opslaan na heropenen hergebruikt dezelfde snapshot. Alle acht herstelgaranties
in beide echte-datagevallen slagen.

Negen aanvullende native regressies behandelen onder meer eerste opslag,
open bewerkingen, gedeeltelijk vervangen QGZ, gedeeltelijke scope-export,
sluiten van tijdelijke providers en onvolledig terugdraaien. Bij een tweede
fout blijven herstelkopieën behouden en worden ze genoemd. Zeven
snapshotregressies en de volledige instellingendialoogtest zijn ook groen.

Tien identieke opslagen leveren **één snapshot, één nieuwe GeoPackage en één
extra projectlaag** op. Een echte brongeometriewijziging met gelijk FID en
featureaantal maakt daarna een nieuwe kopie; de oude geometrie blijft behouden.

## Editor en herhaalde bewerkingen

De definitieve realdata-proef gebruikt de echte Qt-widget, Processing-provider
en correctieworker:

1. Aansluitingen 778 en 463 naar 044.521 verplaatsen geeft de echte
   capaciteitsblokkade: **585,6 A bij ongeveer 579,7 A capaciteit**.
   De gegevens blijven intact; de diagnose geeft regel, reden, locatie,
   hersteladvies en een expliciete afwijkingsactie.
2. Een ander doel, N-23, typen trekt de oude diagnose en afwijkingsbevoegdheid
   direct in. De bronselectie blijft behouden; gewone en verouderde
   afwijkingsacties starten geen correctie.
3. De status wordt: **“Het voorstel is gewijzigd. Controleer je nieuwe keuzes
   voordat je de wijziging toepast.”** Oude rode verwijzing en tooltip zijn
   weg. Dit is met assertions en werkelijk bekeken native screenshots bevestigd.
4. Return in het doelzoekvak laat het venster open en voert niets uit.
5. Aansluiting 1228 en doel N-23 kiezen geeft in hetzelfde venster een geldige
   verplaatsing zonder overgenomen uitzondering. Alleen dit FID verhuist;
   routes N-20 en N-23 worden aangepast.

Alle **197 aansluitingen** op de twee gewijzigde routes blijven verbonden.
Er zijn geen routegedeelten buiten het fysieke netwerk of gedeelde kabeldelen
met andere clusters. Stroom, aantallen, stationsposities en overige
aansluitinggegevens blijven correct.

Aanvullende native Qt-regressies controleren herstel van ontbrekende/onleesbare
voorbereidingsscope zonder heropenen of selectieverlies, ook bij gelijke
bestandstijd. Lege doeltekst, gelijke zichtbare stationnamen en bewust
gefocuste knoppen zijn getest. De baseline sloot bij Return in bepaalde
zoekcontexten ten onrechte het venster; de kandidaat doet dat niet.

Dezelfde geldige verhuizing is verder **drie keer toegepast en ongedaan
gemaakt in één open project**, met automatische routeaanpassing aan.
Na iedere Undo zijn alle oorspronkelijke featuregegevens, identificaties,
attributen en geometrieën hersteld; afwijkings- en Undo-registratie zijn leeg.
Deze handelingstijden vormen geen oude/nieuwe snelheidsvergelijking.

## Ontwerpstroom

Dezelfde echte algoritme-instantie berekent alle 2.763 aansluitingen drie keer.
De Kader 2.0-waarde `1 / vrijstaand / trafo` verandert tijdelijk van 9,5 A
naar 10,5 A.

| Berekening | Tabelwaarde | Totale stroom | Tijd |
|---|---:|---:|---:|
| Oorspronkelijk | 9,5 A | 26.206,2 A | 0,658 s |
| Gewijzigd | 10,5 A | 26.223,2 A | 0,669 s |
| Teruggezet | 9,5 A | 26.206,2 A | 0,604 s |

Precies **17 aansluitingen** reageren. Na terugzetten zijn alle uitvoerfeatures,
velden en geometrieën exact gelijk aan de eerste run. Alle **8.289**
stroomwaarden zijn eindig en positief. De ontwerpstroomberekening zelf is in
v1.33.15 niet gewijzigd; dit is een verversings- en herstelproef, geen nieuwe
snelheidsclaim voor die berekening.

## Netwerkbeperking en uitgesloten diagnostiek

Automatische goedkeuringscontrole stopte de eerste online kaarttegelrun wegens
het versturen van projectafgeleide tegelcoördinaten naar
`tile.openstreetmap.org` zonder expliciete toestemming voor die bestemming.
Er is geen andere uitgaande route geprobeerd.

Alle eindruns gebruiken `--offline-background`: alleen het online
tegelmozaïek is in het harnas uitgezet; berekeningen, vectorrendering,
projectworker en exports blijven echt. Guards blokkeren externe
Python- en QGIS/XYZ-verzoeken vóór uitvoering. Hoofdproces en echte
projectworker registreren in alle volledige eindruns **nul verzoekpogingen**.
De gedeeltelijke cache van 40 tegels is ongebruikt en ongewijzigd.
Deze ronde claimt geen nieuwe volledige live-OSM-validatie of live BAG-import.

Een te vroeg geïnitialiseerde QGIS-app in de nieuwe workerwrapper, een
verkeerd type voor een test-QSpinBox en ontbrekende Processing-initialisatie
in het standalone editorharnas zijn als diagnostiek bewaard en gecorrigeerd.
Ook eerdere geslaagde runs van vóór de laatste zichtbare statusfix zijn
vervangen. Geen van deze aanlopen telt mee voor de finale snelheidsclaim.

Een volledige QGIS Desktop-start, Windows/Citrix of Lovion is deze ronde
niet opnieuw succesvol getest. De eerdere Desktop-fout trad ook zonder
plugin vóór het starten op; die omgevingsbouw is niet herhaald.

## Definitieve rapporten en herhalen

Ruwe lokale auditrapporten staan onder `validation_refinement`. De JSON in
de repository bevat compacte resultaten en hashes, zonder lange
diagnostische FID-lijsten of projectcoördinaten.

| Bewijs | Definitief lokaal rapport |
|---|---|
| Volledige baseline / kandidaat / herhaling | `baseline_local2/report.json`, `candidate_final/report.json`, `candidate_repeat/report.json` |
| Opslagdefect / herstel | `save_baseline_final/report.json`, `save_final/report.json` |
| Scope-opslagen / ontwerpstroom | `plans_final/report.json`, `currents_final/report.json` |
| Editorherstel / drie keer Undo | `editor_final/report.json`, `edits_final/report.json` |
| Zes solverruns | `performance/solver_comparison.json` |

Gebruik een native QGIS-interpreter met numerieke afhankelijkheden en een
nieuwe uitvoermap per proef. Houd voor dezelfde testcondities
`QT_QPA_PLATFORM=offscreen`, `MPLBACKEND=Agg` en
`LS_NETONTWERP_THREADS=4` aan.

~~~sh
/usr/bin/python3 -u ls_netontwerp_wizard/test_performance_integration.py \
  --plugin-root <pluginroot> --source-state <voorbereide-state.json> \
  --output <nieuwe-map> --observe-functions --offline-background \
  --compare-output <referentie-geopackage> --compare-map <referentie-png>
~~~

`--capture-solver` legt de echte rekeninvoer vast. Gebruiksproeven staan in
`test_usability_integration.py`, met `--scenario save_recovery`,
`editor_recovery`, `plans`, `currents` of `edits`.
Voor tien planopslagen: `--rounds 10 --expect-plan-reuse`;
voor drie verhuizingen: `--rounds 3`.
Alleen voor bewust onderzoek van de oude baseline:
`--expect-existing-save-defect`.
