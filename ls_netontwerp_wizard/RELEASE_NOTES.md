# LS Netontwerp Wizard v1.33.11

## Stationskoppeling en Lovion

- **1.4. Voedend station uit LS-schema** en de zelfstandige DXF-schemastationskoppeling zijn verwijderd, inclusief de bijbehorende dashboardingangen, vergelijkings-, schrijf-, rapport- en undo-routes.
- Na het invoeren van een stationsnummer wacht de Lovion-macro **500 ms** en gaat door naar **EXPLORE → Start query**. De onbetrouwbare OCR-controle op exact het net ingevoerde nummer is verwijderd. Werkelijk mislukte invoer, annuleren, zoekresultaten en export worden nog gecontroleerd.

## Hersteld bij de codecontrole

- Workflowopslag vervangt de bestaande JSON pas nadat het nieuwe bestand volledig is geschreven; een schrijffout beschadigt de vorige workflow niet.
- Herstelsleuven behouden het oorspronkelijke CRS, attributen, opmerkingen en open bewerkingen. Tijdelijke tekenlagen komen na opslaan en heropenen niet meer leeg terug.
- Uitgestelde tekenacties kunnen een nieuwe tekening niet meer verwerken of annuleren. Verwijderde lagen, sluiten en plugin-unload worden veilig afgehandeld.
- Een mislukte buurtgebied-schrijfactie herstelt de vorige Scope-filter, tabel, kleuren en kaartuitsnede. Ontbrekende gebiedsbestanden laten geen nieuwe snapshotlagen achter.
- Sluiten van een oude layouteditor kan na een projectwissel geen nieuw project overschrijven. Een callback van een verwijderd pluginvenster stopt zonder verdere opslag.
- Stationsnamen met voorloopnullen worden beschermd tegen numerieke kolommen. BAG-import weigert ontbrekende CRS-informatie en onvolledige dubbelcontrole door een laagfilter.
- Excel-CSV's in UTF-16 worden correct gelezen. Dubbele kolomkoppen, meerdere ID-kolommen en beschadigde tekst worden vóór bewerken gemeld.

## Validatie

**42 gerichte controles** slagen: tekenacties (8), workflowpersistentie (7), Scope-foutpaden (5), CSV/BAG-invoer (13), behouden schema-parsers (3) en Lovion-stationsinvoer (6). Bestaande native QGIS-tests voor interface, Scope, sleuven, netwerk en stationspresentatie slagen eveneens. Alle suites zijn opgenomen in de automatische GitHub-controle.

De handmatige stationskoppelproef is opnieuw met de echte Den Dungen-data uitgevoerd. Na drie proefkoppelingen en één herkoppeling zijn alle bronwaarden hersteld; de volledige tabel met 2.763 aansluitingen en de import-/resultaat-GeoPackages zijn ongewijzigd. De volledige clustering is in de vorige release gevalideerd en hiervoor niet herhaald.

De lokale tests gebruiken QGIS 3.40.6 en PowerShell 7.5.4. De PowerShell-parser en productiefunctie zijn echt uitgevoerd met gesimuleerde GUI-grenzen; er is geen live Lovion-/Windows-/Citrix-sessie bediend. Een zelfstandige QGIS Desktop-kliktest en QGIS 4 zijn hier niet bewezen. [Volledige codecontrole en testverantwoording](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.11/PLUGIN_REVIEW_1_33_11.md).

## Installatie

Download **ls_netontwerp_wizard-1.33.11.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.10](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.10)
