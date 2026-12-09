# LS Netontwerp Wizard v1.33.13

## Sneller automatisch clusteren

De plugin hergebruikt berekende netwerkafstanden wanneer tijdens het zoeken andere kandidaatstations of aansluitingen worden bekeken. Daardoor hoeft dezelfde routeberekening niet telkens opnieuw te worden uitgevoerd. De bronafstandscache en compacte terugvalcache hebben afzonderlijke grenzen van 128 en 64 MiB. Dit zijn grenzen aan de cache-inhoud; de rest van de berekening gebruikt daarnaast geheugen.

De vergelijking met v1.33.12 gebruikt dezelfde echte Den Dungen-invoer: **2.763 aansluitingen, 49.084 netwerkknooppunten en vier rekenthreads**. De clusteringberekening daalt van **141,63 naar 67,41 seconden: 52,4% minder tijd**. Alle toedelingen, gekozen nieuwe stations, knoopeigendom en routeafstanden blijven exact gelijk. Capaciteit, maximale routelengte en de bestaande zoekregels blijven van toepassing.

De **volledige clustering vanaf voorbereide invoer**, inclusief kaart- en projectopbouw, daalt in de gecontroleerde proef van **289,02 naar 95,28 seconden: 67,0% minder tijd**. Beide versies gebruiken vóór en na exact dezelfde **324 opgeslagen OSM-tegels**, dezelfde invoer en instellingen. Alle **15 resultaat-tabellen** zijn exact gelijk; de **8.823 × 6.583 kaartpixels op 600 dpi** zijn identiek. De PDF's zijn leesbaar en de QGIS-projectlagen en beide layouts zijn geldig. De onafhankelijke netwerkcontrole vindt voor alle aansluitingen een verbinding met het eigen station, zonder gedeelde route of route buiten het sleuvennet.

De cache controleert ook wijzigingen aan het netwerk. Gewijzigde kabelkosten of verbindingen maken eerder berekende afstanden ongeldig; nieuwe berekeningen gebruiken dan opnieuw het actuele netwerk.

## Sneller ontwerpstroom berekenen

De lokale pandgeometrie wordt eenmaal ingelezen en ruimtelijk geïndexeerd. De plugin behoudt de volgorde van exact pandcontact en daarna de bestaande zoekbuffer van één meter. Herhaalde combinaties van gebruiksdoel en woningtype delen binnen dezelfde berekening hun regeluitkomst. Gewijzigde ontwerpstroomtabellen worden bij een nieuwe berekening opnieuw ingelezen.

Drie afwisselende metingen per versie op de 2.763 echte aansluitingen geven een mediaan van **0,98 naar 0,50 seconde: 48,8% minder tijd**, inclusief het wegschrijven van de ontwerpstroomlaag. Alle velden, FIDs, attributen en geometrieën zijn exact gelijk. Deze deelmeting omvat geen BAG-download, woningtypeclassificatie of layoutopbouw.

De volledige voorbereiding is daarnaast uitgevoerd met een nieuwe echte PDOK-respons van **6.032 panden inclusief buurbuffer**. Bij hergebruik van precies dezelfde ruwe brongegevens duurt XML/Excel-import, woningclassificatie, ontwerpstroom en Scope-opbouw **8,07 seconden oud en 7,90 seconden nieuw**. Import neemt hier het grootste deel van de tijd in; voor deze totale voorbereiding wordt daarom geen grote versnelling geclaimd. Alle importgegevens, 2.763 ontwerpstroomrijen en 5.709 geclassificeerde panden zijn inhoudelijk gelijk.

Het zoekgebied volgt de actuele aansluitgeometrie, ook wanneer QGIS na een bewerking nog een oude laagbegrenzing meldt. Verschillende coördinatenstelsels worden omgerekend; de zoekafstand blijft één meter. De brongeometrieën blijven behouden.

## Snellere kaartopbouw en betrouwbare afronding

- Tijdens het samenstellen van de overzichtskaart wordt de volledige kaart niet meer na iedere laag opnieuw getekend. De expliciete tekenstappen voor kaartkader en legenda en de uiteindelijke export blijven aanwezig. De uitvoer behoudt **600 dpi**, achtergrond, kleuren, labels en stationstabel.
- Voortgangsverversing van de interface wordt begrensd; actuele native Processing-voortgang, berichten en de eindmelding blijven beschikbaar. Informatieberichten zetten de voortgangsbalk niet meer terug naar het begin van de stap.
- Annulering, mislukte tegelberekeningen en fouten bij het schrijven of definitief opslaan van BAG-/ontwerpstroomresultaten geven een duidelijke fout. Een onvolledig resultaat wordt niet meer als succesvol afgerond gemeld.

## Tests en meetgrenzen

Getest met echte **QGIS 3.40.6/PyQGIS en Qt**, plus de Den Dungen-testbestanden. Nieuwe regressies controleren netwerkcachehergebruik en -ongeldigheid, parallelle aanvragen, ruimtelijke pandkoppeling, aangepaste en onbekende aantallen aansluitingen, annulering, schrijffouten, voortgang en identieke kaartpixels. De bestaande Kader-, gas- en keuzeregels blijven onder regressiecontrole.

De afzonderlijke berekeningstijden hierboven zijn geen belofte voor de volledige doorlooptijd op iedere computer. Downloads, datasetgrootte, beschikbare rekenkracht en exportkosten tellen afzonderlijk mee. De native tests draaien met Qt buiten beeld; een handmatige Windows/Citrix Desktop-test en een QGIS 4-test zijn voor deze release niet uitgevoerd.

[Volledige Den Dungen-meting, uitvoervergelijking en reproduceerbare testcommando's](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.13/PERFORMANCE_1_33_13.md)

De automatische sleufaanpassing en regeluitleg bij clusterwijzigingen, de Scope-voorbereiding met aparte buurtgrens, de verwijderde DXF-schemastationskoppeling en de Lovion-fix blijven aanwezig.

## Installatie

Download **ls_netontwerp_wizard-1.33.13.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.12](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.12)
