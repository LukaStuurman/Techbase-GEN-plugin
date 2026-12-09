# LS Netontwerp Wizard v1.33.12

## Aansluitingen eenvoudiger overzetten

- **Sleuven en routes automatisch aanpassen** staat standaard aan in de visuele editor, de klassieke correctiepagina en het gezamenlijke clusterbeheer.
- Bron- en doelroutes worden opnieuw verdeeld over bestaande sleuven. De plugin probeert andere routevolgordes en kan aantoonbaar blokkerende buurclusters herrouteren. De aansluitingen van die buurclusters blijven bij hun eigen station.
- Ook de maximale routelengte telt mee tijdens het zoeken: een eerste vrije maar te lange route stopt het zoeken niet meteen.
- Bij een blokkade staan **Regel**, **Waarom**, **Waar** en **Oplossen** op dezelfde pagina. **Toon probleem op kaart** zoomt en markeert zonder je verplaatsingsselectie te wijzigen.
- **Toch toepassen…** vraagt alleen om de getoonde, benoemde regelafwijkingen. Die worden bij het project bewaard en na heropenen herkenbaar getoond. Een gewijzigd voorstel kan een eerdere bevestiging niet hergebruiken.
- Capaciteit, lengte, gedeelde routes en gebiedssamenhang kunnen bewust worden uitgezonderd. Een ontbrekende fysieke netwerkverbinding blijft geblokkeerd; de oude rechte noodlijn is verwijderd.

## Betrouwbaar toepassen en herstellen

- De vier resultaatlagen worden in één database-transactie opgeslagen. Hiervoor gebruikt de correctie de ongefilterde lagen uit hetzelfde `clustering_ontwerp.gpkg`; losse of gefilterde resultaatlagen krijgen vooraf een herstelmelding.
- De beheerpagina bewaart de eerdere regeluitleg bij undo. Terugzetten werkt ook na opnieuw openen en overschrijft geen latere ontwerp- of beleidswijzigingen.
- Een gecontroleerd voorstel met afwijkingen zegt duidelijk dat het nog niet is toegepast. Een volgende controle die alleen stationsbeleid verandert, houdt eerdere afwijkingen zichtbaar.
- Bij een kaart- of layoutfout na geslaagd opslaan blijft het toegepaste ontwerp behouden. Een nieuw aangemaakt cluster wordt dan niet meer ten onrechte als tijdelijk record verwijderd.
- Een mislukte nieuwe-clusterpoging houdt de gekozen stationslocatie vast, zodat een gerichte uitzondering opnieuw kan worden toegepast.

## Getest met echte Den Dungen-resultaten

De native proef gebruikt **QGIS 3.40.6**, echte Qt-widgets, geïsoleerde rekenprocessen en GeoPackages met **2.763 aansluitingen en 63 stations**. Getest zijn werkelijk toepassen, weigeren, bevestigen, opslaan, QGZ heropenen en undo. De oorspronkelijke 23 resultaatbestanden blijven ongewijzigd.

Een normale verplaatsing is volledig toegepast in **11,16 s** en exact teruggezet in **0,81 s**. De gewijzigde clusters behouden aantoonbaar aangesloten routes zonder gedeelde route of segmenten buiten het bestaande netwerk. Een echte capaciteitsoverschrijding wordt eerst geweigerd en daarna uitsluitend met de bevestigde capaciteitsuitzondering toegepast; die melding blijft na heropenen zichtbaar.

In een afzonderlijke rekenkernelmeting met uitgestelde gebiedsopbouw daalt dezelfde verplaatsing van **11,06 s naar 2,81 s**. Dat is geen algemene snelheidsbelofte voor de volledige interface. Alternatieve routevolgordes en het vrijmaken van een buurroute zijn daarnaast met gecontroleerde geometrische regressies bewezen.

De nieuwe automatische tests omvatten **8 backendregressies**, **10 native worker-/transactietests**, de uitgebreide Qt-feedbacktest en de bestaande tests voor de begeleide editor, voortgang, clusterbeheer en de extra clusterbewerkingen. De automatische GitHub-controle voert deze naast de bestaande plugincontroles uit.

[Codecontrole en werkwijze](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.12/CLUSTER_EDITING_1_33_12.md) · [Den Dungen-validatie en bewijsgrenzen](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.12/DEN_DUNGEN_CLUSTER_EDITING_VALIDATION.md)

## Gebruik en grenzen

Selecteer aansluitingen, kies het doelstation en laat automatisch aanpassen aanstaan. Bij een blokkade bekijk je de probleemplek en herstelactie, of kies je de expliciete uitzondering. Ontbreekt een netwerkverbinding, teken of herstel dan eerst een echte sleuf.

De zoekactie is begrensd tot 24 routepogingen en 6 extra buurclusters. Zij kan daarom niet iedere theoretisch mogelijke exclusieve indeling garanderen. Een zelfstandige QGIS Desktop-kliktest op Windows/Citrix en QGIS 4 zijn voor deze release niet uitgevoerd; de genoemde native QGIS-tests zijn wel daadwerkelijk uitgevoerd.

De Scope-voorbereiding, aparte buurtgrens, verwijderde DXF-schemastationskoppeling en Lovion-fix uit de vorige releases blijven aanwezig.

## Installatie

Download **ls_netontwerp_wizard-1.33.12.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS en open het berekende clusteringproject.

[Vorige release v1.33.11](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.11)
