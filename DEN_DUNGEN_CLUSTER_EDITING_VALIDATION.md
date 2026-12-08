# Validatie: clusters aanpassen met automatische routes

Datum: 9 december 2026 (Europe/Amsterdam).

De wijziging is getest met de echte Den Dungen-resultaatlagen in QGIS 3.40.6.
Een gewone verplaatsing, een bewust geaccepteerde capaciteitafwijking,
heropenen van het project en ongedaan maken zijn geslaagd. Een fysiek
onbereikbare aansluiting bleef geblokkeerd, ook met alle benoemde uitzonderingen.
Een verplaatsing waarvoor de begrensde routezoekactie geen exclusieve route
vond, gaf een concrete diagnose en liet het ontwerp ongewijzigd.

Het reproduceerbare script staat in
[test_cluster_editing_integration.py](ls_netontwerp_wizard/test_cluster_editing_integration.py).
Dit is een expliciet uit te voeren integratietest op bestaande rekenresultaten;
het is geen nieuwe volledige automatische clustering.

## Gegevens en testomgeving

De invoer is het eerder volledig doorgerekende Den Dungen-resultaat uit
[de Scope-integratievalidatie](DEN_DUNGEN_SCOPE_INTEGRATION.md):

| Onderdeel | Omvang |
|---|---:|
| Aansluitingen | 2.763 |
| Ontworpen stations | 63 |
| Totale ontwerpstroom | 26.206,2 A |
| Genode sleuffeatures | 12.275 |
| Netwerkknopen | 49.084 |
| Netwerkverbindingen | 49.873 |
| Losse fysieke netwerkcomponenten | 8 |
| Langste oorspronkelijke route | 783,250313 m |

De 63 ontwerpstations bestaan uit 31 bestaande en 32 nieuwe stations.
De uitvoerbron is 05_clustering/clustering_ontwerp.gpkg, SHA-256:

~~~text
17fa4f6220649bedd5ecb94edef1813b5e195a5d40a7c1d060d8c276dee5a31d
~~~

Gebruikte runtime: /usr/bin/python3 3.13.5, native QGIS
3.40.6-Bratislava, PyQt5, GeoPandas, Shapely 2, NumPy, SciPy en NetworkX.
Qt draaide met QT_QPA_PLATFORM=offscreen. De echte QGIS-vectorproviders,
Qt-widgets, afzonderlijke rekenprocessen en GeoPackage-transacties zijn gebruikt.
De rekenkernel, toepassen, ongedaan maken en bevestigingsdialoog zijn niet
vervangen door mocks.

Elke proef kreeg een byte-identieke GeoPackage-kopie en een nieuw QGIS-project.
Het oorspronkelijke QGZ en zijn absolute bronverwijzingen zijn niet geopend.
Alle zes gebruikte kaartlagen verwezen naar de betreffende kopie. Er was geen
verwijzing naar het oorspronkelijke workflow-statebestand. De SHA-256-hashes
van alle **23 oorspronkelijke resultaatbestanden** waren na afloop identiek.

## Resultaten

De genoemde FID's zijn de oorspronkelijke objectnummers in de resultaatlaag
aansluitingen_geclusterd; het zijn geen nulgebaseerde rekenindices.
De tijden zijn gemeten wandkloktijden in deze testomgeving, geen prestatienorm.

| Proef | Verwacht en waargenomen resultaat | Tijd |
|---|---|---:|
| FID 1228: N-20 → N-23 | Standaard automatisch herrouteren; bron- en doelroute bijgewerkt zonder uitzonderingen | 11,16 s |
| Die toepassing ongedaan maken | Alle oorspronkelijke featuretabellen, velden, FID's, waarden en geometrieën exact teruggezet | 0,81 s |
| FID's 778 en 463: N-10 → 044.521 | Standaard geblokkeerd: 585,6 A bij 579,710145 A capaciteit | 5,65 s |
| Dezelfde capaciteitafwijking bewust accepteren | Alleen station_capacity toegestaan; resultaat, routes en gebieden toegepast | 11,70 s |
| Capaciteitafwijking na heropenen ongedaan maken | Gegevens en uitzonderingenregistratie exact hersteld | 0,77 s |
| FID 1915: N-30 → N-32, alle vier uitzonderingen aangevraagd | network_disconnected; geen toepassing en geen overrideknop voor deze blokkade | 4,63 s |
| FID 701: N-20 → N-19 | Na 17 routevolgordes nog een route_conflict; concrete gedeelde stukken gemeld, ontwerp ongewijzigd | 8,65 s |

### Gewone verplaatsing

De werkelijke knop **Alles toepassen** in de beheerpagina verplaatste uitsluitend
FID 1228. Het bronstation N-20 hield 87 aansluitingen; N-23 kreeg 110
aansluitingen en een belasting van 800,6 A. Alleen de routes van deze twee
clusters veranderden.

Een onafhankelijke controle bouwde uit de opgeslagen uitvoerlijnen opnieuw
een netwerk op de gedocumenteerde decimeterprecisie. Alle **197 aansluitingen**
van de gewijzigde clusters waren verbonden met hun eigen station. De verplaatste
aansluiting lag op de nieuwe doelroute. De gewijzigde lijngeometrie bevatte
**0 m buiten het bestaande sleuvennet** en **0 m gedeelde route** met andere
clusters.

Alle 2.763 aansluitingen, oorspronkelijke identificatievelden, ontwerpstromen
en puntcoördinaten bleven behouden. De tellingen en belastingen van alle
63 stations kwamen overeen met de aangesloten punten. Niet betrokken
GeoPackage-featuretabellen bleven identiek. **Laatste toepassing ongedaan maken**
herstelde de volledige oorspronkelijke inhoud, inclusief het schema.

### Bewuste capaciteitafwijking

De twee echte aansluitingen hebben elk 7,3 A ontwerpstroom. Samen verhogen zij
de belasting van 044.521 van 571,0 A naar 585,6 A, ongeveer 101,02% van de
stationcapaciteit.

De gewone toepassing gaf een diagnose met regel, reden, RD-locatie,
hersteladvies, betrokken stations en oorspronkelijke aansluitings-FID's.
De knop **Toch toepassen…** opende de echte QMessageBox.
Het script klikte eerst **Nee**: de gegevens en uitzonderingenregistratie
bleven ongewijzigd. Daarna klikte het **Ja** op dezelfde concrete afwijking.
Alleen station_capacity werd toegestaan; de routecontroles bleven actief.

De routes van N-10 en 044.521 werden aangepast. Alle **154 aansluitingen**
van die twee clusters waren via hun eigen uitvoerroute met hun station
verbonden. Ook hier waren de lengtes buiten het fysieke netwerk en van
gedeelde routes beide 0 m.

De beheerpagina meldde dat het ontwerp met een bewuste afwijking was toegepast.
Het project is daadwerkelijk naar QGZ geschreven en opnieuw geopend met
nieuwe providers en widgets. Dezelfde afwijking bleef zichtbaar, inclusief
**Regel**, **Waarom**, **Waar** en **Oplossen**. Daarna herstelde de echte
Undo-knop alle oorspronkelijke gegevens en verwijderde de bijbehorende
uitzonderingenregistratie.

### Fysiek ontbrekende verbinding

FID 1915 ligt hemelsbreed slechts ongeveer 39,04 m van N-32, maar de aansluiting
en het station liggen in verschillende fysieke netwerkcomponenten.
Zelfs met station_capacity, max_route, shared_routes en
cluster_exclaves aangevraagd bleef deze wijziging geblokkeerd.

De diagnose had code network_disconnected, FID 1915, een geldige
RD-geometrie en can_override: false. De kaartactie was beschikbaar; een
actie om de blokkade toch toe te passen was niet zichtbaar.
Er werd geen rechte hulpkabel aangemaakt en geen uitvoertabel gewijzigd.

### Bestaande routeconflicten

FID 701 heeft in het volledige fysieke netwerk wel een pad naar N-19.
Dat betekent niet dat er ook een vrij pad bestaat dat alle andere
clusterroutes respecteert. De begrensde zoekactie vond binnen 17
routevolgordes geen dergelijke oplossing. De diagnose benoemde de gedeelde
stukken:

| Betrokken clusters | Gedeelde lengte |
|---|---:|
| 044.506 en N-19 | circa 125,6 m |
| N-18 en N-19 | circa 50,4 m |
| N-19 en N-20 | circa 110,4 m |

De gebruiker kreeg de plaats en mogelijke vervolgstappen te zien.
Het voorstel bleef in de wachtrij staan en de gegevens bleven ongewijzigd.
Deze proef bewijst de kwaliteit van de blokkade en diagnose; zij bewijst
geen wiskundige onmogelijkheid van alle denkbare alternatieve routeverdelingen.

## Reproduceerbaar uitvoeren

Gebruik het bestaande volledige Den Dungen-resultaat en een nieuwe
werkdirectory buiten de oorspronkelijke resultaatmap:

~~~bash
QT_QPA_PLATFORM=offscreen \
PYTHONDONTWRITEBYTECODE=1 \
MPLBACKEND=Agg \
LS_NETONTWERP_THREADS=2 \
PYTHONPATH=/pad/naar/numerieke-dependencies:/usr/share/qgis/python/plugins \
/usr/bin/python3 -B \
  ls_netontwerp_wizard/test_cluster_editing_integration.py \
  --source /pad/naar/05_clustering/clustering_ontwerp.gpkg \
  --workdir /pad/naar/afzonderlijke-cluster-validatie
~~~

De test maakt vier afzonderlijke proefprojecten en schrijft
integration_report.json, de persistente workerlogs en schermafbeeldingen
van de echte feedbackkaart. Bestaande proefmappen worden niet overschreven.
Gebruik zo nodig --scenarios positive,capacity,blocked,route_conflict
om een gerichte selectie uit te voeren.

De lokale bewijsverzameling voor deze validatie staat onder
validation_scope/cluster_editing_review/. final_validation_report.json
verwijst naar de daadwerkelijk gebruikte native uitvoerrapporten:
de geslaagde positieve proef met exact herstel uit native_v3, en de
herhaalde drie overige proeven uit native_v4.
De opgeslagen positieve workeruitvoer is daarna opnieuw gecontroleerd met
de definitieve onafhankelijke validator. De tussentijdse stop in native_v3
kwam uit de test zelf: scalarafronding kon halve decimeterknooppunten anders
afronden dan de brongegevens. Dit is gecorrigeerd naar vectorafronding op de
netwerkprecisie; de plugincode hoefde hiervoor niet te veranderen.

De grote invoerkopieën, uitvoerprojecten en schermafbeeldingen worden niet
in de repository of de installatie-ZIP opgenomen.

## Bewijsgrenzen en aanvullende regressies

De test bedient echte Qt-widgets in de native QGIS-runtime, zonder een
zelfstandige QGIS Desktop-sessie te openen. De kaartdiagnoses zijn gecontroleerd
op geometrie, oorspronkelijke FID's en de beschikbaarheid van de kaartactie.
Een klik op een volledige Desktop-kaart is geen onderdeel van dit verslag.

Een begrensde verkenning van 24 naburige Den Dungen-verplaatsingen vond zeven
strikte successen die ook met de oude kernel slaagden, en zeventien nieuwe
routeblokkades. Daarin is geen echt voorbeeld aangetoond dat voorheen door
een behouden bronroute mislukte en nu strikt slaagt. Het specifieke herstel
door een andere routevolgorde of het vrijmaken van een buurroute wordt apart
bewezen met echte geometrieën en de echte rekenkernel in
[test_cluster_auto_rerouting.py](ls_netontwerp_wizard/test_cluster_auto_rerouting.py).
Die regressies omvatten ook gedeelde routes na expliciete toestemming,
fysiek onbereikbare punten, routelengte, capaciteit en sleuven met
rekenfactor nul.

De aanvullende native worker- en transactietests staan in
[test_cluster_editing_workers.py](ls_netontwerp_wizard/test_cluster_editing_workers.py).
Ze dekken onder andere doorgegeven diagnostiek, gewijzigde voorstellen,
gefilterde resultaatlagen, atomaire toepassing, heropenen en Undo.
De gedeelde feedbackkaart wordt apart gecontroleerd in
[test_cluster_editing_feedback.py](ls_netontwerp_wizard/test_cluster_editing_feedback.py).
