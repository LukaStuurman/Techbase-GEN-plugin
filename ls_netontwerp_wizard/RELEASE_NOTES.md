# LS Netontwerp Wizard v1.33.10

## Scope en sleuven vóór clustering

- **Sleuvenlaag voorbereiden** maakt vóór clustering de blijvende, bewerkbare laag **Nieuwe sleuven**. Open bewerkingen worden opgeslagen en de nieuwe lijnen gaan mee naast het oorspronkelijke kabelnet.
- **2e. Scope-layout aanpassen** geeft direct toegang tot de QGIS-layouteditor. De vormgeving van de bestaande Scope na clustering is de gedeelde basis. Eigen teksten, kaartuitsnede, schaal, rotatie en extra items blijven behouden.
- Het volledige bestaande stationskleurenpalet blijft gelijk vóór en na clustering, ook voor verborgen stations en stations zonder gekoppelde aansluitingen.
- **Alle stations buiten de scope verbergen** filtert kaart en stationsoverzicht op de echte polygoon. Grenspunten blijven zichtbaar; uitschakelen herstelt de buitenstations, ook na verversen en heropenen.
- Een afzonderlijk **Buurtgebied** kan bij invoer of later worden geladen. De paarse scopegrens en blauwe gestreepte buurtgrens blijven herkenbaar gescheiden. Het buurtgebied verandert de rekenbegrenzing niet.
- Een projectwissel of verwijderde tekenlaag tijdens tekenen wordt veilig afgehandeld.

## Validatie

De volledige [GitHub-regressiecontrole](https://github.com/LukaStuurman/Techbase-GEN-plugin/actions/runs/48171087758) op de functionele code is geslaagd, inclusief native QGIS-tests en acht nieuwe Qt-widgettests. De releasevoorbereiding wijzigt daarnaast alleen versie en documentatie.

De echte Den Dungen-XML en -XLSX zijn volledig verwerkt in **QGIS 3.40.6** met live PDOK BAG en Kader 2.0: **2.763 aansluitingen**, **5.288 BAG-panden**, **63 ontworpen stations (31 bestaand + 32 nieuw)** en een langste route van **783,25 m** bij een grens van 850 m. Alle capaciteitscontroles en de uitvoer naar QGZ, GeoPackage, PDF, PNG en QPT slagen. De Scope behoudt de 36 oorspronkelijke stationpunten. [Volledige testverantwoording](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.10/DEN_DUNGEN_SCOPE_INTEGRATION.md).

De gebiedscontroles gebruiken proefpolygonen omdat geen scope- of buurtpolygoon was aangeleverd. De XLSX mist volledige LS-schema-invoer; handmatige proefkoppelingen bevestigen niet de oorspronkelijke elektrische topologie. De zelfstandige QGIS Desktop-app bereikte in de testomgeving het testscript niet; een volledige Desktop-kliktest, Windows en QGIS 4 zijn hier niet bewezen. De echte native QGIS-verwerking, layoutexports en Qt-widgettests zijn wel uitgevoerd.

## Installatie

Download **ls_netontwerp_wizard-1.33.10.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.9](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.9) · [Pull request #39](https://github.com/LukaStuurman/Techbase-GEN-plugin/pull/39)
