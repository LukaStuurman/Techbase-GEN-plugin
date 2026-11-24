# LS Netontwerp Wizard v1.33.7

## Clusteringregressies hersteld

- **Gekozen trafocapaciteit:** het expliciet gekozen bronveld krijgt voorrang boven oude meegekopieerde KVA/Max_A-waarden. Een handmatig ingestelde capaciteitsoverride per station blijft leidend. Een ongeldige gekozen waarde valt niet stilzwijgend terug op een ander veld.
- **Stationskeuzes na undo:** een lege actuele regelset blijft leeg. Een ongedaan gemaakte stationskeuze wordt bij opnieuw clusteren niet meer uit oude dashboardgegevens teruggezet.
- **Te verwijderen stations:** bestaande stations met deze keuze worden ook bij rechtstreeks starten via Processing uit de rekeninvoer gehouden. De Scope bewaart de oorspronkelijke stationsinventaris.
- **Kandidaten voor nieuwe stations:** oude Trafo-labels en automatisch voorgestelde locaties gebruiken afzonderlijke vrije kabelknopen. Een kandidaat op een bestaand station of een andere kandidaat laat de directe Voronoi-berekening niet meer vastlopen. Kleine netten hoeven geen overbodige reservelocaties te leveren; capaciteit en maximale route blijven harde voorwaarden.
- **Stationsnamen:** lege of dubbele namen van actieve bronstations worden vóór de berekening met een gerichte melding afgewezen. Daarmee ontstaan geen resultaten met dubbelzinnige Cluster-sleutels.
- **Oorspronkelijke kabelidentiteit:** ongerelateerde kabels met ongeldige of dubbelzinnige groepscodes blokkeren geen bewezen bestaande richting en worden niet als extra bronbewijs gebruikt.
- **Aansluitingen op dezelfde locatie:** verschillende aansluitingen blijven afzonderlijk indeelbaar wanneer de volledige oorspronkelijke kabelroutes aantoonbaar verschillende bronassets gebruiken. Bij gedeelde geleiders, onvolledig bewijs of dezelfde flatkast blijft de gezamenlijke aansluiting ondeelbaar.

## Scope tijdens het ontwerpen

- De A3-layout **Scope** staat al klaar na de ontwerpstroomberekening.
- De werk-Scope wordt bijgewerkt na handmatige, CSV-, schema- en LOVION-stationskoppelingen, inclusief ongedaan maken en resetten, en na stroomwijzigingen, woningtypecorrecties en handmatige/BAG-nieuwbouw.
- Er blijft één Scope-layout met twee actuele momentopnamelagen. Opgeslagen bronlagen blijven bruikbaar als ze uit de lagenboom zijn verwijderd.
- De definitieve Scope gebruikt de daadwerkelijk berekende ontwerpstroomkolom. Nederlandse getallen zoals **7,5** en **1.234,5** worden op dezelfde wijze gelezen als in de berekening.
- Het definitieve clusteringproject houdt een onafhankelijke momentopname; latere bewerkingen aan het werkproject veranderen die niet.
- De kaartroosterenums zijn aangepast voor de QGIS 3/4-API.

## Uitvoer en veilig projectherstel

- Opnieuw clusteren gebruikt een nieuwe resultaatmap. Het aanmaken van de uitvoermap gebeurt vóór de laag met uit te faseren stations wordt opgeslagen.
- De uitvoer wordt gecontroleerd op GeoPackage-tabellen, CSV, eventuele shapefiles, het QGIS-project, beide layouttemplates en PNG/PDF.
- Bij een kaart- of layoutfout blijven de berekende gegevens behouden. Een onvolledige presentatie wordt herkenbaar gemeld en kan met **Berekend project herstellen** worden aangevuld.
- Ontbrekende kaarten worden ook hersteld wanneer oude workflowmetadata de oorspronkelijke aansluitingenbron niet meer vermeldt.
- Een mislukte herstelpoging zet de vorige project- en layoutbestanden terug en verwijdert gedeeltelijk aangemaakte presentatiebestanden. De numerieke GeoPackage blijft behouden; de fout wordt nog steeds gemeld.

## Controle

De wijzigingen hebben gerichte regressietests voor gekozen capaciteit, kandidaatlocaties, stationsnamen, kabelidentiteit, werk-Scope, opnieuw clusteren en projectherstel. De tests gebruiken echte QGIS-objecten, opgeslagen GeoPackages, de rekenkern en afzonderlijke projectgeneratorprocessen. Hersteltests injecteren zowel workerfouten als ongeldige uitvoer en controleren dat bestaande bestanden intact blijven.

De GitHub-controle omvat daarnaast de bestaande Kader 2.0/3.2-tabellen, wizardvensters, stationsretentie, aftakkingen, kabeltracering en controlebestanden. Installatie en native QGIS-tests hebben afzonderlijke tijdslimieten en directe loguitvoer. De SciPy-afhankelijkheid voor de rekentests is expliciet opgenomen.

**Testgrens:** lokale native controles met QGIS 3.40.6 en GitHub-controles met QGIS 3.40.15, op synthetische netten en opgeslagen projectfixtures. Deze release bevat geen nieuwe volledige berekening van de actuele GEN-productiedata en geen afzonderlijke native Windows/QGIS 4-proef.

## Installatie

Download **ls_netontwerp_wizard-1.33.7.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS volledig. Gebruik voor een bestaande berekening **Berekend project herstellen** om de presentatie opnieuw op te bouwen; reken opnieuw wanneer je gewijzigde clusteringregels op het ontwerp wilt toepassen.

[Vorige versie v1.33.6](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.6) · [Pull request #34](https://github.com/LukaStuurman/Techbase-GEN-plugin/pull/34)
