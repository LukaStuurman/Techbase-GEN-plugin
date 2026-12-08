# Codecontrole en gebruikerswijzigingen — v1.33.11

Deze ronde volgt op de gepubliceerde v1.33.10 met de Scope- en sleuvenworkflow.
De controle richtte zich op opslag, projectwissels, uitgestelde GUI-acties,
CSV/BAG-invoer, Scope-presentatie en de stationskoppeling. Daarnaast zijn de
twee aanvullende gebruikersverzoeken uitgevoerd: de zelfstandige
DXF-schemastationskoppeling verwijderen en de onbetrouwbare Lovion-invoercontrole
weghalen. Hieronder staat wat daadwerkelijk is gereproduceerd en gecontroleerd.

## Gewijzigde stationsfuncties

### Zelfstandige DXF-schemastationskoppeling verwijderd

Pagina **1.4. Voedend station uit LS-schema**, haar dashboardknoppen,
initialisatie, navigatie, uitleg en afsluitroute zijn verwijderd. Ook de
exclusieve directe DXF-herleiding en de schema-vergelijkings-, schrijf-, rapport-
en undo-routes zijn verwijderd. De gewone CSV-, Lovion- en handmatige
stationskoppeling blijven onder **1.2. Stationskoppeling** beschikbaar.

De afzonderlijke clustering met behoud van oorspronkelijke kabelgroepen gebruikt
nog gedeelde XML/Excel/DXF-parsers. Deze blijven beschikbaar voor die functie;
de relevante parsercontroles staan voortaan in `test_retention_schema.py`.
De drie eerdere schema-validatiedocumenten zijn als historische documentatie
gemarkeerd, zodat zij niet meer als actuele bedieningsinstructie worden gelezen.

### Lovion gaat na het intypen door naar de query

`Open-LovionConnectionsForStation` wachtte na een geslaagde toetsenbordinvoer
maximaal 30 seconden op OCR-herkenning van exact het stationsnummer. Die
vergelijking kon een correct ingevoerd nummer afwijzen. De vergelijking is
vervangen door een normale invoerpauze van **500 ms**, gevolgd door
**EXPLORE → Start query**.

De daadwerkelijke invoerfout, annuleren/muisstop, het beginvenster, verse
queryresultaten, trafostatus/selectie en de aansluitingenlijst/export blijven
gecontroleerd. De lokale wijziging en de nieuwe bronhash zijn vastgelegd in
`ls_netontwerp_wizard/assets/lovion/UPSTREAM.md`.

## Gereproduceerde fouten en herstel

| Onderdeel | Probleem vóór herstel | Gedrag na herstel |
| --- | --- | --- |
| Workflowopslag | Een onderbroken schrijfactie kapte bestaande JSON af tot een ongeldig bestand. | Eerst volledig schrijven naar een tijdelijk bestand in dezelfde map, flush/fsync, daarna vervangen; de vorige JSON blijft behouden bij een schrijffout. |
| Herstelsleuven | Bestaande vroege sleuven werden gekopieerd zonder CRS-transformatie, attributen en open bewerkingen. | Dezelfde persistente opslagroute wordt gebruikt; geometrie, CRS, opmerkingen en open bewerkingen blijven behouden. |
| Annuleren en projectwissels | Een oude Qt-callback kon een nieuw gestarte tekening verwerken of verwijderen; een verwijderde laag veroorzaakte een C++-objectfout. | Callbacks horen bij hun oorspronkelijke laag/sessie en stoppen als die niet meer actief is. Sluiten en plugin-unload ruimen tijdelijke tekenacties op. |
| Project heropenen | Tijdelijke sleuf-, herstel- en gebiedsgrenstekenlagen kwamen leeg terug in opgeslagen QGZ-projecten. | Benodigde geometrie en CRS worden eerst overgenomen; de tijdelijke laag verdwijnt vóór de projectopslag. |
| Scope-buurtgebied | Een echte OGR-schrijffout liet een deels toegepaste stationsfilter en afwijkende layoutinstellingen achter. | De oude subsets, tabel, kleuren, kaartuitsnede, laaginstellingen en projectstatus worden hersteld. |
| Ontbrekende Scope-invoer | Een ontbrekend buurtbestand liet nieuwe snapshotlagen achter. | Gebiedsbestanden worden gecontroleerd voordat de nieuwe snapshots worden gemaakt. |
| Layouteditor sluiten | Een uitgestelde save kon na een projectwissel de Scope van het nieuwe project overschrijven. | De callback bewaart de oorspronkelijke layoutidentiteit. Opslaan als van hetzelfde live project blijft werken. |
| Verwijderd pluginvenster | Een late layoutcallback schreef nog bestanden en benaderde vernietigde Qt-widgets. | De callback stopt zodra de pagina door Qt is verwijderd. |
| Stationsnamen | Een numerieke Station-kolom zette `001.020` stilzwijgend om in `1.02`. | Bestaande stationskolommen moeten tekst zijn; onveilige invoer wordt vóór bewerken geweigerd. |
| BAG-coördinaten | Een bron zonder geldig CRS kon graden als RD-coördinaten opslaan. | Bron, doel en eventuele pandenlaag moeten een geldig coördinatenstelsel hebben. |
| Dubbele BAG-objecten | Een laagfilter verborg bestaande BAG-ID's voor de dubbelcontrole. | De dubbelcontrole vereist een volledige, ongefilterde doellaag en wijzigt het filter niet zelf. |
| CSV-invoer | Dubbele kolomkoppen gaven verschillende resultaten per leesroute; UTF-16 Excel-exporten werden verkeerd gelezen. | Unieke kolomkoppen en één ID-kolom zijn vereist; UTF-16 LE/BE wordt correct gelezen; beschadigde tekst en onvolledige rijen geven een duidelijke fout. |

## Gerichte regressies

De fouten zijn vóór herstel gereproduceerd. De volgende gerichte suites slagen:

| Suite | Aantal controles | Omgeving |
| --- | ---: | --- |
| `test_drawing_lifecycle.py` | 8 | Echte QGIS-lagen, Qt-events en QGZ-heropenen |
| `test_workflow_persistence_review.py` | 7 | Echte QGIS-opslag en een subprocess met een echte OS-schrijfgrens |
| `test_scope_failure_paths.py` | 5 | Echte OGR-schrijffout, Qt-widgets en projectbestanden |
| `test_input_integrity.py --native` | 13 | CSV-tests plus echte QGIS-invoerlagen |
| `test_retention_schema.py` | 3 | Behouden schema-parsers en kabelgroep-/veldkoppeling |
| `test_lovion_station_entry.ps1` | 6 | Echte PowerShell-parser en productiefunctie met gesimuleerde externe GUI |

Dat zijn **42 gerichte controles**. Daarnaast slagen bestaande tests voor Scope,
Scope-kleuren, vroege sleuven, workflow, netwerkherstel, stationspresentatie en
de uniforme interface. De nieuwe suites en de aangepaste stationspresentatie
zijn opgenomen in GitHub Actions. De release wordt alleen vrijgegeven na een
geslaagde volledige controle op de uiteindelijke PR-commit.

De lokale QGIS-controles gebruiken **QGIS 3.40.6-Bratislava**. De Lovion-test
gebruikt **PowerShell 7.5.4 op Linux**: het gehele PowerShell-bronbestand wordt
geparseerd en de echte stationsfunctie wordt uitgevoerd; alleen de externe
GUI-grenzen zijn gesimuleerd. Zes gevallen bevestigen doorgaan bij ontbrekende
nummer-OCR, en stoppen bij werkelijk mislukte invoer, annuleren, ontbrekend
beginvenster, onleesbare queryresultaten of ontbrekende aansluitingenlijst.

## Echte Den Dungen-data opnieuw gecontroleerd

Na verwijdering van de schemapagina is de handmatige koppelproef uit het
integratiescript opnieuw uitgevoerd op het bestaande Den Dungen-werkproject:
drie echte aansluitingen gekoppeld, één herkoppeld en de Scope vernieuwd en
gerenderd. De proefkoppelingen zijn in `finally` teruggezet.

Een onafhankelijke vergelijking vóór en na bevestigt exact dezelfde volledige
invoertabel met **2.763 aansluitingen**. De SHA-256 van het import-GeoPackage en
het numerieke clusteringresultaat bleef eveneens gelijk. Er is voor deze
opslag-/invoerwijzigingen geen nieuwe volledige clustering gestart. De eerdere
volledige berekening en exports zijn beschreven in
[de Den Dungen-integratievalidatie](DEN_DUNGEN_SCOPE_INTEGRATION.md).

## Testgrenzen

Er is geen live Lovion-/Windows-/Citrix-sessie bediend. De echte scherminteractie
van de macro is daarmee niet opnieuw end-to-end bewezen. De eerdere beperking
bij het starten van de zelfstandige QGIS Desktop-app in deze omgeving blijft
geldig; native PyQGIS, Qt-widgets, projectopslag en layoutexports zijn wel getest.
QGIS 4 en Windows zijn in deze lokale ronde niet afzonderlijk uitgevoerd.
