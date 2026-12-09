# Praktijkvalidatie v1.33.14 — herhaald gebruik en clustering

Getest op **9 december 2026**, tegen v1.33.13, commit
`4d89bd8ad5b31f8c061aec6a8dc518e25611a51f`. De volledige meetgegevens,
controle-uitkomsten en SHA-256-hashes staan in [USABILITY_1_33_14.json](USABILITY_1_33_14.json).

## Resultaat

De native integratieproeven zijn geslaagd. De volledige clusteringfase op de
Den Dungen-invoer duurde **185,90 s** op de vorige versie
en **101,82 / 85,98 s** op deze
versie. Het gemiddelde van de twee nieuwe runs is **93,90 s**: in deze
omgeving **49,5% minder tijd**. Alle 15 uitvoer-featuretabellen
en alle pixels van de 600dpi-overzichtskaart zijn exact gelijk gebleven.

Er zijn daarnaast tien identieke planopslagen, een echte geometriewijziging,
drie ontwerpstroomberekeningen met een aangepaste tabel en vier verschillende
handmatige bewerkingsgevallen uitgevoerd. Dezelfde geldige verhuizing is nog
drie keer toegepast en ongedaan gemaakt in één open project.

De plugin is ook uit een uitgepakt releasepakket geladen in native PyQGIS/Qt.
Een aanvullende volledige QGIS Desktop-start wordt door de testomgeving
geblokkeerd; de beperking en de onafhankelijke diagnose staan onderaan.

## Omgeving en afbakening

De proeven gebruikten echte **QGIS 3.40.6-Bratislava**, Python 3.13.5,
GeoPackage/OGR-providers, processingalgoritmen en Qt-widgets op Linux.
Qt draaide met `QT_QPA_PLATFORM=offscreen`; het rekenbudget was vier threads.
De dataset bevat **2.763 aansluitingen**, **63 stations** en **26.206,2 A**.
De reeds voorbereide BAG-woningtypen, sleuven, scopepolygoon en afzonderlijke
buurtgebiedlaag zijn uit de bestaande Den Dungen-resultaatset gekopieerd.

Elke volledige clustering draaide in een nieuw proces en een nieuwe uitvoermap.
Het originele QGZ is nooit geopend. Voor en na iedere volledige of nieuwe
herhaalproef zijn alle **70 originele resultaatbestanden** gehasht; ze bleven
ongewijzigd. De vier bestaande bewerkingsscenario's controleerden bovendien
de oorspronkelijke resultaatbestanden in de clusteringmap. Alle geteste
productcode bleef tijdens de runs gelijk; de twee eindmetingen komen exact
overeen met de vastgelegde hashes van alle 77 product-Pythonbestanden.

## Eerlijke tijdvergelijking

De tijdmeting start bij `WorkflowRunner.cluster` met dezelfde voorbereide
invoer. Normale optimalisatie, controles, layouts en QGZ/PDF/PNG-export vallen
erin. XML/Excel-import, eerdere ontwerpstroomvoorbereiding, live BAG-download
en de onafhankelijke controles na afloop vallen erbuiten. Beide versies
gebruiken dezelfde lichte functietimers. De drie eindmetingen zijn na elkaar
gedraaid zonder andere zware lokale tests.

| Run | Complete clusteringfase | Kandidaatzoeker binnen die run | OSM-ondergrond |
|---|---:|---:|---:|
| v1.33.13, warme baseline | 185,90 s | 130,47 s | 0,772 s |
| v1.33.14, eerste eindrun | 101,82 s | 40,95 s | 0,716 s |
| v1.33.14, onafhankelijke herhaling | 85,98 s | 35,21 s | 0,684 s |

De onderdelen zijn onderdeel van de totale clusteringtijd. Er is één warme
baseline en er zijn twee kandidaatmetingen; de spreiding blijft zichtbaar.
Dit is een waarneming op deze gegevens en omgeving, geen algemene
prestatiegarantie of statistisch significant experiment.

Bij iedere eindmeting stonden exact **324 geldige OSM-tegels** klaar, met dezelfde
inhoud vóór en na de run. De cache-signatuur is:

`dd9cd16059edbe846a7af23d319a737c518bba4558d1b4d28be0b6f744d7d785`

De eerste diagnostische run duurde **505,25 s** en begon
met een lege cache. Die run diende voor opwarming, profilering en het vastleggen
van de echte solverinvoer. Hij is volledig uitgesloten van de snelheidsclaim.
De cache werd daarna van 320 naar 324 geldige tegels aangevuld vóór de eindmetingen.

### Afzonderlijke rekenproef

De vastgelegde echte solverinvoer is ook in afzonderlijke processen uitgevoerd,
zonder profiler en zonder gelijktijdige zware berekeningen. De oude solver
duurde **127,73 s**, de nieuwe **36,44 s**
bij hetzelfde threadbudget: **71,5% minder rekentijd**.

Compacte kandidaatmatrices worden nu met één kandidaatwerker afgehandeld;
grotere matrices houden de bestaande parallelle mogelijkheid. Dit voorkomt
onnodige threadwisselingen bij veel korte bewerkingen. De toedelingen en
afstanden van alle 2.763 aansluitingen, het eigenaarschap van 49.084 netknopen,
de 32 gekozen nieuwe kandidaten en de resterende kandidaten zijn exact gelijk.
Nieuwe regressies controleren ook ties, nulbelasting, capaciteit, onmogelijke
gevallen, routegrenzen, grote matrices en oplopende kandidaatvoortgang.

## Uitvoer en netwerk onafhankelijk gecontroleerd

Beide nieuwe volledige runs hebben exact dezelfde schema's, FID's, alle
attribuutwaarden en geometriebytes in **alle 15 featuretabellen** als hun
referentie. De eerste is vergeleken met v1.33.13; de herhaling met de eerste
nieuwe run. Dat omvat ook originele kabels, genode sleuven, stationomtrekken,
flatkasten en de scopepolygoon.

De kaarten hebben **8.823 × 6.583 pixels**, met 600dpi-metadata
(599,9988 dpi na de PNG-eenheidsomrekening). Alle gedecodeerde RGBA-pixels
zijn gelijk. Hun pixelhash is:

`42070aa1b7b3993b5810e73cd32d9a1efa1e5534f8da319793b3cb59857301a0`

De QGZ-projecten zijn werkelijk heropend; alle vectorlagen zijn geldig en
beide layouts, **Scope** en **Clustering overzicht**, zijn aanwezig.
QGZ, GeoPackage, PDF en PNG zijn geproduceerd. De onafhankelijke netwerkcontrole
bouwt verbindingen opnieuw op uit de opgeslagen lijnvertices en controleert
stationankers en oorspronkelijke snapafstanden:

| Controle | Resultaat in alle drie eindruns |
|---|---:|
| Aansluitingen en unieke bronidentificaties | 2.763 behouden |
| Totale ontwerpstroom | 26.206,2 A behouden |
| Stations | 63 |
| Grootste stationsbenutting | 99,774% |
| Langste route, grens 850 m | 783,2503 m |
| Onbereikbare aansluitingen | 0 |
| Gedeelde uitvoerroute tussen clusters | 0 m |
| Uitvoerroute buiten het fysieke netwerk | 0 m |

## Herhaald opslaan en gewijzigde invoer

### Scope/plangebied zonder extra bestanden bij elke klik

Met echte gekopieerde aansluitingen en de scopepolygoon is tien keer dezelfde
instelling opgeslagen via `save_options`:

| Waarneming na tien opslagen | v1.33.13 | v1.33.14 |
|---|---:|---:|
| Verschillende snapshotpaden | 10 | 1 |
| Nieuw aangemaakte plangebied-GPKG's | 10 | 1 |
| Extra projectlagen | 10 | 1 |

Het project is opgeslagen en heropend. Daarna is de geometrie in de lokale
bronkopie **2 m** verschoven, met hetzelfde FID en hetzelfde featureaantal.
Dat levert een nieuwe snapshot met de gewijzigde geometrie op; de eerdere
snapshot houdt zijn oorspronkelijke geometrie. Dit is bewijs voor minder
duplicaten en betrouwbare verversing, zonder claim over sneller opslaan.
Aanvullende native regressies behandelen gewijzigde selectie, CRS, attributen,
open bewerkingen, gewijzigde schijfbestanden en onbruikbare stroomwaarden.

### Ontwerpstroom: gewijzigde tabel meteen verwerkt

Dezelfde echte processingalgoritme-instantie berekende alle 2.763 aansluitingen
drie keer. In de tweede berekening veranderde alleen de Kader 2.0-tabelwaarde
voor type `1 / vrijstaand / trafo` van **9,5 A naar 10,5 A**; daarna is die
waarde teruggezet.

| Berekening | Tabelwaarde | Totale stroom |
|---|---:|---:|
| Oorspronkelijke instellingen | 9,5 A | 26.206,2 A |
| Gewijzigde instelling | 10,5 A | 26.223,2 A |
| Instelling teruggezet | 9,5 A | 26.206,2 A |

Precies **17 aansluitingen** reageren op de wijziging. Na terugzetten zijn
alle uitvoerfeatures, velden en geometrieën exact gelijk aan de eerste run.
Alle **8.289** geproduceerde stroomwaarden zijn aanvullend op eindigheid en
positieve waarden gecontroleerd. De afzonderlijke berekeningen duurden
1,21, 1,09
en 1,01 s. De ontwerpstroomberekening
zelf is in v1.33.14 niet gewijzigd; dit is een consistentie- en verversingsproef.

Een eerste diagnostische variant wisselde naar Kader 3.0. Daarbij bleek de
testaanname dat iedere stroom positief zou blijven te streng: zes originele
records hebben ontbrekende of onbekende doorlaatwaarden. Het definitieve
scenario wijzigt daarom één concrete Kader 2.0-tabelwaarde. Het afgebroken
testrapport is bewaard en staat apart in de JSON, buiten de geslaagde eindproeven.

## Echte handmatige bewerkingen, herstel en heropenen

Deze proeven gebruiken de echte Qt-knoppen, workerprocessen, GeoPackages en
een eigen QGZ met uitsluitend paden naar lokale kopieën. Ze zijn functionele
controles; de geregistreerde tijden vormen geen oude/nieuwe snelheidsvergelijking.

| Scenario | Waargenomen gedrag |
|---|---|
| FID 1228, N-20 → N-23 | Automatische routeaanpassing staat aan; alleen de bedoelde aansluiting verhuist. Beide betrokken routes worden bijgewerkt, zonder uitzondering. Undo herstelt alle featuregegevens. |
| FID's 778 en 463, N-10 → 044.521 | Eerst blokkade door 585,6 A bij 579,710145 A capaciteit. De echte bevestiging met Nee laat alles intact. Ja staat uitsluitend de capaciteitafwijking toe. |
| Capaciteitafwijking na heropenen | Het QGZ is gesloten en met nieuwe providers/widgets heropend. De opgeslagen afwijking blijft zichtbaar; Undo herstelt de gegevens en verwijdert de afwijkingenregistratie. |
| FID 1915, N-30 → N-32 | Fysiek ontbrekende verbinding blijft geblokkeerd, ook wanneer alle vier uitzonderingen worden gevraagd. De kaartactie is beschikbaar; een override voor deze blokkade ontbreekt. |
| FID 701, N-20 → N-19 | Het resterende sleufconflict geeft regel, reden, locatie en hersteladvies. Het voorstel blijft in de wachtrij en het ontwerp blijft ongewijzigd. |

Bij de gewone verhuizing zijn alle **197 aansluitingen** van de twee gewijzigde
clusters via hun eigen route verbonden. Bij de bewust toegestane capaciteitafwijking
zijn dat **154 aansluitingen**. Er zijn geen fictieve rechte kabels, geen route
buiten het fysieke netwerk en geen onbedoeld gedeelde routes toegevoegd.
De vastgelegde capaciteits- en ontbrekende-routefeedback is ook visueel bekeken:
de uitleg en toepasselijke kaart-/overrideknoppen zijn leesbaar en volledig zichtbaar.

Daarna is FID 1228 nog **drie keer achter elkaar verplaatst en ongedaan gemaakt
in hetzelfde open project**. Iedere cyclus behoudt 2.763 aansluitingen, 63 stations,
de ontwerpstromen en niet-betrokken gegevens; iedere keer zijn dezelfde 197
aansluitingen verbonden. Alle undo-controles vergelijken schema, FID's, alle
attributen en genormaliseerde geometrieën van iedere featuretabel. Dit is
semantisch exact herstel; de interne SQLite-bestandsindeling hoeft daarbij
niet dezelfde bytes te hebben.

## Duidelijkheid en bediening

Een aparte native fixture met zes aansluitingen en een oudere voorbereidingsbron
met `GebiedLabel` heeft tien echte selectiewissels doorlopen. De voorbereidingsbron
werd op de baseline **30 keer** volledig gelezen; op de nieuwe versie **0 keer**.
Dit is een waargenomen provider-calltelling in deze combinatie van lagen,
geen tijdmeting. In voorbereidingsmodus worden gewijzigde labels en dekking
nog wel opnieuw ingelezen.

De nieuwe Qt-regressies bevestigen verder:

- Een selectie die al volledig bij het doelstation hoort meldt **Geen verplaatsing nodig**, met een vervolgstap.
- Een gemengde selectie toont de aantallen die werkelijk verplaatsen en die al bij het doel horen.
- Echte QTimer-reentry start de hoofdworkflow slechts eenmaal; de dashboardtimer kan de bediening tijdens de bewerking niet opnieuw vrijgeven.
- X, Escape en Home laten de geteste actieve workflow/editor zichtbaar. Annuleren blijft beschikbaar vóór opslaan; tijdens opslaan wordt op afronding gewacht.
- Een fout tijdens setup, annuleren of herstel-finalisatie geeft de workflowguard vrij, hervat de timer en herstelt de oorspronkelijke beschikbaarheid van controls.

Alle zeven geregistreerde UI-tests zijn groen: `test_cluster_editor_interaction`,
`test_workflow_interaction_guard`, `test_guided_cluster_editing`,
`test_cluster_editor_progress`, `test_cluster_editing_feedback`,
`test_workflow_regressions` (6 tests) en `test_preparation_feedback` (10 tests).
De JSON bewaart loghashes en waargenomen succesregels.

## Kaartcache en overige regressies

De kaartloader valideert gedownloade pixels vóór het atomair bewaren, herstelt
beschadigde cachetegels en verwerkt maximaal twee keer het aantal tegelwerkers
als wachtende taken. Afgeronde afbeeldingen worden verwerkt en gesloten voordat
nieuwe taken worden ingepland. De tegels bezetten elk een afzonderlijk vak in
het mozaïek; hun voltooiingsvolgorde verandert de pixels niet.

De vijf offline OSM-regressies zijn opnieuw groen na de begrensde-wachtrijwijziging:
geldige cachepixels, herstel, ongeldige/afgebroken download, niet-beschrijfbare
cache en bruikbare buurtegels bij een offline fout. De volledige 600dpi-vergelijking
hierboven bevestigt ook de echte Den Dungen-kaart. Er wordt geen gemeten
RAM-reductie geclaimd.

Daarnaast zijn de zeven snapshotregressies, bestaande clusteringopties,
drie kaart-renderregressies, drie kandidaatplanningsregressies en acht
afstandscacheregressies geslaagd. Voor de door root uitgevoerde suites is
de tooluitvoer het bewijs; er wordt geen afzonderlijk niet-bestaand logbestand vermeld.

## Releasepakket en Desktop-beperking

De prepublicatie-ZIP is uitgepakt en geladen in native PyQGIS/Qt met een
interface-stub. Alle zes provideralgoritmen registreerden, het dashboard opende,
de actuele ontwerpstroom- en clusteringmodule/engine werden vanuit het uitgepakte
pakket geladen, en de provider werd bij unload weer verwijderd.

Een aanvullende start van de echte QGIS Desktop-app is **niet geslaagd in deze
omgeving**. Ook `qgis.bin --noplugins` met een nieuw profiel en een minimaal
script zonder pluginimport crasht vóór zijn eerste checkpoint (exitcode 134,
signal 11). Een virtueel Xorg-scherm kan geen lokale of UNIX-sockets openen.
Daarom wordt dit als omgevingsblokkade geregistreerd en niet als geslaagde
Desktop-test. De geslaagde native integraties en packagebootstrap staan er
afzonderlijk naast. Een Windows- of Citrix-installatie is hier niet getest.

## Reproduceren

De bestaande `test_performance_integration.py` voert de volledige clustering uit
met optionele exacte feature- en PNG-vergelijking. De nieuwe
`test_usability_integration.py` biedt de drie opt-in scenario's `plans`,
`currents` en `edits`. `test_cluster_editing_integration.py` voert de vier
Den Dungen-bewerkingsgevallen uit.

Gebruik native QGIS-Python, dezelfde prepared-state JSON en telkens een nieuwe
uitvoermap buiten de bronmap. De gebruikte omgeving is `QT_QPA_PLATFORM=offscreen`,
`MPLBACKEND=Agg`, `PYTHONDONTWRITEBYTECODE=1`, `LS_NETONTWERP_THREADS=4`,
`PROJ_DATA=/usr/share/proj`, met de QGIS-processingplugins en de lokale
Python-afhankelijkheden op `PYTHONPATH`.

```bash
python3 ls_netontwerp_wizard/test_usability_integration.py \
  --plugin-root "$PLUGIN_ROOT" --source-state "$SOURCE_STATE" \
  --output "$NEW_PLAN_RUN" --scenario plans --rounds 10 --expect-plan-reuse

python3 ls_netontwerp_wizard/test_usability_integration.py \
  --plugin-root "$PLUGIN_ROOT" --source-state "$SOURCE_STATE" \
  --output "$NEW_CURRENT_RUN" --scenario currents

python3 ls_netontwerp_wizard/test_usability_integration.py \
  --plugin-root "$PLUGIN_ROOT" --source-state "$SOURCE_STATE" \
  --output "$NEW_EDIT_RUN" --scenario edits --rounds 3

python3 ls_netontwerp_wizard/test_performance_integration.py \
  --plugin-root "$PLUGIN_ROOT" --source-state "$SOURCE_STATE" \
  --output "$NEW_FULL_RUN" --observe-functions \
  --compare-output "$REFERENCE_GPKG" --compare-map "$REFERENCE_PNG"
```

Voor een eigen snelheidsvergelijking moet de OSM-cache vooraf compleet zijn en
voor/na beide versies dezelfde inhoudshash houden. De JSON bevat de exacte
invoerhashes, functionele uitkomsten en de vastgelegde productcodehashes van
deze validatie.
