# Validatie Scope vóór clustering — Den Dungen

Uitgevoerd op 8 december 2026 met de originele bestanden in `test bestanden`,
de echte QGIS 3.40.6-Bratislava-runtime, Python 3.13.5 en live PDOK BAG-data.
De volledige import, ontwerpstroomberekening, automatische clustering,
projectopbouw en layoutrendering zijn geslaagd. Er zijn geen vervangende
rekenalgoritmen of fictieve bronlagen gebruikt.

De zelfstandige QGIS Desktop-app kon in deze sandbox niet aantoonbaar tot de
GUI-test opstarten. Dat is een afzonderlijke beperking; de native
QGIS-verwerking, layouts en echte Qt-widgetregressies zijn wel uitgevoerd.

## Bronnen en instellingen

Het integratiescript controleert de SHA-256 van het originele Excel-bestand en
de uitgepakte XML tegen de waarden in `test bestanden/README.md`. De XML wordt
buiten de repository uitgepakt. De oorspronkelijke invoerbestanden worden niet
gewijzigd.

De proef gebruikt Kader 2.0, vier CPU-threads, automatisch nieuwe stations en
de bestaande routegrens van 850 m. BAG-panden zijn daadwerkelijk bij PDOK
opgehaald en geclassificeerd; de optionele 3DBAG-verfijning stond uit.

Bij deze twee invoerbestanden is geen scope- of buurtpolygoon aangeleverd.
Daarom zijn voor de presentatiecontroles verschillende rechthoeken rond de
echte Den Dungen-geometrie gemaakt. Een kleine controlepolygoon test het
stationsfilter; voor de volledige clustering is een gebied gebruikt dat alle
bronpunten en oorspronkelijke stations omvat. De twee toegevoegde
proefsleuven volgen een bestaande kabel exact: zo worden tekenen, opslaan en
samenvoegen getest zonder een ontbrekende elektrische verbinding te verzinnen.

## Volledige verwerking van de bronbestanden

| Onderdeel | Gemeten resultaat |
| --- | ---: |
| Verwerkte XML-objecten | 20.905 |
| LS-aansluitingen | 2.763 |
| LS-kaartkabels | 1.719 |
| Aansluitkabels | 4.678 |
| Flatkasten | 19 |
| Oorspronkelijke stationpunten | 36 |
| Opgehaalde BAG-panden | 5.288 |
| Aansluitingen met een positieve ontwerpstroom | 2.763 |
| Ontwerpstroom NULL of 0 A | 0 |
| Totale ontwerpstroom | 26.206,2 A |
| Bereik ontwerpstroom | 2,8–210 A |

Van de BAG-panden zijn 837 als vrijstaand, 724 als tussenwoning/geschakeld,
603 als twee-onder-een-kap, 502 als hoekwoning en 59 als appartement
geclassificeerd. De overige 2.563 panden kregen geen woningtype.

De bestaande Kader-2.0-berekening meldde 49 zakelijke aansluitingen op de
minimumstaffel en 76 berekeningen op basis van de ondersteunde bestaande
aansluitwaarde. Bij 27 zakelijke aansluitingen was de gasbron onbekend en is
de bestaande standaardgroep toegepast. Dit zijn zichtbare aandachtspunten in
de bronberekening; de proef heeft geen ontbrekende gaswaarden ingevuld.

## Gecontroleerde nieuwe workflow

**Sleuven vóór clustering.** De blijvende sleuvenlaag is in de
ontwerpstroomcontrole aangemaakt, opnieuw geopend en met twee proeflijnen
opgeslagen. Open QGIS-laagbewerkingen zijn via dezelfde commitmethode als bij
clustering opgeslagen. De samengestelde kabelinvoer bevat de 1.719 originele
kabels plus de getekende sleuven. Alle oorspronkelijke attributen en
geometrieën zijn gelijk gebleven; ook de SHA-256 van de import-GeoPackage is
ongewijzigd. Het maken van de laag vereiste geen clusteringresultaat.

**Stationskoppeling en verversen.** Drie echte aansluitpunten zijn tijdelijk
aan een bestaand station gekoppeld; daarna is één daarvan aan een ander
bestaand station gekoppeld. De Scope-punten en het stationsoverzicht volgden
beide wijzigingen. De proefkoppelingen zijn teruggezet vóór de volledige
clustering. De aangeleverde Excel mist het werkblad `LS Veld` dat voor
automatische schemaherleiding nodig is. Daarom is geen inhoudelijke
validatie van de oorspronkelijke elektrische stationskoppelingen geclaimd.

**Scope en buurtgebied.** Beide grenzen zijn gelijktijdig als aparte lagen
en legenda-items weergegeven. Het buurtgebied is toegevoegd, verwijderd en
opnieuw geladen zonder de berekeningsselectie of de bronbestanden te wijzigen.

**Stations buiten de scope.** In de controlepolygoon bleven 7 stationpunten
zichtbaar en werden 29 verborgen. Station 044.514 lag exact op de grens en
bleef zichtbaar. Het stationsoverzicht filterde mee; het uitschakelen van de
optie herstelde alle 36 punten. De 2.763 aansluitingen bleven behouden.

**Bewerkbare layout.** Een aangepaste titel, extra tekst, gewijzigde
kaartpositie, rotatie van 3 graden en een eigen kaartuitsnede bleven behouden
bij verversen en bij overdracht naar het clusteringresultaat. De scopes zijn
met de native QGIS-layoutexporter naar PNG gerenderd. Een aparte render met
live OpenStreetMap is visueel gecontroleerd op de achtergrond, grenzen,
stations, legenda en tekst.

## Volledige automatische clustering

| Controle | Resultaat |
| --- | ---: |
| Geclusterde aansluitingen | 2.763 |
| Bron-ID's | Alle 2.763 exact behouden |
| Ontworpen stations | 63: 31 bestaand + 32 nieuw |
| Som ontwerpstroom | 26.206,2 A; gelijk aan de bron |
| Langste station-aansluitingroute | 783,2503 m; grens 850 m |
| Hoogste stationsbenutting | 99,774% |
| Stations boven capaciteit | 0 |
| Presentatie compleet | Ja |
| Eindwaarschuwingen van de clustering | Geen |
| Geldige vectorlagen in het eindproject | Alle |
| Layouts | `Clustering overzicht` en `Scope` |

De volledige run duurde 542,02 seconden inclusief de eerste
OpenStreetMap-cachevulling en exports. Dit is een gemeten duur van deze
proefomgeving, geen algemene snelheidsbelofte.

De uitvoer bevat een geldig `clustering_ontwerp.gpkg`,
`clustering_ontwerp.qgz`, `clustering_overzicht.pdf`,
`clustering_overzicht.png`, `clustering_overzicht.qpt` en `scope.qpt`.
De Scope blijft de oorspronkelijke situatie tonen: **36 stationpunten en
2.763 aansluitingen**. De 63 stations horen bij het berekende ontwerp.

## Gevonden kleurverschil en gecontroleerd herstel

De eerste volledige uitvoer liet een verschil in stationskleuren zien tussen
de werk-Scope en de finale Scope bij ongekoppelde bronpunten. Dit is hersteld
door het volledige stationspalet met de Scope-opmaak te bewaren.

Daarna is alleen het project/de layout vanuit de bestaande resultaten
opnieuw opgebouwd. De SHA-256 van de numerieke resultaat-GeoPackage bleef
ongewijzigd: de clustering is niet opnieuw berekend. Alle **33 unieke
benoemde stationkleuren** en **34 tabelrijkleuren** zijn exact gelijk vóór en
na overdracht. De tabel bevat daarnaast de rij voor ongekoppelde
aansluitingen; drie bronstationpunten hebben geen naam. De aantallen kleuren
en tabelrijen betekenen dus geen verlies van stationpunten.

## Aanvullende native regressies

Naast de volledige gegevensproef zijn de volgende gerichte regressies
geslaagd met de echte QGIS- en Qt-runtime:

- `test_scope_workflow.py`: opbouw en verversing van de werk-Scope.
- `test_qgis_responsive_scope.py`: responsieve werking van de Scope-workflow.
- `test_precluster_trenches.py`: persistente sleuven vóór clustering,
  opgeslagen QGIS-bewerkingen en behoud van bronkabelgegevens.
- `test_scope_presentation.py`: afzonderlijk buurtgebied, stationsfilter,
  grenspunten, overdracht van de opmaak en exact behoud van het volledige
  stationspalet, ook bij ongekoppelde of gemengde aansluitingen.
- `test_scope_controls_ui.py`: acht geslaagde Qt-widgettests voor de nieuwe
  Scope-bediening, inclusief filteren, verversen en opnieuw zichtbaar maken.

Deze native widgettests bewijzen de geteste bediening en QGIS-laaginteractie;
de afzonderlijke zelfstandige Desktop-proef hieronder heeft een andere status.

## Grens van de Desktop-validatie

De extra controle met `/usr/bin/qgis`, een geïsoleerd profiel en de echte
`QgisInterface` is voorbereid in het integratiescript. Zij opent via de
pluginactie de native layoutdesigner, wijzigt een testlabel en controleert
na sluiten de opgeslagen QPT.

Deze controle is in deze omgeving **niet geslaagd of bewezen**. De native
app crashte bij een offscreen-start vóór uitvoering van het testscript.
Een eigen geauthenticeerde Xvfb-TCP-display werkte wel met `xdpyinfo`, maar
QGIS bereikte ook daarmee het testscript niet binnen de begrensde 90 seconden.
Beide processen zijn daarna gestopt. Er zijn daarom geen zelfstandige
Desktop-screenshots of een bewezen Desktop-kliktest voor deze proef.

Dit doet geen afbreuk aan de uitgevoerde echte PyQGIS-berekening, native
project- en layoutexport of Qt-widgetregressies, maar een volledige
QGIS Desktop-proef op de gebruikersinstallatie blijft een afzonderlijke
controle. De native gegevensproef is uitgevoerd op QGIS 3.40.6; er is hier
geen volledige uitvoering op QGIS 4 gedaan.

## Reproduceren

Gebruik de Python-interpreter van QGIS met de rekenafhankelijkheden van de
plugin. In deze proef zijn onder andere NumPy 2.2.4, SciPy 1.15.3,
Pandas 2.2.3, GeoPandas 1.2.1, Shapely 2.2.0 en NetworkX 3.7 gebruikt.
De aanvullende pakketten zijn buiten de repository geïnstalleerd.

```bash
QT_QPA_PLATFORM=offscreen /usr/bin/python3 \
  ls_netontwerp_wizard/test_den_dungen_scope_integration.py \
  --workdir /tmp/den-dungen-scope --phase all
```

De afzonderlijke fasen `prepare`, `link`, `trenches`, `presentation` en
`cluster` gebruiken de opgeslagen workflowstatus zodat een afgeronde import
niet onnodig wordt herhaald. `background` rendert de echte achtergrond en
`recover` controleert projectherstel en kleurgelijkheid zonder een nieuwe
numerieke clustering. `desktop` vereist een werkende native QGIS-display.

Logs, JSON-rapporten, testpolygonen, GeoPackages, projecten en renders blijven
in de gekozen werkmap. Alleen het integratiescript en deze validatienotitie
horen bij de codewijziging; de grote testuitvoer wordt niet meegecommit.
