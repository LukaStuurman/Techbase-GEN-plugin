# Techbase-GEN-plugin

Ontwikkeling in draft PR #29: [hergebruik, afzonderlijke nieuwe 150Al-richtingen en actuele vrijgavebeperkingen](PLANNED_150AL_VALIDATION.md). De Den Dungen-clustering in deze behoudmodus is nog niet volledig gevalideerd.

## Scope en sleuven vóór clustering

Na **1.1. Ontwerpstroom maken** kun je via **2e. Scope-layout aanpassen** direct
de Scope openen en bewerken. De vormgeving van de bestaande Scope na clustering
is ook vóór clustering beschikbaar. Eigen teksten, kaartuitsnede, schaal,
rotatie en itemposities gaan mee naar het resultaatproject.

Met **Alle stations buiten de scope verbergen** verdwijnen de buitenstations
uit de kaart en het stationsoverzicht. Uitzetten brengt ze terug. Een afzonderlijk
**Buurtgebied** kan bij de invoer of later op de scopepagina worden gekozen;
de doorgetrokken scopegrens en gestreepte buurtgrens blijven herkenbaar gescheiden.
Het buurtgebied en het stationsfilter zijn instellingen voor de weergave.

Via **Sleuvenlaag voorbereiden** bij clustering of **5. Sleuven/routes openen**
maak je vóór de berekening de blijvende laag **Nieuwe sleuven**. Teken met de
plugin of bewerk de laag met QGIS. De clustering neemt de lijnen mee met behoud
van de oorspronkelijke kabelgegevens.

De bijgeleverde Den Dungen-bestanden en de reproduceerbare echte QGIS-test staan
in [test bestanden](test%20bestanden) en
[test_den_dungen_scope_integration.py](ls_netontwerp_wizard/test_den_dungen_scope_integration.py).
Zie [de testverantwoording met Den Dungen](DEN_DUNGEN_SCOPE_INTEGRATION.md)
voor de uitgevoerde volledige berekening, layoutcontroles en testbeperkingen.

## Laatste versie: 1.33.15

[Download de QGIS-plugin](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/download/v1.33.15/ls_netontwerp_wizard-1.33.15.zip) · [Release](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.15)

**Nieuw in 1.33.15:** de clusteringberekening gebruikt minder herhaald arraywerk, met exact dezelfde rekenregels en uitkomsten. Een ander doelstation intypen wist meteen een oude regeluitzondering; Enter in een zoekveld sluit de editor niet meer. Na herstel van een ontbrekende of onleesbare scope kun je direct verder. Mislukte opslag van clusteringinstellingen herstelt de vorige workflow-JSON, het QGIS-project en de actieve scope, met behoud van bestaande onopgeslagen bewerkingen. Een inmiddels verwijderde gekozen planlaag geeft een duidelijke herstelmelding.

Drie verse solvermetingen per versie geven een mediane rekentijd van **25,124 naar 20,173 seconden: 19,7% korter**. Alle toewijzingen, afstanden, knoopeigenaars, kandidaatkeuzes en beslismeldingen zijn exact gelijk. Dit meet de solver; invoer, kaarten en exports vallen buiten die tijd. De volledige clusteringfase vanaf voorbereide invoer duurt **59,231 seconden met v1.33.14**, tegenover **52,796 en 54,174 seconden met v1.33.15**: gemiddeld 9,7% korter, met exact dezelfde 15 resultaattabellen en kaartpixels. Deze volledige QGIS-tests gebruiken lokale vectorachtergronden, zonder online kaartdownloads. De resultaten en herhaaltests staan in [de testverantwoording voor 1.33.15](USABILITY_1_33_15.md).

**Nieuw in 1.33.14:** sneller kandidaatstations beoordelen bij compacte clusteringen, met aantallen afgeronde controles tijdens het zoeken. Selecteren in de clustereditor leest verborgen voorbereidingslagen niet meer opnieuw in. Een selectie die al bij het doelstation hoort krijgt duidelijke uitleg. Een actieve berekening blijft zichtbaar en kan niet door een tweede start worden doorkruist. Herhaald opslaan hergebruikt een ongewijzigd plangebied; gewijzigde vlakken of selecties krijgen een nieuwe kopie. Beschadigde kaarttegels worden opnieuw opgehaald. Zie [de herhaaltests, prestatiemeting en controle van de uitvoer](USABILITY_1_33_14.md).

De eerdere meetronde voor v1.33.14 gaf voor de volledige clusteringfase vanaf dezelfde voorbereide Den Dungen-invoer **185,90 seconden met v1.33.13** en **101,82 en 85,98 seconden met v1.33.14**. Beide nieuwe runs leverden exact dezelfde **15 resultaattabellen en 600dpi-kaartpixels**. De losse solver daalde van **127,73 naar 36,44 seconden**. Daarnaast slaagden vier echte bewerkingsgevallen, drie verplaatsingen met exact terugdraaien in hetzelfde project, tien identieke plangebiedopslagen en drie ontwerpstroomberekeningen met een gewijzigde tabel en terugzetten. De volledige Desktop-applicatie kon in deze omgeving niet starten, ook zonder plugin; native PyQGIS/Qt en de plugin-ZIP zijn wel gecontroleerd.

**Nieuw in 1.33.13:** sneller automatisch clusteren, sneller ontwerpstroom berekenen en minder onnodige tekenacties bij de overzichtskaart. De volledige Den Dungen-clustering vanaf voorbereide invoer daalt van **289,02 naar 95,28 seconden (67,0% korter)**, met exact dezelfde 324 opgeslagen achtergrondtegels. Alle 15 resultaattabellen en de kaartpixels zijn gelijk. De losse clusteringberekening daalt van **141,63 naar 67,41 seconden** en de mediaan van de ontwerpstroomberekening inclusief opslaan van **0,98 naar 0,50 seconde**. De kaart behoudt 600 dpi. Verplaatste aansluitingen en verschillende coördinatenstelsels worden correct gekoppeld; annulering en schrijffouten worden niet meer als een afgeronde berekening gemeld. De volledige verwerking, meetopzet en beperkingen staan in [de prestatie- en validatieverantwoording](PERFORMANCE_1_33_13.md).

**Nieuw in 1.33.12:** aansluitingen overzetten met **Sleuven en routes automatisch aanpassen** standaard aan. De bron- en doelroutes worden gezamenlijk opnieuw verdeeld; waar nodig zoekt de plugin ook een andere route voor betrokken buurclusters. Een blokkade toont de regel, oorzaak, locatie en herstelactie, met **Toon probleem op kaart** en waar mogelijk **Toch toepassen…**. Bewuste uitzonderingen blijven zichtbaar na heropenen. De vier resultaatlagen worden samen opgeslagen, met behoud van undo. [Werkwijze en codecontrole](CLUSTER_EDITING_1_33_12.md) · [Echte Den Dungen-tests](DEN_DUNGEN_CLUSTER_EDITING_VALIDATION.md).

Selecteer aansluitingen, kies het doelstation en laat automatisch aanpassen aanstaan. De plugin gebruikt bestaande sleuven en verandert alleen de gekozen aansluitingstoewijzingen. Bij een blokkade kun je de probleemplek bekijken, de genoemde oorzaak herstellen of uitsluitend de getoonde regel bewust uitzonderen. Een ontbrekende fysieke netwerkverbinding vraagt om een echte herstelsleuf of een ander bereikbaar station.

**Nieuw in 1.33.11:** de zelfstandige stationskoppeling uit DXF/LS-schema is verwijderd. De Lovion-macro blokkeert niet meer op OCR-herkenning van het net ingevoerde stationsnummer. De codecontrole herstelt daarnaast fouten bij Scope-opslag, projectwissels, sleuven in verschillende coördinatenstelsels, CSV-invoer en afgebroken workflowopslag. [Codecontrole en validatie](PLUGIN_REVIEW_1_33_11.md).

**Nieuw in 1.33.10:** sleuven vóór clustering tekenen en opslaan; de Scope vooraf bewerken met behoud van dezelfde opmaak en kleuren na clustering; buitenstations omkeerbaar verbergen; een aparte buurtgrens naast de scope tonen. Volledig doorgerekend met de Den Dungen-testbestanden in QGIS 3.40.6. [Testverantwoording](DEN_DUNGEN_SCOPE_INTEGRATION.md).

**Nieuw in 1.33.9:** het Scope-stationsoverzicht volgt de clustering-layout met volledig gekleurde pastelrijen en de kolommen Nr, Station, kVA, Aantal, Belast A, Max A en Benut %. De waarden volgen de oorspronkelijke stationskoppelingen en de Scope-momentopname. [Wijzigingen](ls_netontwerp_wizard/RELEASE_NOTES.md).

**Nieuw in 1.33.8:** bij elk bestaand station in de Scope staan de trafocapaciteit in kVA op de kaart en in het stationsoverzicht. De eerdere clustering- en projectherstelfixes blijven behouden. [Wijzigingen](ls_netontwerp_wizard/RELEASE_NOTES.md).

**Nieuw in 1.33.6:** Onder **Geavanceerde opties → Ontwerpstroomtabellen** wisselt de editor mee met je gekozen ontwerpstroomkader (**2.0, 3.0 of 3.2**). Ieder kader heeft afzonderlijke bewerkbare regels en eigen opslag. Per tabel en per kader kun je de oorspronkelijke waarden terugzetten. Kader 2.0 heeft nu aparte tabellen voor woningprofielen, trafo/kabel-verbruik en -opwek, zakelijk, gasadvies, straatmeubilair, laadpunten, stijgleidingen en de aanvullende ampèrestaffel. De gewijzigde waarden worden gebruikt bij de volgende ontwerpstroomberekening; oude projecten kunnen bestaande tabellen overnemen. [Details en validatie](ls_netontwerp_wizard/RELEASE_NOTES.md).

**Nieuw in 1.33.5:** het venster **Automatische clustering – instellingen** past zich aan de breedte aan: langere waarschuwingen en checkboxteksten breken af, velden en knoppen worden herschikt, en horizontaal scrollen is niet meer nodig. De gedeelde formulieropmaak volgt smallere vensters beter. **Scope** kiest nu duidelijkere kleuren voor geografisch naburige stationsgroepen, terwijl stations, aansluitingbollen en tabelvakjes dezelfde groepskleur blijven gebruiken. Bestaande Scope-projecten krijgen een eenmalige stijlcorrectie zonder ontwerpgegevens te veranderen. [Details en validatie](ls_netontwerp_wizard/RELEASE_NOTES.md).

**Hersteld in 1.33.4:** Scope toont de ontwerpstroom in de aansluitbol, met dezelfde plaatsing en schaal als het clusteringoverzicht. Eerder opgeslagen standaard Scope-labels worden automatisch bijgewerkt. De geavanceerde clusterbewerkingen blijven volledig bereikbaar en de voortgangsbalk blijft onder het dashboard bij uitklappen, scrollen en vensterverkleining. [Wijzigingen, controles en installatie](ls_netontwerp_wizard/RELEASE_NOTES.md).

**Nieuw in 1.33.3:** uitgebreid automatisch ontwerpstroomherstel voor Kader 2.0, met eigen gaswaarden per aansluiting en afzonderlijke trafo-/kabelberekeningen. Straatmeubilair zonder doorlaat gebruikt zichtbaar het laagste 3×25 A-profiel (5,8 A trafo/kabel, 0 A opwek); de gecontroleerde lijst van 103 nulwaarden wordt volledig ingevuld. De herstelvensters zijn groter en verstelbaar. De clustereditor toont duidelijke meldingen zonder overlappende tekst. Scope heeft leesbare ontwerpstroomlabels en bestaande stations; beide overzichtslayouts tonen één legenda-item **Aansluitingen**. [Release 1.33.3](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.3).

**Nieuw in 1.33.2:** Kader 2.0 gebruikt nu óók het aparte **gasadvies voor trafo en LS-kabel** uit de twee afbeeldingen naast `Ontwerpstroom_trafo`. Kleinzakelijk met een lagere/onbekende doorlaat krijgt automatisch **toekomstig 3×25 A** als minimumstaffel (8,7 A voor gasadvies); woningen blijven t/m **3×40 A** huishoudelijk. Het gas is weer te kiezen in de correctiepagina. Kader 3.2 en de vorige clusteringfixes zijn onveranderd. [Volledige gasstaffel en vergelijking](KADER_20_VS_32.md).

**Nieuw in 1.33.1:** Kader **3.1** heet nu **3.2**, maar **geen enkele bestaande 3.1-ontwerpstroomwaarde is gewijzigd**. Kader **2.0** gebruikt nu verplicht een **toekomstige** aansluitwaarde voor kleinzakelijk/grootverbruik, zonder gascorrectie; ontbrekende toekomstwaarden worden 0 A met waarschuwing en zijn via de ontwerpstroomcorrectie vast te leggen. In die correctie kun je ook Kader-2.0-verwarmingstype 1–4 instellen. [Uitgebreide Excelvergelijking 2.0/3.2](KADER_20_VS_32.md).

**Nieuw in 1.33.0:** selecteer **Kader 2.0** naast 3.0/3.1 voor de exacte Excel 2.0-trafo- en kabelwaarden voor woningen, opwek, toekomstige kleinzakelijke/grootzakelijke aansluitingen, laadpunten en straatmeubilair. KaderType toont de uitgangspunten en waarschuwingen. Automatisch clusteren gaat direct via de kabelverbonden Voronoi-methode; bestaande stations gebruiken KVA/Max_A en de getekende routes volgen exacte sleufcoördinaten. [Vergelijking, aannames en tests](KADER_20_VALIDATION.md).\n\n**Hersteld in 1.32.1:** de clustereditor toont één leesbare voortgangsbalk met losse staptekst; stationsbenutting is gewone tekst. De controlegroep groeit mee, annuleren blijft leesbaar onderaan en lagen vernieuwen staat onder Geavanceerd. Gecontroleerd in rust- en rekenstand op twee venstergroottes.

**Nieuw in 1.32.0:** gecontroleerd herstel van losse gebiedsfragmenten, één automatische kabel-Voronoi-herstelpoging bij exclaves en blijvende exacte foutgeometrie. Nieuwe kandidaten met meerdere belaste hoofdkabelrichtingen. Gerichte Den Dungen-terugvalproef slaagt voor 1.928 aansluitingen en 14 nieuwe stations; buitenroutes stonden in deze proef aan. Geen garantie op optimale stationsplaatsing of foutloos resultaat voor iedere dataset. [Validatie en beperkingen](GEOMETRY_RECOVERY_VALIDATION.md).

**Hersteld in 1.31.2:** de uitgeklapte geavanceerde clusterknoppen overlappen niet meer. Dashboard en kaart groeien mee en blijven scrollbaar. Negen knoppen zijn op twee venstergroottes op leesbaarheid en bereikbaarheid gecontroleerd. De experimentele knooppuntplaatsing is nog niet volledig gevalideerd en zit niet in deze UI-herstelrelease.

**Nieuw in 1.31.1:** exact kleinere optimalisatiemodellen en vooraf overslaan van rekenkundig onmogelijke benuttingsniveaus. Bij Den Dungen krimpt het eerste model met 56%; de totale versnelfactor is nog niet vastgesteld. Capaciteits- en routevoorwaarden blijven behouden. [Tests en meting](CLUSTER_SPEED_VALIDATION.md).

**Nieuw in 1.31.0:** buitenroutes standaard uit, herstelknoppen bij een netwerkfout met apart opgeslagen verbindingssleuven binnen het plangebied, bronstation → doelstation op de kaart en overige clusteracties achter Geavanceerd. Herstelt numeriek losgeraakte interne stationsverbindingen en controleert of een nieuw kabelgebied door bestaande capaciteit kan worden overgenomen. Gerichte QGIS-tests slagen; de volledige Den Dungen-herberekening is nog niet afgerond. [Gebruik en testbeperkingen](NETWORK_REPAIR_VALIDATION.md).

De zelfstandige schemastationskoppeling uit versies 1.28–1.30 is vanaf **1.33.11 verwijderd**. Historische proeven blijven beschikbaar: [LS-schema](SCHEMA_LINK_VALIDATION.md), [LS/OV](LS_OV_LINK_VALIDATION.md) en [DXF](DXF_SCHEMA_VALIDATION.md).

**Hersteld in 1.28.1:** bestaande stations zonder bekend trafovermogen blijven zichtbaar in de ontwerpstroomcontrole. Zo was 044.532 wel geïmporteerd, maar door het capaciteitsfilter van de kaartstijl onzichtbaar. Stations met onbekende capaciteit krijgen nu een oranje symbool en een leesbaar label. Het vermogen en `Max_A` blijven NULL; er wordt geen capaciteit verzonnen. De stijl van bestaande gegenereerde werkprojecten wordt bijgewerkt. [Validatie](UNKNOWN_STATION_CAPACITY_VALIDATION.md).

**Nieuw in 1.27.3:** Vaartbroek zonder plangebied slaagt nu volledig: 4.266 aansluitingen, 24 bestaande en 41 nieuwe stations, langste route 762,16 m bij een grens van 850 m. Automatisch herstel gebruikt de werkelijke route-, capaciteits- en stationswortelknelpunten; vastlopende belastingverschuivingen krijgen een nieuwe kandidaatcontrole. Smalle overlapvlakken worden op hun volledige oppervlakte beoordeeld om fouten door één afgerond meetpunt te voorkomen. [Resultaat en testverantwoording](VAARTBROEK_VALIDATION.md).

**Nieuw in 1.27.2:** herstel van overlappende grensstroken bij kabelverbonden clustergebieden. Alleen betwiste grensvlakken worden verdeeld aan de hand van de echte kabels, aansluitverbindingen en stations. Den Dungen is volledig doorgerekend met plangebied en buitenroutes: 1.985 aansluitingen, 16 bestaande en 18 nieuwe stations, langste route 642,81 m bij een grens van 850 m. Dekking, capaciteit, routes en bewerkbare QGIS-projecten zijn gecontroleerd. [Testverantwoording en beperkingen](DEN_DUNGEN_VALIDATION.md).

**Nieuw in 1.27.1:** in **3a. Automatische clustering** staat ‘Kabels buiten het plangebied gebruiken om aansluitingen binnen het plangebied te bereiken’ standaard aan. De volledige buitenroute telt mee voor de maximale kabellengte. Aansluitingen/stations volgen het gekozen plangebiedfilter; nieuwe stations en clustergebieden blijven binnen het gebied. De keuze wordt opgeslagen en blijft ook bij latere clustercorrecties behouden. [Gebruik en validatie](EXTERNAL_PLAN_ROUTES_VALIDATION.md).

**Nieuw in 1.27.0:** zelf nieuwbouwaansluitingen op de kaart plaatsen zonder BAG-object via **1.3. Nieuwbouw**, **4i. Ontwerpstroom na clustering aanpassen**, gerichte foutuitleg en blijvende controleprojecten, herstelde herhaalpogingen zonder plangebied en behoud van een berekend ontwerp bij fouten in kaart-/layoutexport. [Gebruik en testverantwoording](CLUSTER_RECOVERY_VALIDATION.md).

De eerdere Vaartbroek-beperking uit v1.27.0 is in v1.27.3 opgelost en met een volledige berekening gecontroleerd. Als een ander ontwerp nog vastloopt, blijven de diagnose en het controleproject beschikbaar; een mislukte berekening wordt niet als geslaagd ontwerp gemeld.

Nieuw in het echte gekleurde dashboard: **4e capaciteit aanpassen**, **4f clusters samenvoegen**, **4g splitsen met extra station op een sleufknoop** en **4h controles/herberekenen**. Alle wijzigingen lopen via de gecontroleerde wachtrij met gezamenlijk toepassen en undo. De oorspronkelijke 4a–4d blijven beschikbaar.

Zie het [uitvoeringsplan](CLUSTER_EDITING_PLAN.md), [de volledige implementatie en testverantwoording](CLUSTER_EDITING_VALIDATION.md) en [de releasebeschrijving](ls_netontwerp_wizard/RELEASE_NOTES.md). Getest met echte PyQGIS/Qt-widgets en rekenprocessen in QGIS 4.2.3 op representatieve testnetten. Een handmatige volledige QGIS Desktop-productietest en QGIS 3-test zijn niet uitgevoerd.

Installeer de ZIP via **Plugins → Plugins beheren en installeren → Installeren vanuit ZIP** en herstart QGIS.

- **Clustering aanpassen (4a):** zet meerdere wijzigingen klaar, controleer capaciteit en routes en pas de hele wachtrij gezamenlijk toe. De gebieden worden één keer opgebouwd; het kabelnet wordt binnen de batch hergebruikt.
- **Stationsbeheer:** laat nieuwe stations vervallen of markeer bestaande stations als ‘Te verwijderen’. Verplaats de aansluitingen naar één gekozen station of laat een geldige herverdeling zoeken. Bescherm stations tegen verwijderen en neem beschermde nieuwe stations mee bij een volgende berekening. Bestaande brongegevens blijven behouden; een aparte laag toont te verwijderen stations. Stationskeuzes en uitsluitingsstralen blijven in het project bewaard.
- **Terugzetten:** de laatste toepassing kan inclusief verwijderde stations, gebieden, routes en stationskeuzes ongedaan gemaakt worden, ook na opnieuw openen. De vier resultaatlagen worden gezamenlijk opgeslagen; een schrijffout draait de databasewijzigingen terug.
- **Mooie clustergebieden (6):** voer de knop herhaaldelijk uit en wissel tussen minimale vertices met schuine grenzen en rechte blokken. Elke poging gebruikt de oorspronkelijke gebieden als basis en bewaart het vorige goede resultaat bij een fout.
- **Plangebied tekenen:** teken via ‘Tekenen…’ direct een vlak op de kaart. De plugin slaat de laag op en vult het bestand automatisch in.
- **Stroom aanpassen:** overschrijft de bestaande stroomvelden zonder nieuwe Herstel-kolommen. De gekozen instellingen worden in het project bewaard.
- **Import en layouts:** reparaties voor lagen die op een netwerkschijf niet werden gevonden, de QGIS-omgeving van het projectproces en het dubbele HTML-kader met WebKit-melding in de Scope-layout. De plugin herstelt dat laatste ook bij het openen van bestaande projecten.

Getest met QGIS 4.2.3: volledige batchbewerkingen, automatische herverdeling, bescherming en capaciteit, annuleren, terugdraaien bij schrijffouten, exact herstel na opnieuw openen, herhaald wisselen van gebiedsvorm, klassieke correcties, tekenen van een plangebied en verwijderen van het dubbele Scope-kader. De compatibiliteitscode voor QGIS 3 is behouden; QGIS 3 is niet afzonderlijk uitgevoerd.

De bestaande GitHub Actions-workflow bouwt bij een versiewijziging een release-ZIP met uitsluitend de map `ls_netontwerp_wizard/`, zonder Python-cachebestanden.

## Eerdere versie: handmatig herverdelen en eigen clusters maken (1.24.0)

Gebruik **4a. Aansluitingen herverdelen** om een bestaande clustering aan te passen, of **4b. Eigen cluster met station maken** om aansluitingen af te splitsen naar een nieuw station. Beide openen dezelfde begeleide editor:

1. Selecteer aansluitingen op de kaart, teken een selectie of kies een heel bestaand cluster.
2. Kies verplaatsen, een nieuw cluster maken of hele clusters samenvoegen. Zoek het doelstation op naam of kies het op de kaart. Nieuwe stations beginnen op 630 kVA; de locatie kan automatisch op een kabel worden voorgesteld of zelf op de kaart worden gekozen.
3. Controleer het aantal aansluitingen, de toegevoegde ontwerpstroom en de resterende stationscapaciteit. De uitvoerknop blijft onderaan zichtbaar tijdens het scrollen.

Samenvoegen neemt alle aansluitingen van de gekozen bronclusters mee en verwijdert hun stations na een geslaagde correctie. De vier bestaande veiligheidscontroles staan standaard aan en zijn bereikbaar onder **Geavanceerde instellingen en veiligheidscontroles**. De bestaande rekenengine werkt routes, statistieken, clustergebieden en layouts bij en maakt herstelkopieën. Tijdens de berekening zijn voortgang en annulering beschikbaar; annuleren wordt uitgeschakeld zodra het opslaan begint. Na een geslaagde wijziging worden de kaartselecties gewist. **Vorige selectie terughalen** haalt de laatste gebruikte aansluitingen terug; deze knop draait geen wijziging terug.

Gebruik **3b. Handmatige clustering maken** om vóór de berekening een eigen H-xx-indeling vast te leggen. Maak clusters, voeg aansluitingen toe aan een bestaand handmatig cluster of wis hun handmatige toewijzing. Als alleen het plangebied wordt berekend, telt de voortgang uitsluitend aansluitingen binnen dat gebied. Buiten het plangebied geselecteerde aansluitingen worden overgeslagen. Zodra alle relevante aansluitingen zijn ingedeeld, wordt **Handmatige clustering uitvoeren** beschikbaar. De editor heropent de bronlagen ook wanneer een resultaatproject is geladen.

Validatie: echte QGIS 4.2.3-widgetacties; echte correcties voor verplaatsen, nieuwe clusters en samenvoegen; voorbereiding, toewijzen en wissen binnen een plangebied; capaciteit, 630 kVA, dubbele namen, annulering en foutafhandeling; bestaande headless-, navigatie- en clustercorrectietests. De Qt-compatibiliteitscode voor QGIS 3 is behouden; deze versie is lokaal niet afzonderlijk uitgevoerd.

