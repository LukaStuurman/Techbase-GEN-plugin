# Clustering makkelijker aanpassen — 1.33.12

## Gebruik

In de visuele clustereditor selecteer je aansluitingen met de lasso of via een
hele broncluster. Zoek of klik het doelstation. Het overzicht toont de verwachte
stationsbelasting. **Sleuven en routes automatisch aanpassen** staat standaard
aan. Daarna kun je de aansluitingen overzetten of clusters samenvoegen.

De bron- en doelroutes worden samen opnieuw verdeeld over de aanwezige sleuven.
Een oude bronroute blijft dus niet zonder nieuwe beoordeling een beschikbaar
alternatief blokkeren. De plugin probeert verschillende routevolgordes en kan
een werkelijk blokkerende buurroute meenemen. Aansluitingen van zo'n buurcluster
blijven bij hun eigen station. Een te lange eerste exclusieve route is reden
om verder te zoeken naar een oplossing binnen de ingestelde afstand.

De optie geldt ook voor nieuw aangemaakte clusters, de klassieke correctiepagina
en **Clustering aanpassen/stationsbeheer**. Die beheerpagina kan meerdere
wijzigingen in één wachtrij gezamenlijk verwerken; de gebiedsopbouw vindt pas
bij de uiteindelijke toepassing plaats.

### Als een wijziging wordt geblokkeerd

De regelkaart geeft vier concrete antwoorden:

| Onderdeel | Wat je ziet |
| --- | --- |
| Regel | Welke ontwerpregel de wijziging tegenhoudt |
| Waarom | Bijvoorbeeld de nieuwe belasting tegenover de stationscapaciteit of de lengte van een gedeeld routedeel |
| Waar | Betrokken cluster(s), aansluitingsobjecten en een werkelijke kaartgeometrie |
| Oplossen | Een passende actie, zoals minder aansluitingen kiezen, een ander station kiezen, een complete tak verplaatsen of een echte sleuf herstellen |

**Toon probleem op kaart** zoomt en laat de locatie oplichten. De selectie van
aansluitingen en doelstation blijft behouden. Als automatisch aanpassen uitstaat,
kan **Automatisch opnieuw proberen** die optie inschakelen en dezelfde wijziging
opnieuw controleren. De pagina scrolt naar de regeluitleg wanneer deze verschijnt.

Een te hoge verwachte stationsbelasting verbergt de route naar deze uitleg niet:
de primaire actie heet dan **Controleer wijziging**. De echte worker beslist
nog steeds of toepassen is toegestaan.

### Bewuste afwijkingen

**Toch toepassen…** toont de precieze regels waarvoor een uitzondering nodig is.
Na bevestiging worden alleen die benoemde regels voor hetzelfde voorstel
toegestaan. De andere controles blijven werken. Er is geen permanente globale
uitschakeling in deze begeleide actie.

| Uitzondering | Betekenis |
| --- | --- |
| `station_capacity` | Bewust boven de actuele ontwerpcapaciteit van een station komen |
| `max_route` | Bewust de ingestelde maximale routelengte overschrijden |
| `shared_routes` | Bewust een echt sleufroutedeel met een andere cluster delen |
| `cluster_exclaves` | Bewust een afwijking van de samenhang van clustergebieden accepteren |

Een ontbrekende fysieke netwerkverbinding is niet overrulebaar. Ook de oude
`force_assignment`-/`ALLES_TOESTAAN`-ingang kan geen rechte lijn tussen
losgekoppelde netdelen meer aanmaken. Ontbreekt een bruikbaar netwerkpad, herstel
of teken dan een echte sleuf via **5. Sleuven/routes openen**, of kies een
bereikbaar station.

De bevestiging hoort bij de getoonde selectie, instellingen en brongegevens.
Deze worden vóór én na de bevestiging gecontroleerd. Als ze zijn veranderd,
moet het gewijzigde voorstel opnieuw worden beoordeeld. Een eventueel volgende
blokkade vraagt om een nieuwe, gerichte keuze.

Toegepaste afwijkingen hebben een amber melding en worden bij het project
bewaard. Een succesvol gecontroleerd voorstel zegt expliciet dat het nog niet
is toegepast. Bij vervolgwijzigingen blijven eerdere bewuste afwijkingen als
historische melding terug te vinden; die historie is geen verklaring dat een
oude afwijking nog steeds actueel is. Sla het QGIS-project op om de projectnotities
te bewaren; de beheerpagina slaat het project bij toepassen zelf op. De
correctiemap bevat daarnaast de samenvatting en herstelbestanden.

## Opslag en herstel

De vier resultaatlagen worden samen in één SQLite-transactie aangepast. Een fout
in de tweede of latere tabel draait ook eerdere tabelwijzigingen terug. Daarvoor
moeten de vier ongefilterde lagen uit hetzelfde `clustering_ontwerp.gpkg` komen.
Losse shapefile-/geheugenlagen en actieve filters op de resultaatlagen worden
vóór de berekening geweigerd. De melding verwijst naar het opnieuw openen van het
berekende project of het verwijderen van de betreffende filters. De aparte
Scope-presentatie en haar buitenstationsfilter blijven beschikbaar.

De beheerpagina bewaart bij **Ongedaan maken** niet alleen de lagen en
stationskeuzes, maar ook de voorgaande regeluitleg. Undo werkt na heropenen en
weigert latere wijzigingen in ontwerp, beleid of diagnostiek te overschrijven.
Bij oudere batchresultaten zonder het presentatieveld `Volgnummer` blijft ook
het oorspronkelijke schema behouden. De klassieke processingtool behoudt haar
bestaande mogelijkheid om dit presentatieveld toe te voegen, nu binnen de
transactie.

Kaartopmaak en layoutverversing vinden na de gegevensopslag plaats. Als die stap
faalt, meldt de plugin dat het ontwerp al is toegepast en dat de presentatie
opnieuw ververst moet worden. Het ontwerp wordt daardoor niet als een geweigerde
wijziging gepresenteerd. Een zojuist succesvol aangemaakt cluster wordt niet meer
als tijdelijk station verwijderd bij een daaropvolgende opmaakfout.

## Gerichte codecontrole

De onafhankelijke controle vond en herstelde drie problemen rond de nieuwe
bediening:

- Bij een nieuw cluster veranderde de automatische locatiekeuze de context ná
  vastlegging. De gekozen locatie en naam worden nu vóór de controle vastgelegd;
  een tijdelijk doelstation maakt de retry niet ongeldig.
- Een fout in de presentatie na een geslaagde worker kon het echte nieuwe
  station, gebied en routerecord verwijderen. Alleen fouten vóór worker-success
  mogen tijdelijke records opruimen.
- Een bronwijziging tijdens de bevestigingspopup kon een oude regeltoestemming
  hergebruiken. Alle drie de interfaces controleren het voorstel ook ná de popup.

Diagnostiek blijft bij het oversteken van de procesgrens behouden. QGIS kan een
uitzondering naar tekst omzetten; een expliciete JSON-envelope en een afzonderlijk
diagnostiekbestand houden de regel, objectnummers en geometrie beschikbaar. De
ruwe JSON wordt niet als voortgangstekst aan de gebruiker getoond.

De volledige GitHub-controle vond daarnaast dat de bestaande dynamische
laadroute voor een nieuwe clustering geen packagecontext meegaf aan de rekenkern.
De nieuwe herrouteringsmodule moet daarom ook rechtstreeks naast de rekenkern
geladen kunnen worden. Dit pad wordt bewaakt door de bestaande
`test_clustering_options.py` via de echte workflow en door `test_threads.py`
via een losse bestandsimport. Package-imports en afzonderlijke workers blijven
met dezelfde module werken.

## Validatie

Datum: **9 december 2026**. Native omgeving: **QGIS 3.40.6-Bratislava**,
Python 3.13.5 en echte PyQt5-widgets. Er zijn geen nieuwe externe afhankelijkheden
aan de plugin toegevoegd.

| Suite | Gecontroleerd |
| --- | --- |
| `test_cluster_auto_rerouting.py` — 8 tests | Bronroute vrijmaken, andere routevolgorde, buurroute omleggen, harde onderbreking, gerichte capaciteit/lengte/gedeelde-routekeuzes, lengte als zoekcriterium, samenvallende knopen en nul-rekenfactor |
| `test_cluster_editing_workers.py` — 10 tests | Echte processing- en batchworkers, foutserialisatie, preview/toepassen/heropenen/undo, oude schema's, laagfilters, SQLite-rollback, bronwijziging vóór/tijdens bevestigen en layoutfout na commit |
| `test_cluster_editing_feedback.py` | Echte Qt-regelkaart, kaarttransformatie en behoud van selecties, klassieke adapter, exacte uitzonderingen, gewijzigd voorstel, projecthistorie en een echte nieuwe-clusterretry met daaropvolgende opmaak-/auditfouten |
| `test_guided_cluster_editing.py` | Begeleide editor, zoeken, echte move/new/merge-workers, voorbereidende indeling en annuleren |
| `test_cluster_editor_progress.py` | Leesbare, niet-overlappende voortgang en bediening op twee venstergroottes |
| `test_cluster_management.py`, `test_cluster_extensions.py` | Wachtrij, herverdeling, stationsbeheer, locatiekiezer, extra clusterbewerkingen, toepassen en undo |
| `test_correction_click.py`, `test_uniform_ui.py` | Qt-knopaanroepen, herhaalde correcties, herstelde nummering en de bestaande pagina's/uitklapbare instellingen |

Deze suites draaien ook in de GitHub-controle naast de bestaande invoer-, Scope-,
workflow-, Lovion- en automatische-clusteringtests. De oudere Qt-tests zijn zo
opgeruimd dat hun vensters en providers vóór QGIS-afsluiting worden vernietigd.
De test voor geavanceerde dashboardknoppen klikt nu de bestaande uitklapoptie
aan; dezelfde standaard ingeklapte toestand is onafhankelijk op v1.33.11 bevestigd.

De [volledige Den Dungen-proef](DEN_DUNGEN_CLUSTER_EDITING_VALIDATION.md) gebruikt
een veilige kopie van het bestaande resultaat met 2.763 aansluitingen, 63 stations
en 12.275 genode lijnfeatures. Werkelijk toepassen, bevestigen, QGZ heropenen en
exacte undo slagen. Alle 23 oorspronkelijke resultaatbestanden blijven identiek.
De onafhankelijk uit de uitvoerlijnen opgebouwde netwerkgraaf bevestigt de
verbinding van alle aansluitingen in de gewijzigde clusters.

De verkennende rekenkernelmeting van een bestaande succesvolle verplaatsing is
11,06 s oud tegenover 2,81 s nieuw, met uitgestelde gebiedsopbouw. De volledige
nieuwe native toepassing duurt 11,16 s en undo 0,81 s. Deze verschillende metingen
zijn geen algemene viermaal-sneller-belofte voor de interface.

## Bewijsgrenzen

De herroutering zoekt maximaal 24 routepogingen en maximaal 6 extra buurclusters,
met maximaal 12 onderscheiden volgordes per uitbreidingsronde. Dat voorkomt een
onbegrensde zoektocht, maar garandeert niet dat iedere theoretische exclusieve
oplossing wordt gevonden. De melding zegt daarom dat geen oplossing is gevonden.

Van 24 verkennende Den Dungen-verplaatsingen slaagden 7 zowel met de oude als de
nieuwe aanpak; 17 nieuwe pogingen meldden routeconflicten. In deze beperkte set
is geen oud-geblokkeerd/nieuw-geslaagd echt geval gevonden. Het nieuwe oplossen
van zulke routeblokkades is wel bewezen met gecontroleerde geometrieën en
dezelfde echte rekenkern. De fysieke onderbreking en gereserveerde-routeblokkade
in Den Dungen worden terecht geweigerd en veranderen het ontwerp niet.

Deze release is niet als zelfstandige QGIS Desktop-kliktest op Windows/Citrix of
in QGIS 4 gevalideerd. De native QGIS-onderdelen, Qt-bediening, workers,
GeoPackages, layouts en projectheropening zijn wel echt uitgevoerd. De volledige
oorspronkelijke autoclustering is voor deze bewerkingswijziging niet opnieuw
gedraaid; de eerdere volledige proef staat in
[de Scope-integratieverantwoording](DEN_DUNGEN_SCOPE_INTEGRATION.md).
