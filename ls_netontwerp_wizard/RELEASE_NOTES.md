# LS Netontwerp Wizard v1.33.15

## Sneller clusteren met dezelfde uitkomst

De balansstap in de automatische clustering hergebruikt de reeds berekende kosten voor ongewijzigde stations. Alleen de kolom van het station waarvan de bias verandert wordt opnieuw berekend. Bij gezamenlijke biasnormalisatie blijft de volledige herberekening behouden, zodat ook gelijke kosten en afronding dezelfde keuze opleveren. Capaciteitsgrenzen, routegrenzen, kandidaatvolgorde en herstel van onhaalbare kandidaatsets blijven behouden.

Drie ongeprofileerde metingen per versie, in afzonderlijke processen op dezelfde echte Den Dungen-invoer:

| Losse clusteringberekening | v1.33.14 | v1.33.15 |
|---|---:|---:|
| Meting 1 | 25,116 s | 19,925 s |
| Meting 2 | 25,124 s | 20,173 s |
| Meting 3 | 25,588 s | 20,410 s |
| **Mediaan** | **25,124 s** | **20,173 s** |

De mediane rekentijd is **19,7% korter**. Alle zes runs leveren exact dezelfde aansluitingstoewijzingen, routeafstanden, knoopeigenaars, gekozen kandidaten en beslismeldingen. De invoer bevat 2.763 aansluitingen en 49.084 netknopen; iedere run kiest dezelfde 32 kandidaatstations. Deze meting betreft de numerieke solver; invoer, kaarten, layouts en exports vallen erbuiten. Runtijden hangen af van dataset en computer.

De volledige lokale clusteringfase vanaf dezelfde voorbereide invoer, inclusief kaarten, layouts en projectexport, duurt **59,231 s met v1.33.14** en **52,796 en 54,174 s met v1.33.15**. Het gemiddelde van de twee nieuwe runs is 9,7% korter dan de referentierun. Alle 15 resultaattabellen en de 8.823 × 6.583 kaartpixels op 600 dpi zijn exact gelijk. Deze drie volledige runs gebruiken dezelfde lokale vectorachtergrond, zonder online kaarttegels; XML/Excel-import, BAG-downloads en ontwerpstroomvoorbereiding vallen buiten deze tijdvergelijking.

De volledige lokale QGIS-vergelijking, herhaaltests en gebruikte grenzen staan in [de testverantwoording](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.15/USABILITY_1_33_15.md).

## Duidelijker en betrouwbaarder aanpassen

- **Een nieuw doelstation begint een nieuwe controle.** Na een regelblokkade vervallen de oude probleemkaart en knop **Toch toepassen…** meteen zodra je andere doeltekst typt. De bijbehorende rode verwijzing wordt een actuele aanwijzing om je nieuwe keuzes te controleren. Een bewuste uitzondering kan daardoor niet alsnog naar het vorige doelstation worden toegepast. Gelijke stationsnamen blijven op hun eigen feature-id onderscheiden.
- **Enter in een zoekveld sluit de editor niet.** De toets blijft bij het invoerveld of de suggestielijst. Een bewust gefocuste knop blijft normaal met het toetsenbord werken.
- **Verder na scopeherstel.** Als een ontbrekend of onleesbaar plangebied is hersteld, wordt de geometrie opnieuw gelezen en verdwijnt de oude blokkade. Het opnieuw openen van de editor is daarvoor niet nodig. Ook het uitschakelen van de scopefilter heft die oude melding op.
- **Een verwijderde planlaag geeft uitleg.** Als de in het instellingenvenster gekozen laag intussen uit QGIS is verwijderd, vraagt de plugin om deze opnieuw te laden of een ander plangebied te kiezen. De vorige opgeslagen instellingen blijven behouden.

Automatische sleufaanpassing blijft standaard ingeschakeld. De bestaande regelcontroles, locatie-uitleg, expliciete bevestiging van afwijkingen en ongedaan maken blijven behouden.

## Instellingen veilig opnieuw opslaan

Een mislukte opslag van clusteringinstellingen kan niet meer ongemerkt een nieuwe workflow-JSON combineren met het oude QGIS-project of een gewijzigde actieve scope. Bij een schrijfprobleem herstelt de plugin de vorige bestanden, projectverwijzingen en planvlaggen. Alleen de door die opslag nieuw gemaakte scopekopie en laag worden opgeruimd; bestaande invoer en onopgeslagen laag- of layoutbewerkingen blijven in het open project staan.

De foutmelding geeft aan dat de vorige instellingen behouden zijn en wat je kunt controleren voordat je opnieuw probeert. Als ook het herstel zelf door een bestands- of projectfout wordt verhinderd, meldt de plugin dat expliciet, houdt het project als gewijzigd gemarkeerd en bewaart de beschikbare herstelkopieën. Een nog in het project aanwezige laag wordt nooit onder zijn actieve provider verwijderd.

Negen gerichte native regressietests controleren onder meer een vergrendelde workflow-JSON, een deels geschreven QGZ, een mislukte eerste opslag, het wissen en hergebruiken van de scope, een onvolledige GeoPackage-export, open providers en fouten tijdens het herstel zelf. Daarnaast worden de twee normale schrijffouten op afzonderlijke kopieën van het echte Den Dungen-project getest, inclusief opnieuw proberen en heropenen.

## Testomgeving en behoud van eerdere verbeteringen

De tests gebruiken echte QGIS 3.40.6/PyQGIS en Qt met kopieën van de Den Dungen-testbestanden. Oorspronkelijke invoer wordt met inhoudshashes bewaakt. Deze ronde test de volledige berekening en vectoruitvoer **offline**; nieuwe online kaartdownloads zijn geen gevalideerd onderdeel van deze release. De online kaartfunctie in de plugin is niet gewijzigd.

Native vensterproeven draaien onder Linux met Qt buiten beeld. Een afzonderlijke volledige QGIS Desktop-sessie, Windows/Citrix en QGIS 4 zijn in deze ronde niet gevalideerd. De eerdere Desktop-startproef faalde in deze omgeving ook zonder plugin. De gepubliceerde ZIP wordt afzonderlijk tegen de samengevoegde broncode en met de native pluginloader gecontroleerd.

De ontwerpstroomberekening gebruikt de verbeteringen uit v1.33.13; deze release introduceert daarvoor geen nieuwe rekenregels. Scope vóór en na clustering, de aparte buurtgrens, omkeerbaar verbergen van buitenstations, sleuven vóór clustering, de verwijderde DXF-schemastationskoppeling en de Lovion-fix blijven behouden.

## Installatie

Download **ls_netontwerp_wizard-1.33.15.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.14](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.14)
