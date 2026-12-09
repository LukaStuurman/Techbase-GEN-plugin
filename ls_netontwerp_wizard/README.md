# LS Netontwerp Wizard 1.33.12

Deze versie maakt het verplaatsen van aansluitingen eenvoudiger: het gebruik
van sleuven en de kabelroutes worden standaard automatisch aangepast. De editor
toont een regelblokkade met oorzaak, locatie en herstelactie. Een bewust
toegestane afwijking blijft bij het project zichtbaar. De Scope en nieuwe
sleuven kunnen al vóór clustering worden voorbereid.

Zie [de releasebeschrijving](RELEASE_NOTES.md) voor de wijzigingen en validatie.
Installeer `ls_netontwerp_wizard-1.33.12.zip` via **Plugins beheren en installeren →
Installeren vanuit ZIP** en herstart QGIS.

## Aansluitingen makkelijker overzetten

1. Selecteer aansluitingen met de lasso of kies een hele cluster.
2. Zoek of klik het doelstation. Het overzicht toont meteen de verwachte belasting.
3. Laat **Sleuven en routes automatisch aanpassen** aanstaan en pas de wijziging toe.

De plugin verdeelt de bron- en doelroutes opnieuw over de aanwezige sleuven.
Als die elkaar blokkeren, probeert hij andere routevolgordes en kan hij de route
van een blokkerende buurcluster meenemen. Aansluitingen van zo'n buurcluster
blijven bij hun eigen station. Er worden geen nieuwe fysieke sleuven verzonnen.

Een mislukte wijziging toont **Regel**, **Waarom**, **Waar** en **Oplossen**.
**Toon probleem op kaart** zoomt naar de betrokken plek en markeert deze, terwijl
je aansluitingen- en doelstationselectie behouden blijven. Je kunt je selectie,
doelstation of sleuven aanpassen en opnieuw proberen. Een te hoge verwachte
stationsbelasting heeft de actie **Controleer wijziging**, zodat de volledige
regeluitleg bereikbaar blijft.

**Toch toepassen…** toont welke regelafwijkingen je bewust accepteert. Alleen die
regels worden voor dit ongewijzigde voorstel toegestaan. Capaciteit, maximale
route, gedeelde sleufroute en losse delen van een clustergebied zijn afzonderlijke
keuzes; andere controles blijven werken. Afwijkingen worden als zodanig gemeld
en bij het project bewaard. Een later voorstel toont eerdere afwijkingen als
historische melding. Bij een fysiek onderbroken netwerk is deze knop niet
beschikbaar: herstel dan de echte sleuven via **5. Sleuven/routes openen** of
kies een bereikbaar station.

Dezelfde optie en regeluitleg zijn beschikbaar in de visuele editor, de klassieke
correctiepagina en bij **Clustering aanpassen/stationsbeheer**. Die beheerpagina
kan meerdere wijzigingen gezamenlijk controleren en toepassen. Een voorstel met
uitzonderingen blijft herkenbaar als nog niet toegepast. **Ongedaan maken**
herstelt de lagen, stationskeuzes en eerdere regeluitleg, ook na heropenen.

Voor gezamenlijk opslaan gebruikt de correctie de vier ongefilterde resultaatlagen
uit hetzelfde `clustering_ontwerp.gpkg`. Open het berekende clusteringproject
opnieuw als losse lagen zijn gekozen; verwijder actieve filters op de
berekeningslagen voordat je een correctie uitvoert. De apart getoonde Scope en
het buitenstationsfilter voor die presentatie kunnen behouden blijven.

Zie [de codecontrole](../CLUSTER_EDITING_1_33_12.md) en
[de echte Den Dungen-proef](../DEN_DUNGEN_CLUSTER_EDITING_VALIDATION.md).

## Scope-layout en sleuven voorbereiden

De Scope-layout heeft vóór en na clustering dezelfde basisopmaak. Na de
ontwerpstroomberekening open je **2e. Scope-layout aanpassen**. Kies **Layout
bewerken…** voor de QGIS-layouteditor. De aangepaste opmaak wordt opgeslagen bij
sluiten en opnieuw vastgelegd vóór clustering; eigen teksten, extra items,
kaartuitsnede, schaal en rotatie worden in het resultaat overgenomen.

Op de scopepagina kun je **Alle stations buiten de scope verbergen** aan- en
uitzetten. Het filter gebruikt de echte scopepolygoon, houdt stations op de
grens zichtbaar en werkt ook het stationsoverzicht bij. De bronstations en
berekeningsinvoer blijven behouden.

Kies een apart **Buurtgebied** bij de oorspronkelijke invoer of later met
**Laag inladen…** / een bestaande QGIS-vlaklaag op de scopepagina. Een GeoPackage
met meerdere vlaklagen laat je de gewenste laag kiezen. De buurtgrens wordt
blauw gestreept getoond, naast de doorgetrokken paarse scopegrens. Dit gebied
verandert de rekenbegrenzing niet. Kies **Geen buurtgebied** om het weer weg te halen.

**Sleuvenlaag voorbereiden** maakt in het werkproject een bewerkbare GeoPackage-laag
**Nieuwe sleuven**. Dezelfde functie staat in **5. Sleuven/routes openen** als
**Sleuvenlaag maken**. Nieuwe sleuven tekenen, verplaatsen en verwijderen kan al
vóór clustering; open bewerkingen worden vóór de berekening opgeslagen. De
aanvullende lijnen worden aan het kabelnet toegevoegd, terwijl de originele
kabelobjecten en hun gegevens behouden blijven. Bestaande clusterroutes verversen
is beschikbaar zodra er een clusteringresultaat is.

De volledige controle met de bijgeleverde Den Dungen-bestanden staat in
[de integratietestverantwoording](../DEN_DUNGEN_SCOPE_INTEGRATION.md).

### Nieuwbouw-VBO en huishoudelijk tot en met 3x40 A

Via **1.3 Nieuwbouw** toegevoegde BAG-verblijfsobjecten bewaren expliciet
`Nieuwbouw=1`. Laagbouw met woonfunctie krijgt de aanduiding
`OntwerpstroomType=Type 3: Laagbouw huishoudens vanaf bouwjaar 2022 met een individuele warmtepomp en tapwaterbuffer`.
Bij een berekening uit woningtype (ook in Nulwaarden herstellen, een algemene
ontwerpstroomherberekening of na het aanpassen van het pandwoningtype) worden
de **2022+ tabellen** gebruikt, ook als het oorspronkelijke BAG-pand een ouder
of onbekend bouwjaar heeft. `Gevonden_Bouwjaar` blijft het echte pandjaar;
handmatig opgegeven stroomwaarden en bestaande pandwaarden worden niet overschreven
bij de oorspronkelijke import. Appartementen blijven hun appartementregels volgen.

Aansluitingen met gebruiksdoel `Huishoudelijk` / `woonfunctie` / `woonhuis`
blijven **tot en met 3x40 A** huishoudelijk, onafhankelijk van gascategorie,
voor zowel verbruik als opwek en zowel trafo als kabel. Een aansluiting
**boven 3x40 A** behoudt de bestaande ampère-/zakelijke regels en gasadvies.

# LS Netontwerp Wizard voor QGIS

Versie 1.23.0 versnelt de autoclustering met behoud van de bestaande rekenregels.
Bij het balanceren van de belasting worden alleen de aansluitingen opnieuw
beoordeeld waarvan het station minder aantrekkelijk is geworden. Een algemene
verschuiving van de gewichten en het einde van de iteratiegrens behouden de
oorspronkelijke berekeningsvolgorde, inclusief gelijke afstanden en afronding.
Voor geschikte stationslocaties gebruikt de tool een ruimtelijke index van
de kabeldelen in plaats van elke netwerkknoop tegen de volledige kabelgeometrie
te toetsen. Op de exacte afstandsgrenzen blijft de oude geometrietoets actief.
De luscontrole in de exclusieve routeopbouw telt de knopen eenmaal per cluster.
De capaciteit, maximale kabellengte, woning-/flatkoppeling, kandidaatkeuzes en
kabelverbondenheid worden hiermee niet versoepeld. Vergelijking met versie
1.22 op de Zeelst-rekengegevens geeft dezelfde stationskeuzes, toedelingen,
routeafstanden en routegeometrieën. Winst verschilt per project en rekenstap.

Versie 1.22.0 herstelt de klikfout bij **Clustercorrectie** en de visuele editor
(`takes 1 positional argument but 2 were given`). Herstelde projecten met een
virtueel volgnummer kunnen hun nummering bij correcties nu ook opslaan.
De lange lijst **Clustergebieden** is uit de printlegenda verwijderd;
het stationsoverzicht blijft beschikbaar.

Elk nieuw clusteringproject krijgt ook de printlayout **Scope**, gebaseerd op
dezelfde A3-indeling, kaartuitsnede, RD-randen en achtergrond. Deze toont het
plangebied en de aansluitingen per bestaand voedend station, met een kleursleutel,
aantallen en ontwerpstroom per station. De bestaande stations krijgen dezelfde
kleuren als hun aansluitingen. De Scope-lagen zijn een blijvende, alleen-lezen
kopie van de huidige stationskoppelingen; latere clustercorrecties veranderen
deze bestaande situatie niet. Ontbrekende koppelingen verschijnen grijs als
**Geen station gekoppeld**. De Scope-layout gebruikt de oorspronkelijke kolom
`Station`, onafhankelijk van `Cluster` en de handmatige indeling `GebiedLabel`.
Stationskleuren uit de koppelstap worden overgenomen als deze beschikbaar zijn.
Bij **Berekend project herstellen** wordt de Scope-layout ook toegevoegd.

Versie 1.21.0 opent bij **3a. Automatische clustering maken** eerst een instellingenvenster.
Kies de **ontwerpstroomkolom (A)**, het **plangebied**, de **maximale kabelroute**,
**knooptolerantie**, **nieuw stationvermogen** en **voorkeursbenutting**.
Je kunt het aantal nieuwe stations automatisch laten bepalen of zelf invullen.
De gekozen kolom wordt daadwerkelijk gebruikt; de wizard forceert niet langer
`Hoogste Trafo`. Instellingen uit Advanced die na stap 1 zijn aangepast, worden
in het venster meegenomen. Bestaande trafocapaciteiten blijven instelbaar bij 2c.
Kabelroute en capaciteit zijn harde grenzen; voorkeursbenutting is een voorkeur.

Ook na stap 1 kun je een plangebied kiezen uit de QGIS-lagen of met
**Plangebied uit bestand toevoegen** laden. Optioneel gebruik je alleen geselecteerde
vlakken. Bij opslaan wordt een blijvende GeoPackage-kopie in RD gemaakt en gekoppeld
aan de workflow. Met **Alleen aansluitingen en netwerk binnen het plangebied clusteren**
begrens je de invoer. Kies **Geen plangebied** om de koppeling te verwijderen.
Instellingen en plangebied blijven bij heropenen en een volgende clusterronde behouden.
De flatkast-/BAG-koppeling van appartementen kan afzonderlijk worden in- of uitgeschakeld.

De fout **projectproces eindigde met code 1** aan het eind van Zeelst is eveneens
hersteld. QGIS 4.2 kon tijdens de opbouw van de stationsoverzichttabel in de printlayout
crashen. Het overzicht gebruikt nu een dynamische HTML-labeltabel met dezelfde actuele
stationsvelden en clusterkleuren. Oudere berekende bestanden zonder `Volgnummer` krijgen
een virtuele volgnummerkolom in het project; de GeoPackage hoeft daarvoor niet te veranderen.
Met **Berekend project herstellen** kun je het project en de printlayout opnieuw maken
uit de bestaande clusterresultaten, zonder de clustering opnieuw te berekenen.
Procesuitvoer en eventuele native fouten worden naast de resultaten opgeslagen als
`qgis_project_creation.log` en `qgis_project_worker.log`.

De gemelde Zeelst-fout bij een inpandige flatkastverbinding is hersteld. De koppeling
aan een BAG-pand accepteert 35 cm geometrische afwijking; de inpandige route gebruikte
ten onrechte maar 5 cm. Beide stappen gebruiken nu dezelfde 35 cm. Bij de onderzochte
Zeelst-aansluiting waren de afwijkingen ongeveer 20 en 30 cm. Alle 1.773 appartement-
sleuven uit deze dataset konden na de correctie worden opgebouwd. Route- en
capaciteitscontroles blijven van toepassing op de clustering.

`test_clustering_options.py` controleert de latere plangebiedkoppeling, selectie,
CRS, herstelde opgeslagen instellingen, wijzigingen na stap 1, daadwerkelijke
Processing-parameters, opnieuw clusteren en routes bij BAG-grenzen en binnenhoven.
`test_project_recovery.py` controleert drie onafhankelijke projectprocessen,
geldige QGZ/QPT-bestanden en actuele waarden in het stationsoverzicht na wijzigen.
Installeer `ls_netontwerp_wizard-1.21.0.zip` en herstart QGIS.

Versie 1.20.0 maakt de controle op bestaande nieuwbouw optioneel. Het vinkje
**Bestaande BAG-objecten en adressen overslaan** staat standaard uit; geselecteerde
verblijfsobjecten worden ook toegevoegd wanneer BAG-ID of adres al aanwezig is.
Met het vinkje aan wordt gecontroleerd op BAG-ID en volledig adres, inclusief
huisletter en toevoeging. Objecten zonder BAG-ID worden altijd overgeslagen.
Na toevoegen worden alleen de werkelijk nieuwe aansluitingen geselecteerd.

Bij **1.3. Nieuwbouw** staan **BAG-serververbinding** en **BAG downloaden (kaartuitsnede)**
naast elkaar. Download gebruikt de huidige uitsnede van de QGIS-kaart op het moment
van klikken, met omzetting van het project-CRS naar de BAG-opvraag. Alle vervolgpagina's
worden op de achtergrond opgehaald en opgeslagen als lokale GeoJSON-laag naast het
project. Bij een onopgeslagen project of te lang projectpad wordt de lokale map
`%LOCALAPPDATA%/TechBase/BAG` gebruikt. De laag heeft daarna geen serververbinding
nodig en blijft in het opgeslagen project beschikbaar. De knop wordt tijdens het
downloaden **BAG-download stoppen**. Bij een fout of stop wordt geen onvolledige laag
toegevoegd; bij projectwissel wordt geen laag in het nieuwe project geplaatst.

Adressen, gebruiksdoel, woningtype en ontwerpstroom gebruiken voor de gedownloade
laag dezelfde nieuwbouwverwerking als voor de serverlaag. Meerdere gebruiksdoelen
blijven behouden bij het toevoegen aan de aansluitingenlaag.
`test_newbouw_download.py` controleert de optionele bestaande-objectcontrole,
alle API-pagina's, stoppen/fouten, kaart-CRS, lokale opslag, heropenen en de twee knoppen.

Installeer `ls_netontwerp_wizard-1.20.0.zip` en herstart QGIS.

Versie 1.19.1 herstelt het starten van LOVION bij lange projectpaden.
De werkbestanden staan nu in de korte lokale map `%LOCALAPPDATA%/TechBase/LOVION`,
zodat Windows PowerShell geen te lange paden uit project- of OneDrive-mappen krijgt.
Stationsstatussen en koppelingen blijven in het QGIS-project bewaard.
De tekst op de startknop en de status voor geplande stations is eveneens hersteld.

Versie 1.19.0 integreert de LOVION Aansluiting Extractor in **1.2. Stationskoppeling**.

1. Kies de ontwerpstroomlaag, stationslaag en kolom met het stationsnummer.
2. Voeg geselecteerde stations toe, of kies een plangebied en gebruik **Stations in plangebied toevoegen**.
   Dit selecteert stations met een echte geometrische intersectie, ook als de lagen verschillende CRS'en hebben.
   Een selectie in het plangebied heeft voorrang; zonder selectie worden alle vlakken uit die laag gebruikt.
3. Voeg desgewenst stationsnummers handmatig toe, met komma's, puntkomma's of nieuwe regels.
4. Open in LOVION/Citrix de lijst **LS stroomtransformatorgroep** met alleen de eerste rij geselecteerd.
   Zet LOVION volledig zichtbaar op het linker scherm en kies **LOVION starten (resterende stations)**.
   De plugin minimaliseert en geeft vijf seconden voorbereidingstijd. Gebruik tijdens de verwerking
   geen muis of toetsenbord; zelf de muis bewegen stopt de automatisering.
5. Na afloop koppelt de plugin geverifieerde aansluitingen via **Master Asset ID → Station**.
   Ieder station krijgt een eigen, in het project bewaarde kleur met legenda in de lagenlijst.

De stationslijst bewaart statussen en resultaten in het QGIS-project. Nieuwe rondes verwerken alleen
nieuwe, onvolledige of opnieuw klaargezette stations. Met **Selectie opnieuw klaarzetten** kun je
eerder voltooide stations opnieuw verwerken. Meerdere trafo's per station worden samengevoegd;
geplande trafo's worden afzonderlijk vermeld en niet geïmporteerd. Een onvolledig station wordt
niet gekoppeld; volledig geverifieerde stations uit dezelfde afgebroken ronde blijven behouden.
Ambigue LOVION-kaartresultaten krijgen de status **Handmatige controle nodig**; gebruik zo nodig
de bestaande CSV-koppeling en handmatige stationswijziging onderaan het scherm.

**Selectie verwijderen** en **Alles resetten** herstellen eerdere stationswaarden van aansluitingen
die deze sessie heeft gewijzigd. Latere handmatige wijzigingen blijven behouden bij verwijderen,
resetten en rondes voor andere stations. Een expliciete nieuwe verwerking van datzelfde station
kan die handmatige waarde opnieuw koppelen. **Stoppen** vraagt een gecontroleerde stop aan en laat
de actuele actie afsluiten. Bij een projectwissel wordt de verwerking gestopt en het resultaat niet
op een ander project toegepast. Rapporten, CSV's en logbestanden blijven bewaard in
`%LOCALAPPDATA%/TechBase/LOVION`, ook bij een opgeslagen project.

De extractor draait met de ingebouwde Windows PowerShell; een losse workbench is niet nodig.
De bestaande Windows/Citrix/OCR-schermvoorwaarden van LAE v1.4.0 blijven gelden.
De ingebouwde bron is gebaseerd op commit `21dab024b1b54194220c22211e5700ae8588ca5b`.
Vanaf 1.33.11 vervangt een korte invoerpauze de OCR-controle op het zojuist
ingetypte stationsnummer. De macro gaat daarna door naar de query; de overige
resultaat- en exportcontroles blijven actief. De lokale wijziging en bronhash
staan in `assets/lovion/UPSTREAM.md`. `test_lovion_integration.py` controleert selectie, vervolgrondes,
meerdere trafo's, fouten, stoppen, kleuren, herstel en QGZ/GeoPackage-opslag via een gecontroleerde
testbron zonder echte muis-, toetsenbord-, klembord- of OCR-acties.

Installeer `ls_netontwerp_wizard-1.19.1.zip` en herstart QGIS.

Versie 1.18.0 plaatst bij **1. Invoer & ontwerpstroom** drie knoppen:
**1.1. Ontwerpstroom maken**, **1.2. Stationskoppeling** en **1.3. Nieuwbouw**.
Stationskoppeling en nieuwbouw openen ieder hun eigen scherm.

Na het koppelen van de stations-CSV via Master Asset ID krijgen aansluitingen
een willekeurige kleur per station. De kleuren worden in het project bewaard
en blijven bij opnieuw koppelen en stationswisselingen gelijk voor bestaande
stations. Nieuwe stations krijgen een nieuwe kleur; aansluitingen zonder
stationsnummer zijn grijs. Ook nieuwe BAG-objecten gebruiken deze stationkleuren.
De stroomlabels blijven zichtbaar en de stationsymbolen staan uitgeklapt in
de lagenlijst.

De normale lagenlijst bepaalt nu de tekenvolgorde in het werkproject en het
clusteringproject, met OpenStreetMap onderaan. Handmatig toegevoegde lagen
kunnen daardoor normaal boven de achtergrond worden getekend. Het vernieuwen
van de controleweergave schakelt eigen lagen niet uit. Oudere gemaakte
projecten worden bij openen met de plugin op deze laagweergave bijgewerkt.
Ook het vereenvoudigen van gebieden behoudt de normale laagvolgorde.

Installeer `ls_netontwerp_wizard-1.18.0.zip` en herstart QGIS.
`test_station_presentation.py` controleert de aparte knoppen, CSV-kleuren,
legendasymbolen, stationswisselingen, QGZ/GeoPackage-opslag en het tekenen van
een handmatig toegevoegde laag boven een ondoorzichtige achtergrond.

Versie 1.17.5 laat het paneel **Type wooneenheid / aansluiting** meegroeien
wanneer bij Zakelijk de extra gasaansluitkeuze verschijnt. De keuzelijsten
en toelichting overlappen niet meer. Dit geldt voor **2a. Ontwerpstroom
aanpassen** en **2d. Nulwaarden herstellen**, ook na wisselen van categorie.
`test_uniform_ui.py` controleert beide panelen op overlap en afgekapte
toelichting bij verschillende vensterformaten.

Versie 1.17.4 onderscheidt BAG-verblijfsobjecten op basis van `gebruiksdoel`:

* **Woonfunctie:** woningtype en bouwjaar komen uit de woningtypenlaag.
  Geldige pandstromen worden overgenomen; anders worden de ingestelde
  huishoudelijke tabellen gebruikt. Ook meerdere gebruiksdoelen met
  `woonfunctie` worden herkend. Ontbrekende woninggegevens kun je aanvullen.
* **Andere gebruiksdoelen:** kantoor, winkel en andere objecten krijgen
  geen woningstromen mee van het pand. Na toevoegen opent automatisch
  **Nulwaarden herstellen** met BAG-ID, adres en gebruiksdoel. Selecteer
  een of meer regels en kies categorie, type wooneenheid en eventueel gas,
  of typ zelf de vier stroomwaarden.
* **Herberekenen:** de aanduiding `verblijfsobject` blijft in
  `service_connection_type_type`. Bij woonfunctie worden woningtype- en
  bouwjaartabellen gebruikt zonder een elektrische doorlaatwaarde te verzinnen.
  Andere gebruiksdoelen blijven zonder stroom tot de gebruiker een keuze maakt.
  Opgeslagen keuzes en handmatige BAG-stromen blijven bij een algemene
  herberekening behouden. Een wijziging van een pandwoningtype herberekent
  alleen BAG-objecten met woonfunctie en vervangt daar de eerdere correctie.
* Eerder toegevoegde niet-woonobjecten met pandstromen verschijnen eveneens
  in het hersteloverzicht zolang ze nog geen eigen categoriekeuze hebben.

Installeer `ls_netontwerp_wizard-1.17.4.zip` en herstart QGIS.
`test_bag_usage_currents.py` controleert gemengde gebruiksdoelen in hetzelfde
pand, de herstelbediening, de volledige ruimtelijke herberekening,
GEN-bronvelden, pandwoningtypewijzigingen en de gekozen doellaag.

Versie 1.17.3 vult bij het toevoegen van BAG-verblijfsobjecten via **2e.
Stationskoppeling en nieuwbouw** de kolom `service_connection_type_type`
(doorlaatwaarde uit GEN) met `verblijfsobject`.
Als de tekstkolom ontbreekt, wordt deze aangemaakt. De aanduiding wordt samen
met de nieuwe objecten opgeslagen. Bestaande GEN-aansluitingen behouden hun doorlaatwaarde.

Versie 1.17.1 maakt bij **2d. Nulwaarden herstellen** de zakelijke keuzes
**Type wooneenheid** en **Gasaansluiting** zichtbaar in eigen panelen, zonder
een extra scrollvak binnen de pagina.

Bij **2a. Ontwerpstroom aanpassen** en **2d. Nulwaarden herstellen** kun je in
alle categorieën de vier stroomwaarden zelf typen: trafoverbruik,
kabelverbruik, trafo-opwek en kabelopwek. Dit geldt ook voor huishoudelijk.
Typen schakelt **Zelf ingevulde stroomwaarden gebruiken** in. De vier waarden
worden voor alle geselecteerde aansluitingen opgeslagen; Hoogste Trafo en
Hoogste Kabel volgen automatisch het maximum van verbruik en opwek.
Ook een bewust ingevulde nulwaarde blijft behouden. Enter bevestigt het
getal zonder een navigatie- of uitvoerknop van het venster te activeren.

Schakel het vinkje uit of kies opnieuw een woningtype/aansluitwaarde of
gascategorie om de tabelberekening te gebruiken. Huishoudelijke tabellen
blijven zonder handmatige invoer per aansluiting het bouwjaar volgen.
De handmatige keuze wordt opgeslagen in `HerstelHandmatig` en bij opnieuw
openen van 2a hersteld. Een nieuwe pand-/woningtypeberekening wist deze keuze.

Installeer `ls_netontwerp_wizard-1.17.1.zip` vanuit QGIS' pluginbeheer en
herstart QGIS. `test_manual_currents.py` controleert echte toetsenbordinvoer,
oude/nieuwe huishoudelijke aansluitingen, opnieuw openen, terugschakelen
naar tabellen, de vier categorieën en zakelijke nulwaardenherstelacties.

Versie 1.17.0 brengt alle menu's en opties samen in één TechBase-vormgeving.
Het dashboard, broncontrole, LOVION/BAG-nieuwbouw, clustercorrectie,
sleuven/routes, gebieden, geavanceerde tabbladen, ontwerpstroomtabellen en
beide visuele clustereditors gebruiken dezelfde kleuren, typografie,
panelen, invoervelden en knoppen.

* Oranje knoppen voeren een wijziging uit; neutrale knoppen openen, zoeken,
  vernieuwen en navigeren. Kaartacties hebben een lichte oranje achtergrond.
  Verwijderen blijft rood herkenbaar, evenals de stopknop.
* De kop blijft bovenaan staan. Home staat op iedere subpagina rechtsonder,
  samen met de belangrijkste actieknoppen. Lange optielijsten kunnen scrollen.
* De invoer op het dashboard staat in twee kolommen. Alle werkstappen hebben
  dezelfde witte panelen. `Advanced` heet nu `Geavanceerde opties`.
* Dropdowns, aanvinkvakjes en getalvelden gebruiken dezelfde duidelijke
  bedieningstekens. Tabellen tonen hun kolomkoppen op inhoudsbreedte.
  De gele/rode gascategorieën en bestaande statuskleuren blijven behouden.
* De nieuwbouwpagina kan na Home opnieuw worden geopend. De handmatige
  clustereditor bouwt zijn acties vóór het indelen van de pagina op, zodat
  knoppen niet over elkaar of over het volgende paneel vallen.
* Informatie- en meldingsvensters van de plugin volgen dezelfde stijl.
  Native bestandskiezers en QGIS-vensters buiten de plugin behouden hun
  systeembediening.

De ontwerp- en berekeningsinstellingen blijven beschikbaar. Installeer
`ls_netontwerp_wizard-1.17.0.zip` vanuit QGIS' pluginbeheer en herstart QGIS.
De UI-controle `test_uniform_ui.py` doorloopt negen pagina's, hun geavanceerde
opties, alle ontwerpstroomtabellen, beide editormodi en de Home-navigatie.

Versie 1.16.1 gebruikt bij **2a. Ontwerpstroom aanpassen** en **2d. Nulwaarden
herstellen** de namen uit de kolom `Type wooneenheid` van Eea-0205.K 3.2:

* Zakelijk: tien huidige aansluitwaarden van `< 3x35A` t/m `3x250A`, met
  herkenbare aanduiding van type 8 (kleinzakelijk) of type 9 (grootverbruik).
* Laden: `Aansluiting 3x25A` (type 10: Netbewust publiek laden).
* Straatmeubilair: vijf aansluitwaarden van `1x6A` t/m `3x63A t/m 3x80A` (type 11).
* Huishoudelijk: Vrijstaand, Twee onder een kap, Appartement incl. publiek laden,
  Rijtjeswoning (woonboten, woonwagens, chalets en vakantiehuisjes), Hoekwoning en Onbekend.

Bij **Zakelijk** verschijnt daarnaast `Gasaansluiting` met de Excel-kleuren:
`G4, G6, geen of ander gas` (geel), `G10 t/m G25` (rood) en `> G25` (donkerrood).
Het kiezen van een aansluitwaarde of gascategorie vult de vier stroomvelden in
via de ingestelde tabellen. Trafo en kabel gebruiken hun eigen gastabel.
Je kunt de stroomvelden vervolgens aanpassen, of `Zelf invullen` kiezen.
De gekozen aansluitnaam wordt in `HerstelType` bewaard, de categorie in
`HerstelCat` en zakelijk gas in de ingestelde gaskolom (standaard `G_Type`).
Opnieuw openen herstelt deze keuzes. Een nieuwe woningtypeberekening vervangt
de eerdere handmatige correctie en wist de bijbehorende keuzemarkeringen.

De presetnamen komen uit de aangeleverde Excel 3.2. De stroomwaarden volgen
het kader en de tabellen van het geopende werkproject. De bestaande kaderkeuze
3.0/3.1 voor straatmeubilair blijft dus actief.

Installeer de bijgewerkte ZIP `ls_netontwerp_wizard-1.16.1.zip` via QGIS →
Plugins beheren en installeren → Installeren vanuit ZIP en herstart QGIS.

Versie 1.16.0 voegt op het dashboard **2e. Stationskoppeling & nieuwbouw** toe.

* **LOVION:** kies de volledige workbench-CSV. `Master Asset ID` koppelt exact
  aan de bestaande ontwerpstroomlaag en `SourceFile` wordt de tekstkolom `Station`.
  Ongekoppelde aansluitingen houden hun bestaande stationsnummer. Selecteer
  aansluitingen op de kaart en kies of typ een ander stationsnummer om de
  selectie blijvend te wijzigen. Voorloopnullen blijven behouden.
* **Nieuwbouw:** laad de PDOK BAG-verblijfsobjecten, zoom naar het gewenste
  gebied en selecteer de adressen op de kaart. De geselecteerde objecten worden
  aan de blijvende ontwerpstroomlaag toegevoegd. De adresmapping is
  `bronhouder_naam → city`, `woonplaats_naam → parish`, `huisnummer → housenumber`,
  `huisletter → toevoeging`, `postcode → zip_code` en
  `openbare_ruimte_naam → street`. Een aanvullende huisnummertoevoeging blijft
  apart bewaard in `huisnummertoevoeging`.
* Het pand op de locatie levert `Woningtype`, bouwjaar en eventuele expliciete
  ontwerpstromen. Anders worden huishoudelijke stromen berekend uit het
  woningtype en de ingestelde kader-/bouwjaartabellen. Bij meerdere overlappende
  panden met verschillende typen wordt geen willekeurig pand gekozen.
  Ontbreekt een bruikbaar pand/type, kies dan een woningtype of vul vier
  stroomwaarden als terugval in. Overige ontbrekende waarden verschijnen bij
  **2d. Nulwaarden herstellen**. `Hoogste Trafo` en `Hoogste Kabel` volgen steeds
  het maximum van verbruik en opwek.
* BAG-identificaties en bestaande adrescombinaties voorkomen dubbele toevoeging.
  Appartementen op dezelfde locatie blijven afzonderlijke aansluitingen.
* **Onbekend / overig** wordt expliciet opgeslagen als `onbekend` en gebruikt
  bij een huishoudelijke correctie de onbekend-rij in de stroomtabellen.

Gebruik deze bronbewerkingen na stap 1 en vóór het maken van de clustering.
Bij kaartselectie keert het dashboard automatisch terug na de selectie.
De ontwerpstroomlaag moet opgeslagen bewerkingen hebben voordat je toevoegt
of stationsnummers koppelt/wijzigt.

Installeren: QGIS → Plugins → Plugins beheren en installeren → Installeren
vanuit ZIP, selecteer `ls_netontwerp_wizard-1.16.0.zip` en herstart QGIS als de
plugin eerder geladen was.

Integratiecontrole: `test_connection_sources.py` controleert de dashboardroute,
stationsselectie, het behouden van ongekoppelde waarden, nieuwbouw/adresmapping,
appartementen, CRS-transformatie, GeoPackage-opslag, handmatige waarden,
pandstromen en beide onbekend/overig-correcties. Optioneel controleert
`--live-pdok` ook een echte PDOK-opvraag; `--csv PAD` leest een lokale LOVION-CSV.

Versie 1.15.22 voegt de optionele stationsnaamkoppeling na stap 1 toe. De wizard leest de `SourceFile`-kolom en koppelt deze via `Master Asset ID` aan de ontwerpstroomlaag.

Versie 1.15.16 maakt plangebied optioneel en verbetert de wizardinterface. Zonder plangebied gebruikt de BAG-opvraag de omvang van de geïmporteerde LS-aansluitingen. De ontwerpstroomtabellen ondersteunen regels dupliceren/verplaatsen en kopiëren/plakken met spreadsheets.

Na stap 1 kan optioneel `2e. Stationsnamen koppelen` worden gebruikt om een CSV
met `Master Asset ID` en stationsnamen te laden. `SourceFile` wordt als
stationsnaam gebruikt; bij een ander CSV-formaat kan de kolom gekozen worden.
De wizard schrijft de namen in `Station` van `LS-aansluitingen ontwerpstroom`.
Aansluitingen zonder overeenkomst blijven leeg en de wizard meldt hoeveel
aansluitingen zijn gekoppeld.

Versie 1.12.0 vereenvoudigt de uiteindelijke gedeelde grenzen als één volledige
topologische dekking. Daardoor mogen ook lange rechte schuine grenzen worden
gebruikt wanneer die een reeks kleine horizontale/verticale verspringingen
vervangen. Een samenkomst van drie of meer clusters blijft exact één gedeeld
coördinaat: geen spleet, overlap of klein driehoekje. Buitenrand,
aansluitingsindeling, aaneengeslotenheid en het ontbreken van exclaves blijven
verplicht. De eindtolerantie staat standaard op maximaal 12 m en wordt
automatisch verlaagd wanneer een aansluiting anders buiten het eigen gebied
valt. In de Buitenpepers-test koos de tool veilig 8,40 m, daalde het resultaat
van 3.415 naar 237 hoekpunten en bleven alle 14 meervoudige clusterknopen exact
genood. Slechts 4 van 29 gedeelde grensrelaties kregen schuine segmenten.

Versie 1.11.1 houdt de gebieden overwegend rechthoekig, maar verwijdert kleine
trapvormige verspringingen langs iedere gedeelde grens â€“ ook wanneer slechts
twee clusters aan elkaar grenzen. Een lokale hoek mag worden vervangen door
één korte schuine afsnijding. Standaard is de afwijking maximaal 4 m en een
nieuw schuin segment nooit langer dan driemaal die waarde. Lange hoofdgrenzen
blijven dus horizontaal/verticaal. Iedere kandidaat wordt met dezelfde
topologie-, aansluitings- en exclavecontroles gevalideerd. In de
Buitenpepers-test verdwenen nog 4 hoekpunten; slechts 2 van 150 interne
segmenten werden lokaal schuin, met een maximale lengte van 10,01 m.

Versie 1.11.0 maakt stap 6 nadrukkelijk blokvormig. Eerst probeert de tool een
volledig rechthoekige verdeling op basis van de aansluitpunten met zo weinig
mogelijk horizontale en verticale scheidslijnen. Die variant wordt alleen
gebruikt wanneer ieder cluster één aaneengesloten gebied houdt. Daarna worden
lege smalle uitlopers en halzen iteratief aan het dichtstbijzijnde compacte
buurgebied gegeven. Een verbinding die nodig is om aansluitingen van hetzelfde
cluster bijeen te houden blijft bestaan, maar krijgt standaard minimaal 20 m
breedte. Advanced maakt deze blok-/halsbreedte instelbaar. Het resultaat bevat
geen exclaves, geen diagonale interne grenssegmenten en bewaart iedere
aansluiting in het eigen cluster. De Buitenpepers-test daalde van 3.415 naar 373
hoekpunten, met 29 van 29 volledig rechte gedeelde grensrelaties en nul
diagonale interne segmenten.

Versie 1.10.1 zet `Clustergebieden vereenvoudigd` expliciet in de vaste
kaarttekenvolgorde op de positie van de oorspronkelijke gebieden en altijd
boven OpenStreetMap. Daardoor is de laag na het maken direct zichtbaar en niet
alleen selecteerbaar. Rechte-hoekvereenvoudiging staat standaard aan: iedere
interne gedeelde grens wordt opgebouwd uit horizontale en verticale segmenten
met uitsluitend 90°-knikken. Eerst worden de kortste L- en Z-grenzen geprobeerd;
alleen wanneer aansluitingen dat vereisen volgt een nauwkeuriger trappad. Na
een laatste topologische reparatie blijven alle aansluitingen, gebieden en
gedeelde grenzen sluitend. In de Buitenpepers-test bleven van 3.415 nog 451
hoekpunten over en waren alle 198 interne grenssegmenten horizontaal of verticaal.

Versie 1.10.0 voegt de laatste stap `6. Mooie clustergebieden` toe. De wizard
herstelt kleine overlap in de berekende brongebieden, vereenvoudigt daarna alle
vlakken als één topologische dekking en zoekt automatisch de grootste veilige
tolerantie. Gedeelde grenzen blijven exact gelijk en geen aansluiting mag uit
het gebied van zijn eigen cluster vallen. De blijvende GeoPackage-laag
`Clustergebieden vereenvoudigd` bewaart ook de gebruikte tolerantie en het
aantal hoekpunten. Selecteer vervolgens precies twee aangrenzende gebieden en
teken één nieuwe grens: hun gezamenlijke buitenrand blijft ongewijzigd, overlap
en gaten zijn uitgesloten en vóór iedere wijziging wordt een GeoPackage-back-up
gemaakt.

Versie 1.9.4 versnelt `Nieuwe sleuf tekenen` zonder de bestaande netkwaliteit
te verlagen. Het al geknipte/genode netwerk wordt niet meer volledig opnieuw
samengevoegd: alleen lijnstukken die de nieuwe sleuf kruisen, raken of binnen
de knooptolerantie liggen worden lokaal opnieuw genood. Alle overige geometrie
en rekenfactoren blijven exact behouden. Raakt een nieuwe sleuf toch minstens
60% van het netwerk, dan kiest de tool automatisch het veilige volledige
noden. De aparte sleufworker importeert bovendien niet langer de zware
clusteringbibliotheken SciPy, Matplotlib en NetworkX. In de Buitenpepers-test
werd voor de getekende lijn 1 van 4.095 bestaande sleufdelen opnieuw berekend.

Versie 1.9.3 voorkomt dat een zichtbare clusterroute verdwijnt bij handmatig
herberekenen of routeverversing. Wanneer station en aansluiting na het noden
op dezelfde netwerkknoop vallen, bevat een wiskundig kortste pad nul lijnstukken.
De tool vervangt de oude route dan niet langer door een lege geometrie, maar
behoudt de bestaande route en Route_m en toont een waarschuwing met de
betreffende stationsnaam. Als een oude route al ontbreekt, probeert de tool hem
vanaf de dichtstbijzijnde knopen van het actuele genode sleuvennet te herstellen.
Ook het terugschrijven naar de projectlaag weigert als extra beveiliging een
lege resultaatroute over een bestaande geometrie heen te schrijven.

Versie 1.9.2 verwijdert de dubbele, verkleinde layoutlagen uit het gemaakte
QGIS-project. Kaartvenster en Print Layout gebruiken nu dezelfde blijvende
GeoPackage-laag; die ene stijldefinitie gebruikt layoutafhankelijke vaste
millimetermaten voor de kleinere symbolen, labels en routes. Handmatige cluster-, route- en
sleufbewerkingen schrijven hun QGIS-invoer voortaan naar één tijdelijke
GeoPackage en slaan niet na iedere bewerking nogmaals het volledige QGIS-project
synchroon op. De zichtbare projectlaag wordt nog steeds rechtstreeks aangepast;
de aparte rekenomgeving en herstelback-up blijven behouden voor stabiel
herhaald gebruik.

Versie 1.9.1 herstelt het tekenen van een nieuwe sleuf. Na het vastleggen
geeft QGIS de tijdelijke tekenfeature een nieuw ID; de wizard controleert nu
de werkelijk opgeslagen geometrie, zodat geldige lijnen niet meer onterecht
als lengte nul worden afgewezen. De netwerkpagina bevat bovendien
`Geselecteerde routes verversen`: selecteer eerst één of meer objecten uit
`Kabelroutes per cluster` of `Stations ontwerp`; uitsluitend die clusters
krijgen daarna een nieuw kortste exclusieve kabelroute. De overige routes
blijven ongewijzigd.

Versie 1.9.0 voegt de interne pagina `5. Sleuven/routes` toe. `Nieuwe sleuf
tekenen` activeert direct de QGIS-lijntool; na afsluiten met de rechter
muisknop wordt de lijn blijvend aan `Sleuven geknipt/genood` toegevoegd. Het
volledige net wordt exact geknipt op kruisingen en T-aansluitingen en kleine
eindpuntspleten worden binnen de instelbare tolerantie verbonden. De handmatige
clustercorrectie kan die nieuwe knopen daarna meteen gebruiken. `Alle
clusterroutes verversen` houdt iedere aansluiting bij hetzelfde station, maar
bouwt alle routes opnieuw op als kortste exclusieve kabelpaden. Daardoor kan
een nieuw getekende sleuf een bestaande langere route vervangen. Route_m,
routegeometrieën, gebieden, stationstatistieken, tabel, legenda en layout
worden gezamenlijk vernieuwd. Beide acties maken eerst een GeoPackage-back-up;
Advanced maakt lagen, tolerantie, maximale route en routecontroles instelbaar.

Versie 1.8.0 verfijnt uitsluitend de QGIS-printlayout: stationssymbolen staan
op 67%, stationslabels op 50% met extra afstand tot het symbool, flatkasten op
20% in kaart en legenda en gekleurde kabelroutes op 20% lijndikte. De gewone
QGIS-kaartweergave blijft ongewijzigd. De stationstabel bevat een blijvend
`Volgnummer`. Na handmatig samenvoegen of verwijderen van een cluster worden
de bestaande stations eerst en de nieuwe stations daarna opnieuw doorlopend
genummerd; tabelwaarden, legenda-categorieën en de layoutweergave
worden meteen vernieuwd.

Versie 1.7.0 toont in de controlefase na stap 1 ook `Bestaande stations
(bron)`. Geldige bestaande stations gebruiken hetzelfde rode, zwart omlijnde
vierkant als na de clustering en vaste labels met stationsnaam en `Max_A`. De
wizard voegt `Max_A` numeriek en blijvend aan de stations-GeoPackage toe met
de berekening `kVA / 0,23 / 3`. De nieuwe interne knop `2c. Stations aanpassen`
kiest de stationslaag en de velden automatisch. Geselecteerde stations kunnen
één nieuwe trafocapaciteit krijgen, waarbij `Max_A` direct opnieuw wordt
berekend, of na bevestiging definitief worden verwijderd. Beide wijzigingen
worden in de bronlaag opgeslagen en worden daardoor rechtstreeks gebruikt
door stap 3. Advanced maakt stationslaag, stationsnaam-, capaciteit- en
Max_A-kolom instelbaar. Dezelfde functie is ook beschikbaar in het pluginmenu
en als Processing-algoritme.

Versie 1.6.0 versnelt de clustering zonder route-, capaciteit- of
gebiedscontroles te versoepelen. Kortste-padafstanden worden per kabelbron
hergebruikt, exact onhaalbare MILP-benuttingsgrenzen worden vooraf
overgeslagen, nulmeterdelen worden ruimtelijk geïndexeerd en onafhankelijke
kandidaatcontroles gebruiken maximaal 24 logische processors. Op de volledige
Buitenpepers-praktijkset daalde stap 3 van circa 427 naar 351 seconden (18%),
terwijl alle 1.370 aansluitingstoewijzingen, 16 stations, gebieden, routes en
het genode kabelnet bytegelijk bleven. De layout toont verplichte
stationslabels ook bij overlap, gebruikt aansluitingssymbolen en -cijfers op
40% van de kaartvenstergrootte, bewaart 600 dpi als exportresolutie en gebruikt
OpenStreetMap tot zoomniveau 19 met HiDPI-tegels.

Versie 1.5.9 integreert ook `2a. Stroom aanpassen` en `2b. Woningtype
aanpassen` volledig in het TechBase-wizardvenster. Beide pagina's hebben een
Home-knop, automatische laag- en kolomkeuze, kaartselectiestatus, interne
voortgang en een resultaatmelding. Bij stroom aanpassen kies je huishoudelijk,
zakelijk, laadpunt of straatmeubilair. Trafo- en kabelverbruik en trafo- en
kabelopwek worden opgeslagen; Hoogste Trafo en Hoogste Kabel worden daaruit
opnieuw berekend. Advanced maakt de aansluitingenlaag instelbaar. Bij
woningtype aanpassen wordt het gekozen BAG-woningtype opgeslagen en worden
gekoppelde aansluitingen opnieuw berekend; Advanced toont beide lagen en alle vijf gebruikte kolommen. De
nulwaardenpagina 2d toont en schrijft verbruik en opwek voor trafo en kabel,
plus de opnieuw berekende hoogste waarden. Ook de aparte plugin-menukeuzes
openen voortaan deze interne pagina's.

Versie 1.5.8 brengt de volledige handmatige clustercorrectie onder in een eigen
TechBase-pagina binnen het wizardvenster. Met `Home` ga je zonder een nieuw
venster terug naar het beginscherm. De normale modus kiest de bekende blijvende
resultaatlagen automatisch en activeert alle veiligheidscontroles. `Advanced`
toont alle zes laagkeuzes, het samenvoegen/verwijderen van een broncluster,
`ALLES TOESTAAN`, de vier afzonderlijke controles, maximale route,
knooptolerantie en back-upmap. Voortgang, waarschuwingen en resultaat blijven
op dezelfde pagina. Ook de losse plugin-menukeuze opent deze interne pagina.

Versie 1.5.7 geeft bestaande stations een rood gevuld vierkant en nieuwe
stations een lichtblauw gevulde ster. Stationslabels tonen nu naast de naam
ook `Max_A` en `Belast_A`, afgerond op hele ampères. De kaartlayout gebruikt
een tweede blijvende weergave van dezelfde aansluitingenlaag met symbolen,
ontwerpstroomcijfers en tekstbuffers op exact 50%; in het gewone kaartvenster
blijft de oorspronkelijke goed leesbare grootte behouden.

Versie 1.5.6 voegt aan de handmatige correctie de optie `Hele broncluster
samenvoegen en verwijderen` toe. Eén geselecteerde aansluiting identificeert
de broncluster; alle aansluitingen daarvan verhuizen naar het geselecteerde
doelstation en het oude station-, gebied- en routerecord worden uit de
blijvende resultaatlagen verwijderd. De historische hoofdschakelaar
`ALLES TOESTAAN` kon alle vier veiligheidscontroles tegelijk uitschakelen.
**Vanaf 1.33.12** worden werkelijke afwijkingen afzonderlijk vastgelegd en is de
vroegere directe correctielijn bij een ontbrekend kabelpad verwijderd. Ook een
bewuste uitzondering gebruikt een echte netwerkroute; een fysiek onderbroken
verbinding blijft een blokkade.

Versie 1.5.5 voorkomt dat de aparte handmatige-correctieworker vastloopt op
volle Windows-uitvoerpipes. Voortgang en fouten worden tijdens het rekenen
direct in QGIS getoond. De correctie hergebruikt bij de standaard
knooptolerantie 0 het al geknipte/genode sleuvennet en leidt ongewijzigde
clusterroutes af uit dat ene netwerk, in plaats van alle routes per station
opnieuw te knippen. Een volledige lokale correctietest daalde daarmee van
meerdere minuten naar ongeveer twaalf seconden.

Versie 1.5.4 houdt de gefilterde aansluitkabellaag nu daadwerkelijk in het
rekennet. Eerder werd deze laag wel gelezen en gezamenlijk genood, maar bij het
opbouwen van het definitieve netwerk per ongeluk weer vervangen door alleen de
hoofdkabels. Alleen werkelijk ontbrekende aansluitingen krijgen nog een
automatische verbinding. De wizard heeft daarnaast de knop `4. Clustering
aanpassen`, die de blijvende resultaatlagen automatisch in de bestaande
handmatige correctietool selecteert. Het opruimen van tijdelijke
kabel-Voronoi-kandidaten gebeurt in veilige batches voor een kortere rekentijd.

Versie 1.5.3 schakelt bij een mislukte nieuwe-stationsselectie direct over op
een kabelverbonden kortste-padverdeling. Die terugval bepaalt zelf hoeveel
nieuwe stations nodig zijn en voorkomt dat een geldige kabeltopologie na een
reeks mislukte aantallen (zoals 20 stations) ten onrechte wordt afgekeurd.

Versie 1.5.2 verwerkt alle voortgang in het hoofdvenster van de plugin. Een
korte statusregel staat boven de balk; volledige lange meldingen komen in het
optionele detailvak. De clustering kan na een topologische verhoging naar
bijvoorbeeld 16 stations nu ook automatisch 17 tot en met 26 proberen. Voorheen
eindigde de retryreeks precies bij 16 en verscheen direct de fout dat zestien
stations niet geselecteerd konden worden.

Versie 1.5.1 herstelt de volledige workflow onder QGIS 4.2. Het plangebied
wordt nu geometrisch en expliciet naar RD New getransformeerd, omdat de oude
writer-optie in QGIS 4 stil werd genegeerd. De BAG-omvang gebruikt alleen
plausibele LS-aansluitingen rond het plangebied, zodat een geometrische
uitschieter geen landelijke of miljoenenmeters grote opvraag kan veroorzaken.
Stap 1 en stap 3 zijn zonder handmatige correctiestap volledig geïntegreerd
getest, inclusief GeoPackage, project, layout, PDF en PNG.

Versie 1.5.0 haalt woningtypen op voor de gezamenlijke omvang van het
plangebied en alle geïmporteerde LS-aansluitingen, plus 25 meter marge. Daardoor
krijgen ook aansluitingen buiten de plangrens een BAG-woningtype. De nieuwe
stap `2b. Woningtype aanpassen` wijzigt geselecteerde BAG-panden blijvend naar
een gekozen woningtype en herberekent direct alle bijbehorende
ontwerpstroomvelden van de aansluitingen.

Versie 1.4.4 legt de render-volgorde na stap 1 expliciet vast met
OpenStreetMap als laatste en dus onderste kaartlaag. De ontwerpstroombollen,
hun omlijning, cijfers en witte tekstbuffer gebruiken vaste schermeenheden
(pixels), waardoor ze bij in- en uitzoomen even groot blijven.

Versie 1.4.3 voegt boven in de wizard een informatieknop toe. Het venster legt
de volledige voorbereiding in GEN uit: ruim een trail tekenen, de meegeleverde
query uitvoeren, alle resultaten selecteren en eerst als XML en daarna als
Excel exporteren. Ook staat de noodzakelijke tweede Excel-exportstap vermeld.
De volledige GEN-query staat in het venster en kan met één knop naar het
klembord worden gekopieerd.

Versie 1.4.2 schakelt schaalafhankelijke zichtbaarheid voor alle lagen uit.
Na stap 1 zijn OpenStreetMap, woningtypen, ontwerpstroomaansluitingen, beide
kabellagen en het plangebied aangevinkt. Woningtypen krijgen hun vaste
categorie-opmaak. De twee kabellagen worden gecategoriseerd op hun gekozen
`function`-kolom; alleen categorieën met de ingestelde Function-woorden
(standaard `LS`) zijn binnen de legenda aangevinkt.

Versie 1.4.1 zet het plangebied in stap 1 altijd zichtbaar boven de bronlagen,
zonder vlakvulling en met een rode begrenzing van 1 mm. Na stap 1 zoomt de
kaart naar de volledige omvang van het plangebied.

Versie 1.4.0 gebruikt de TechBase-huisstijl en het TechBase-logo in het
pluginmenu, de werkbalk en het hoofdvenster. Onder
`Advanced > Ontwerpstroomtabellen` staan nu dezelfde instelbare matrices als in
de losse ontwerpstroom-processingtool: woonhuis (oud en nieuw), kabelwaarden,
opwek, ampèrestaffels, gebruikstypen, straat, laden, gas, regex- en
trefwoordclassificatie. Wijzigingen worden rechtstreeks aan de berekening
doorgegeven.

Versie 1.3.0 gebruikt een gefaseerde workflow:

1. Direct bij de start wordt een blijvend `LS_netontwerp_werkproject.qgz`
   gemaakt. Import-, plangebied- en controlelagen worden tijdens de berekening
   aan ditzelfde project toegevoegd.
2. Na de ontwerpstroomberekening pauzeert de wizard. De laag
   `LS-aansluitingen ontwerpstroom` toont `Hoogste Trafo` in vaste kaartlabels.
   Selecteer aansluitingen en gebruik `Hoogste trafo en kabel aanpassen
   (selectie)`; de waarden worden rechtstreeks in het blijvende GeoPackage
   opgeslagen. Deze stap mag onbeperkt worden herhaald.
3. `Clustering maken` gebruikt standaard en expliciet `Hoogste Trafo` als
   ontwerpstroom.
4. Na de clustering is `Handmatige clustercorrectie (selectie naar station)`
   beschikbaar in het pluginmenu, de werkbalk en de Processing-provider.

Het werkproject bevat een workflowstatusbestand, zodat de controlefase na het
opslaan, sluiten en opnieuw openen van het project kan worden hervat.

Versie 1.2.0 introduceerde daarnaast de plaatsing van nieuwe stations bij
voorkeur uitsluitend op de gekozen
hoofdkabellaag. Knooppunten op aansluitkabels en binnen 1,5 meter van een
LS-aansluiting vallen af. Alleen in een volledig losse kabelcomponent zonder
hoofdkabel wordt het station naast de beschikbare kabel geplaatst en met een
korte stationsverbinding aan de berekende route gekoppeld.

De gemaakte QGIS-projectlagen gebruiken expliciet vaste millimeter-/puntmaten.
Daardoor blijven met name de gekleurde LS-bollen en hun ontwerpstroomcijfers bij
in- en uitzoomen even groot op het scherm.

Deze plugin voert de volledige workflow uit:

1. GEN XML en kabelgegevens uit Excel importeren;
2. optioneel plangebied naar RD New en GeoPackage omzetten;
3. BAG/3DBAG-panden ophalen en woningtypen bepalen;
4. ontwerpstroom per LS-aansluiting berekenen;
5. kabels gezamenlijk knippen/noden;
6. kabelverbonden stationsclusters berekenen;
7. GeoPackage, QGIS-project, Print Layout, PDF, PNG en CSV schrijven.

## Eenvoudige modus

Open in QGIS `Vector > LS Netontwerp > LS-netontwerp wizard` of gebruik de
werkbalkknop. Kies alleen:

- GEN XML;
- kabelgegevens Excel;
- uitvoermap.

Een plangebied is optioneel. Vink `Zonder plangebied werken` aan om een eerder
gekozen bestand tijdelijk uit te schakelen. De BAG-opvraag gebruikt dan de
omvang van de geïmporteerde LS-aansluitingen met 25 meter marge. Clustering
gebruikt in dat geval geen plangebiedfilter. Als de aansluitingen meer dan
100 km uiteen liggen, stopt de voorbereiding met een melding zodat de BAG-opvraag
niet onverwacht een zeer groot gebied bestrijkt.

De bekende GEN-laagnamen en kolommen zijn al ingevuld. Iedere uitvoering krijgt
een eigen blijvende resultaatmap, zodat een eerder resultaat niet wordt
overschreven.

De plugin detecteert standaard het aantal logische processors en gebruikt ze
automatisch, met één processor vrij voor QGIS en Windows. Op een computer met
24 logische processors gebruikt de standaardmodus dus 23 threads. Dit versnelt
BAG/3DBAG-opvragingen, HiGHS/SciPy-optimalisaties en onafhankelijke controles
van kandidaatstations. Afhankelijke hoofdstappen blijven in de juiste volgorde.

## Advanced

Zet `Advanced` aan om vijf tabbladen te tonen:

- `Import en BAG`: Excel-tabbladen, 3DBAG, threads en bron-CRS;
- `Lagen`: alle geïmporteerde aansluit-, kabel-, station-, flatkast- en
  verdeelkastlagen;
- `Kolommen`: doorlaatwaarde, gebruik, gas, woningtype, bouwjaar,
  ontwerpstroom, multistory, Function, stationsnaam en trafocapaciteit;
- `Berekening`: appartementfallback, knippen/noden, plangebiedfilter,
  automatische of handmatige CPU-threads, automatische stationskeuze, 630 kVA,
  90%, 850 meter en shapefile-optie.
- `Ontwerpstroomtabellen`: alle woonhuis-, kabel-, opwek-, ampère-, type-,
  straat-, laad-, gas- en classificatietabellen, plus de opwekfilters en
  fallbackwaarde voor laadpunten. Regels kunnen worden toegevoegd,
  gedupliceerd, verplaatst en verwijderd. Een volledige tabel is als
  tabgescheiden tekst te kopiëren en terug te plakken vanuit een spreadsheet;
  de standaardwaarden blijven per tabel herstelbaar.

De Advanced-instellingen wijzigen alleen de huidige uitvoering. De eenvoudige
standaarden blijven beschikbaar wanneer Advanced weer wordt uitgezet.

## Installatie

Pak `ls_netontwerp_wizard.zip` uit in de QGIS-pluginmap, zodat daarin direct de
map `ls_netontwerp_wizard` staat. Voor QGIS 4 is de standaardlocatie:

`%APPDATA%\QGIS\QGIS4\profiles\default\python\plugins`

Herstart QGIS en activeer `LS Netontwerp Wizard` via `Plugins beheren en
installeren` wanneer de plugin nog niet automatisch actief is.

De plugin bevat eigen kopieën van de vier Processing-tools en de volledige
clusteringbibliotheek. De losse scripts hoeven daarom niet apart geïnstalleerd
te zijn.


## Versie 1.25.5 — nieuwe stations op eigen sleuven verplaatsen

Het gekleurde dashboard bevat onder **4. Clustering aanpassen** de nieuwe knop
**4d. Nieuw station verplaatsen**. Deze opent stationsbeheer direct bij de
nieuwe sectie **Nieuw station verplaatsen op een sleuf**.

1. Open eerst het clusteringresultaat (stap 3) en kies via **4d** een
   station van type **Nieuw** in de stationslijst.
2. Klik **Nieuwe locatie op kaart kiezen**. Klik op een sleuf **binnen het
   clustergebied van dat station**. De plugin zoekt de dichtstbijzijnde
   **bestaande netwerkknoop** binnen het eigen cluster (maximaal 30 m vanaf
   de klik); rechtsklikken of Esc annuleert.
3. Controleer de getoonde RD-coördinaten en klik **Stationsverplaatsing
   klaarzetten**, gevolgd door **Voorstel controleren** en **Alles toepassen**.
   De verplaatsing blijft ongewijzigd als de route-, capaciteits- of
   gebiedscontrole niet slaagt. De hele bewerking kan via **Laatste toepassing
   ongedaan maken** worden teruggedraaid.

Voor een punt op een lang sleufsegment zonder netwerkknoop moet eerst via
**5. Sleuven/routes** een geschikt knooppunt worden gemaakt. De opgeslagen
nieuwe locatie en route worden samen bijgewerkt en het verplaatste station
wordt voor een volgende automatische clustering **vastgelegd/beschermd**.

De knop **Bewerking stoppen** onderaan stationsbeheer gebruikt nu dezelfde
normale knophoogte en rustige rode omlijning als de overige actieknoppen;
de kleine rode stop-/kruisstijl blijft alleen voor de compacte voortgangsbalk.

## Versie 1.25.4 — zichtbare knop voor bestaande stations op het hoofdscherm

In het **gekleurde Werkstappen-dashboard** (de daadwerkelijke hoofdinterface)
staat onder **4. Clustering aanpassen** nu de extra knop
**4c. Bestaand station laten vervallen**, naast 4a en 4b.
De oude groep 'Stappen in het ontwerp' wordt door het dashboard verborgen,
dus alleen een knop in die oude groep of in het QGIS-menu toevoegen is niet
voldoende. Deze knop opent direct de bestaande stationsbeheerpagina, waar je
een station kiest en met **Station laten vervallen**, **Voorstel controleren** en
**Alles toepassen** de status **Te verwijderen** vastlegt terwijl de
broninventaris behouden blijft.

## Versie 1.25.3 — stations laten vervallen direct in QGIS-menu

Gebruik na stap 3 **Plugins → LS Netontwerp → 4a. Station laten vervallen (na clustering)** of **Vector → LS Netontwerp → 4a. Station laten vervallen (na clustering)**. Deze menuactie opent rechtstreeks de bestaande pagina **Clustering aanpassen** met de stationslijst. Kies daar het bestaande station, een doelstation of **Automatisch verdelen**, klik op **Station laten vervallen**, controleer met **Voorstel controleren**, en bevestig met **Alles toepassen**. De oorspronkelijke bronstations blijven behouden en krijgen bij uitfasering de status **Te verwijderen**.

## Versie 1.25.0 — clustering aanpassen en stationsbeheer

Stap 4a opent een stationslijst en een wachtrij voor wijzigingen. Selecteer aansluitingen en kies een doelstation, of kies een station in de lijst en zet ‘Station laten vervallen’ klaar. Bij automatisch verdelen zoekt de plugin overnames per kabeltak; capaciteit, routelengte en exclusieve routes blijven gecontroleerd. ‘Voorstel controleren’ controleert capaciteit en routes zonder het ontwerp te wijzigen. ‘Alles toepassen’ controleert ook de nieuwe gebieden en verwerkt de hele wachtrij met één gebiedsopbouw. Alle vier de resultaatlagen worden in één database-transactie opgeslagen. De laatste toepassing kan inclusief stationskeuzes worden teruggezet, ook na opnieuw openen van het project.

Bestaande stations krijgen de status ‘Te verwijderen’ in een aparte kaartlaag en blijven behouden in de broninventaris. Nieuwe stations vervallen uit het ontwerp; de gekozen uitsluitingsstraal geldt bij een volgende automatische clustering. Beschermde nieuwe stations worden bij een nieuwe berekening op hun vastgelegde positie meegenomen. ‘Station weer toestaan’ heft een eerdere keuze voor volgende berekeningen op. Automatische verdeling zoekt naar een geldige oplossing; als die niet wordt gevonden blijft het ontwerp ongewijzigd. Via ‘Klassieke correctiepagina’ blijft de eerdere werkwijze beschikbaar.

Stap 6 kan herhaaldelijk worden uitgevoerd. Iedere poging schrijft eerst een nieuw resultaatbestand en gebruikt de oorspronkelijke gebieden als basis. De laatst geslaagde laag blijft beschikbaar als een volgende poging mislukt. Er kan afwisselend gekozen worden voor minimale vertices met schuine grenzen en voor rechte blokken. In de rechte-hoekmodus wordt geen schuine afschuining achteraf toegepast. De buitenrand, topologie en eigen aansluitingen blijven bewaakt.
