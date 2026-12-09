# Prestaties en resultaatcontrole — v1.33.13

## Resultaat

Op de echte Den Dungen-testgegevens duurt de volledige automatische clustering, inclusief kaart, GeoPackage, PDF, PNG en QGIS-project, **289,015 → 95,285 seconden**. Dat is **67,03% minder tijd**, of een factor **3,03**. De volledige inhoud van de 15 resultaatlagen is gelijk gebleven. De geëxporteerde PNG is ook pixel voor pixel gelijk gebleven, op hetzelfde formaat en dezelfde resolutie van 600 dpi.

De afzonderlijke ontwerpstroomberekening duurt in drie afwisselende metingen per versie mediaan **0,977985 → 0,500911 seconden**: **48,78% minder rekentijd**. Deze meting omvat het schrijven van een nieuw GeoPackage. De import en het ophalen/classificeren van BAG-panden vallen buiten deze afzonderlijke meting.

De volledige voorbereiding is daarnaast opnieuw uitgevoerd met echte XML/Excel-import, woningclassificatie, ontwerpstroom en Scope-layout. Met dezelfde opgeslagen ruwe PDOK-respons duurde deze stap **8,066 → 7,895 seconden**. De import neemt daarin ongeveer 6,4–6,7 seconden in beslag. De snellere ontwerpstroomberekening betekent dus niet dat de hele voorbereiding twee keer zo snel wordt.

Alle meetwaarden, invoerhashes, codevingerafdrukken en vergelijkingsresultaten staan in [PERFORMANCE_1_33_13.json](PERFORMANCE_1_33_13.json).

## Omgeving en afbakening

| Onderdeel | Instelling |
|---|---|
| Referentie | v1.33.12, commit `a385d566f76cd75d4eff4c4f50bdce5f5847dcba` |
| Nieuwe productcode | Wijzigingen voor v1.33.13; Python-bronhashes vóór en na elke run gecontroleerd |
| Uitvoerdatum | 9 december 2026 |
| Native omgeving | Linux, QGIS 3.40.6-Bratislava, Python 3.13.5 |
| Kaartuitvoer | Qt offscreen, Matplotlib Agg, ongewijzigde 600 dpi |
| CPU-instelling | Vier threads voor beide varianten |
| Rekeninstellingen | Kader 2.0, `Hoogste Trafo`, maximale route 850 meter |
| Volledige clustering | Gekopieerde, eerder voorbereide Den Dungen-invoer: 2.763 aansluitingen |
| Volledige voorbereiding | Originele Den Dungen-XML/Excel, live PDOK-opvraag en identieke ruwe replay |
| 3DBAG | Uitgeschakeld in beide varianten, gelijk aan de gebruikte workflowinstelling |

De tests gebruiken de echte `WorkflowRunner`, Processing-algoritmen, netberekening, classificatie, Kader-tabellen en exportfuncties. Voor de volledige clustering worden invoerbestanden eerst naar een aparte resultaatmap gekopieerd. Het oorspronkelijke QGIS-project wordt niet geopend. Er zijn geen capaciteitsregels, routevoorwaarden, kaartlagen, uitvoerformaten of kwaliteitsinstellingen overgeslagen om de meting te versnellen.

Er is één geldige volledige clusteringrun per versie vergeleken. De kandidaat draaide vóór de herhaalde referentierun. De afzonderlijke ontwerpstroomberekening is drie keer per versie afwisselend uitgevoerd; daarvoor wordt de mediaan gebruikt. Andere zware lokale berekeningen waren tijdens de tijdmetingen gepauzeerd.

Dit zijn metingen voor deze dataset en deze native omgeving. Het rapport bevat geen tijdmeting van een Windows- of Citrix-desktop en geen algemene garantie voor dezelfde versnelfactor op iedere dataset.

## Meetwaarden

| Gemeten onderdeel | v1.33.12 | v1.33.13 | Minder tijd | Omvat |
|---|---:|---:|---:|---|
| Volledige clustering | 289,015 s | 95,285 s | 67,03% | Netwerk, stations/toedeling, routes, gebieden, alle normale exports en QGIS-project |
| Automatische solver apart | 141,628 s | 67,412 s | 52,40% | Dezelfde vastgelegde echte netwerkinvoer; geen kaart of download |
| Ontwerpstroom apart, mediaan van 3 | 0,977985 s | 0,500911 s | 48,78% | Echte Processing-berekening en nieuw GeoPackage; voorbereide invoer |
| Volledige voorbereiding met ruwe BAG-replay | 8,066 s | 7,895 s | 2,11% | XML/Excel-import, classificatie, ontwerpstroom en Scope-layout; geen live download |

De onderdelen overlappen en mogen niet bij elkaar worden opgeteld. De kleine gemeten winst van de volledige voorbereiding komt uit één paar runs en valt deels in de variatie van de importtijd. Daaruit volgt geen brede claim dat de voorbereiding structureel precies 2,11% sneller is.

### Eerlijke vergelijking van de kaartcache

De definitieve volledige vergelijking gebruikt vóór en na beide runs exact dezelfde **324 OSM-tegels**, met inhoudssignatuur:

`246b7de6694fe61a43f3f153262a62b48d4f864d8fb51dbc4917751152299624`

De eerste profielrun duurde 624,794 seconden, waarvan 330,107 seconden in de OSM-achtergrondfunctie. Deze koude cache is alleen gebruikt om de oorzaken van wachttijd te vinden. Deze run telt niet mee voor de versnelfactor.

Een eerste daaropvolgende referentierun duurde 297,768 seconden, maar vulde nog vier ontbrekende tegels aan: de cache ging van 320 naar 324 bestanden. Ook deze tijd is uitgesloten van de definitieve vergelijking. De referentie is herhaald met de volledig gevulde cache. De al uitgevoerde kandidaatrun gebruikte dezelfde 324 tegels vóór en na de run en hoefde daardoor niet opnieuw te worden uitgevoerd.

De zes gekopieerde invoerbestanden van de geldige volledige runs hebben gelijke SHA-256-hashes. Alle instellingen zijn gelijk na normalisatie van de afzonderlijke uitvoermappen. De oorspronkelijke 70 persistente bestanden zijn vóór en na elke run gecontroleerd en onveranderd gebleven.

## Waarom het sneller gaat

### Afstanden per bronknoop hergebruiken

Tijdens de automatische stationskeuze wisselt de verzameling kandidaatstations. De vorige cache gebruikte de doelverzameling als onderdeel van de sleutel. Daardoor kon een nieuwe kandidaatcombinatie dezelfde volledige Dijkstra-afstanden opnieuw laten berekenen.

De nieuwe cache bewaart complete afstandsrijen per bronknoop en kan daaruit verschillende doelverzamelingen selecteren. Dubbele bronnen, de volgorde van doelen en onbereikbare knopen behouden dezelfde uitkomst. Een wijziging van de gewichten of topologie van het netwerk maakt de cache ongeldig. Gelijktijdige aanvragen voor een nog ontbrekende bron worden samen afgehandeld, zodat die bron niet door meerdere kandidaatthreads tegelijk wordt doorgerekend.

In de afzonderlijke solververgelijking daalt het aantal berekende Dijkstra-bronrijen van **20.431 naar 177**. Hiervan zijn 114 rijen in de nieuwe cache berekend; 63 horen bij de uiteindelijke netwerkeigendomstoedeling. De gemeten cumulatieve tijd in deze Dijkstra-aanroepen daalt van 90,658 naar 0,752 seconden. Cumulatieve functietijd is bij parallelle uitvoering niet hetzelfde als totale doorlooptijd; de gemeten totale solvertijd daalt van 141,628 naar 67,412 seconden.

De cache heeft afzonderlijke grenzen van 128 MiB voor volledige afstandsrijen en 64 MiB voor compacte rijen/doelsleutels. Dat zijn grenzen aan de betreffende cachepayloads, geen maximum voor het volledige geheugenverbruik van QGIS, tijdelijke matrices of Python-objecten.

### De kaart na de laagopbouw tekenen

GeoPandas vraagt na iedere getekende laag een `draw_idle` aan. In de gemeten Agg-omgeving tekende die aanvraag de steeds uitgebreidere figuur meteen opnieuw. Bij 63 clusters veroorzaakt dit veel herhaald werk.

Tijdens de laagopbouw wordt alleen de `draw_idle`-methode van de eigen exportfiguur tijdelijk uitgesteld. De expliciete tekenstappen voor kaartversiering en legenda, en het uiteindelijke opslaan op 600 dpi, blijven bestaan. De oorspronkelijke methode wordt ook na een fout hersteld. Andere figuren worden niet aangepast.

De kleine native kaarttest verminderde het aantal volledige tekeningen van 14 naar 4 en leverde dezelfde pixels op. De volledige Den Dungen-export heeft eveneens exact dezelfde pixels. De winst in totale doorlooptijd is dus niet verkregen door de kaart kleiner te maken, lagen te verwijderen of de achtergrond weg te laten.

### Woningtypen eenmaal ruimtelijk inlezen

De ontwerpstroomberekening bouwt per uitvoering een lokale ruimtelijke index met de benodigde pandgeometrieën, woningtypen en bouwjaren. De bestaande voorrang blijft behouden: eerst een exacte geometrische match, daarna de bestaande buffer van één meter. Bij meerdere matches blijft de bronvolgorde bepalend.

De gegevens worden per berekening opnieuw ingelezen. Gewijzigde pandattributen of aansluitgeometrieën worden daardoor in de volgende berekening gebruikt. Een extra geometriescan bepaalt de actuele aansluitomvang, omdat de door een provider gerapporteerde extent na een geometriewijziging verouderd kan zijn. Bij verschillende coördinatenstelsels wordt de afstand in meters beoordeeld.

De drie afzonderlijke metingen waren:

| Run | v1.33.12 | v1.33.13 |
|---|---:|---:|
| 1 | 0,977985 s | 0,444092 s |
| 2 | 1,001257 s | 0,536219 s |
| 3 | 0,925409 s | 0,500911 s |
| Mediaan | **0,977985 s** | **0,500911 s** |

Alle zes uitvoerbestanden hebben dezelfde velden, 2.763 FIDs, alle attribuutwaarden en geometrieën. De gezamenlijke inhoudshash van die gecontroleerde gegevens is:

`59d1c8c78940255352ec0854981c878321853ed1d7fed1cc228dfc1ce9b104a4`

## Controle van het volledige ontwerp

De volledige oude en nieuwe clustering zijn rechtstreeks met elkaar vergeleken. Voor alle 15 featuretabellen zijn schema, rij-ID, ieder attribuut en de opgeslagen geometriebytes exact gelijk. Dit omvat aansluitingen, stations, kabelroutes, clustergebieden, sleuven, oorspronkelijke kabels, interne netkoppelingen, appartementssleuven, kasten, stationomtrekken en plangebied.

| Controle | Resultaat in beide versies |
|---|---|
| Aansluitingen | 2.763, ieder oorspronkelijk ID precies eenmaal |
| Stations | 63 |
| Totale ontwerpstroom | 26.206,2 A |
| Grootste opgeslagen `Route_m` | 783,250313 m; onder de ingestelde 850 m |
| Hoogste stationsbenutting | 99,774%; geen capaciteit overschreden |
| Bronwaarden | ID, master-asset-ID, ontwerpstroom en geometrie behouden |
| Onafhankelijke bereikbaarheid | Alle 2.763 aansluitingen bereikbaar via de eigen opgeslagen clusterroute |
| Gedeelde route tussen clusters | 0 meter |
| Route buiten het opgeslagen fysieke netwerk | 0 meter |
| QGIS-project | Alle vectorlagen geldig; layouts `Clustering overzicht` en `Scope` aanwezig |
| PDF | Beide bestanden leesbaar, één pagina, gelijk paginaformaat |
| PNG | 8.823 × 6.583 pixels, 600 dpi, alle RGBA-pixels exact gelijk |

De onafhankelijke netwerkcontrole bouwt zelf grafen uit de opgeslagen routevertices. Zij gebruikt de stationankers en de vastgelegde snapafstanden om de bereikbaarheid te toetsen, telt de aansluitstromen opnieuw per station op en controleert fysieke ligging en exclusiviteit. Hiervoor worden de productieroutingfuncties niet aangeroepen.

Deze controle berekent `Route_m` niet zelfstandig opnieuw uit een gewogen pad. De opgeslagen routelengten zijn tegen de ingestelde limiet getoetst en zijn exact gelijk tussen beide versies. Het rapport claimt ook geen nieuwe bewezen optimale stationskeuze of afzonderlijk bewijs voor iedere polygonale deelvorm; het bestaande ontwerp blijft inhoudelijk gelijk.

De SHA-256 van alle gedecodeerde PNG-pixels is in beide varianten:

`fd6a32cda98ba0ead5df6eb84e0a4b36bf836426ede1f4ce8b96055106ffd917`

De afzonderlijke solververgelijking bevestigt daarnaast exact gelijke arrays voor 2.763 toedelingen, 49.084 netknoopeigenaren, 32 gekozen kandidaten, 2.763 afstanden en de minimale benutting. Ook de 83 kandidaatknopen en 31 bronknopen zijn gelijk.

## Volledige voorbereiding en live PDOK

De volledige voorbereiding is eerst op de referentieversie uitgevoerd met een echte live PDOK-opvraag. Daarbij zijn alle ruwe objecten vastgelegd die de normale query teruggaf, inclusief de aangevraagde buurbuffer. Dit zijn **6.032 ruwe panden**. De echte classificatie schrijft **5.709 panden** binnen de verwerkte tegels. De al eerder geclassificeerde invoer van de clustering is hier niet als ruwe BAG-bron gebruikt.

| Fase | Live referentie | Replay referentie | Replay nieuw |
|---|---:|---:|---:|
| XML/Excel-import | 6,695 s | 6,421 s | 6,730 s |
| BAG-bron en woningclassificatie | 21,249 s | 0,286 s | 0,265 s |
| Ontwerpstroom | 0,876 s | 0,846 s | 0,411 s |
| Hele voorbereiding, inclusief overige stappen en Scope | **29,350 s** | **8,066 s** | **7,895 s** |

De 21,249 seconden omvatten zowel bronopbouw/ophalen als classificatie. Er is geen afzonderlijke zuivere downloadtimer gebruikt. Het verschil met de replay mag daarom niet exact als uitsluitend downloadtijd worden gepresenteerd.

Voor de oude en nieuwe replay is uitsluitend de bronfactory vervangen door dezelfde opgeslagen ruwe laag. Import, classificatieworker, ontwerpstroom, schrijven en Scope-opbouw blijven normale productiecode. Het ruwe bestand heeft in beide runs dezelfde hash vóór en na de berekening. Ook alle instellingen en de originele XML- en Excel-hashes komen overeen.

Alle importtabellen en alle current-rijen zijn exact gelijk. De 5.709 housing-objecten zijn op BAG-identificatie vergeleken, inclusief alle overige attributen, geometrieën en duplicaten. Alleen gegenereerde interne FIDs en invoegvolgorde mogen bij deze housing-controle verschillen, omdat die niet de bronidentiteit voorstellen. In het oude/nieuwe replaypaar zijn zelfs die FIDs gelijk.

De live referentie is ook met haar eigen replay vergeleken. Import en aansluitingen zijn exact gelijk; housing is inhoudelijk exact gelijk met alleen een andere interne FID-/invoegvolgorde. Daarmee is gecontroleerd dat het vastleggen en teruglezen van de ruwe bron de inhoudelijke berekening niet veranderde.

## Betrouwbaarheid en regressies

Naast de metingen zijn de volgende gerichte controles uitgevoerd:

- Acht afstandscachetests: exacte afstanden, bron-/doelvolgorde en duplicaten, gewijzigde gewichten/topologie, gelijktijdige aanvragen, begrensde caches, terugval en solverkeuzes.
- Acht native lookup-/ontwerpstroomtests: exacte match vóór buffer, grenzen/gaten/overlap, coördinatenstelsels, wijzigingen tussen runs, verouderde extent, annulering en mislukte uitvoer.
- Drie native kaarttests: gelijke pixels, expliciete tekeningen en andere figuren blijven werken, herstel na een fout.
- Tien voorbereiding-/feedbacktests: volledige classificatie, fouten in workers, geweigerde writes, mislukte flush en annulering tijdens verschillende fasen leveren geen onterecht succes op; voortgangsmeldingen blijven bruikbaar.
- De bestaande native BAG/current-controles en 21 gas-/keuzeregressies zijn uitgevoerd.
- De volledige GitHub CI op product-/testcommit `195acf7` is geslaagd: [run 48261275913](https://github.com/LukaStuurman/Techbase-GEN-plugin/actions/runs/48261275913), met QGIS 3.40.15. Deze CI omvat ook bestaande clustering-, Scope- en bewerkingscontroles.
- Een geïsoleerd uitgepakt releasekandidaat-ZIP is native geladen: `classFactory`, `initGui`, `unload`, zes Processing-provideralgoritmen en verse WorkflowRunner-loaders voor ontwerpstroom en clustering. Het pakket bevatte 189 entries en geen `.pyc`-bestanden.

De versnellingswijzigingen gaan samen met duidelijkere afhandeling van afgebroken of mislukte voorbereiding. Een fout tijdens classificatie of opslag mag niet als een volledig gelukt resultaat worden teruggegeven. De gerichte fouttests gebruiken gecontroleerde foutinjectie; de tijdmetingen en Den Dungen-vergelijkingen gebruiken echte berekeningen en echte uitvoerbestanden.

## Reproduceren

De optionele scripts staan in de repository:

- [test_performance_integration.py](ls_netontwerp_wizard/test_performance_integration.py): volledige clustering, geïsoleerde invoerkopieën, bron-/codeaudit, topologiecontrole en optionele vergelijking van GPKG en PNG.
- [test_performance_prepare.py](ls_netontwerp_wizard/test_performance_prepare.py): volledige voorbereiding met live ruwe BAG-capture of identieke replay; fase-timing en inhoudsvergelijking.

Gebruik een native QGIS-Pythonomgeving, dezelfde dependencies, vier threads en telkens een nieuwe uitvoermap. Stel `QT_QPA_PLATFORM=offscreen`, `MPLBACKEND=Agg` en de gebruikelijke QGIS-`PYTHONPATH` in. Houd voor de CPU-libraries eveneens vier threads aan. De referentiecheckout blijft ongewijzigd.

Voorbeeld voor de volledige vergelijking, waarbij `PLUGIN_OLD`, `PLUGIN_NEW`, `STATE_FILE` en `RUNS` naar lokale paden verwijzen:

```bash
/usr/bin/python3 "$PLUGIN_NEW/ls_netontwerp_wizard/test_performance_integration.py" \
  --plugin-root "$PLUGIN_OLD" --source-state "$STATE_FILE" --output "$RUNS/old"

/usr/bin/python3 "$PLUGIN_NEW/ls_netontwerp_wizard/test_performance_integration.py" \
  --plugin-root "$PLUGIN_NEW" --source-state "$STATE_FILE" --output "$RUNS/new" \
  --compare-output "$RUNS/old/05_clustering/clustering_ontwerp.gpkg" \
  --compare-map "$RUNS/old/05_clustering/clustering_overzicht.png"
```

Controleer de cachehandtekeningen vóór en na beide runs. Laat zo nodig eerst een volledige warmloop uitvoeren en herhaal een variant wanneer die nog tegels heeft opgehaald. Gebruik de optionele functiewrappers alleen voor het vinden van oorzaken van wachttijd; laat `--observe-functions` en `--capture-solver` weg bij de definitieve totale tijdmeting.

Voor de volledige voorbereiding:

```bash
/usr/bin/python3 "$PLUGIN_NEW/ls_netontwerp_wizard/test_performance_prepare.py" \
  --plugin-root "$PLUGIN_OLD" --source-state "$STATE_FILE" --output "$RUNS/live"

/usr/bin/python3 "$PLUGIN_NEW/ls_netontwerp_wizard/test_performance_prepare.py" \
  --plugin-root "$PLUGIN_OLD" --source-state "$STATE_FILE" --output "$RUNS/prepare-old" \
  --raw-bag-replay "$RUNS/live"

/usr/bin/python3 "$PLUGIN_NEW/ls_netontwerp_wizard/test_performance_prepare.py" \
  --plugin-root "$PLUGIN_NEW" --source-state "$STATE_FILE" --output "$RUNS/prepare-new" \
  --raw-bag-replay "$RUNS/live" --compare-report "$RUNS/prepare-old/report.json"
```

De scripts bewaren ook bij een fout in de berekening, inhoudscontrole of afsluitende bron-/codeaudit een rapport met de foutstatus. Voorbereidende argument-/padfouten verschijnen op de standaardfoutuitvoer. Grote ruwe snapshots en resultaatbestanden worden niet door deze scripts aan de repository toegevoegd.
