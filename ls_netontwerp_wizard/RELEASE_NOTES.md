# LS Netontwerp Wizard v1.33.14

## Sneller clusteren met zichtbare voortgang

De controles van kandidaatstations gebruiken bij compacte afstandsmatrices één rekenthread. De vele korte Python/NumPy-bewerkingen blijken in deze stap sneller na elkaar dan met voortdurend wisselende threads. Grotere matrices behouden de parallelle uitvoering, binnen het ingestelde QGIS-threadbudget. De zoekvolgorde, capaciteitsgrenzen, maximale routelengtes, stationstoedelingen en rekenregels blijven behouden.

Tijdens de zoekstap toont de plugin hoeveel kandidaatcontroles zijn afgerond. Dit is werkelijke voortgang van de controles, geen geschatte resterende tijd.

De gecontroleerde Den Dungen-proef gebruikt dezelfde 2.763 aansluitingen, instellingen, vier toegestane rekenthreads en 324 opgeslagen achtergrondtegels:

| Onderdeel | v1.33.13 | v1.33.14 |
|---|---:|---:|
| Losse clusteringberekening | 127,73 s | 36,44 s |
| Clusteringfase inclusief kaart, layouts en project | 185,90 s | 101,82 s; herhaling 85,98 s |

De losse berekening kost 71,5% minder tijd. De twee volledige nieuwe runs kosten ongeveer 45–54% minder tijd dan de referentierun. Alle 15 resultaattabellen en de 8.823 × 6.583 kaartpixels op 600 dpi zijn exact gelijk. Deze volledige clusteringfase begint bij reeds voorbereide invoer; XML/Excel-import, BAG-downloads en ontwerpstroomvoorbereiding vallen buiten deze tijdvergelijking.

De volledige vergelijking met v1.33.13, de identieke uitvoer en de herhaalmetingen staan in [de testverantwoording](https://github.com/LukaStuurman/Techbase-GEN-plugin/blob/v1.33.14/USABILITY_1_33_14.md).

## Makkelijker selecteren en overzetten

Selecteren in een berekend project leest de verborgen voorbereidingslagen niet meer opnieuw in. In de proef met een eerder voorbereide bronlaag naast de resultaatlagen veroorzaakten tien selectiewijzigingen dertig onnodige volledige bronlezingen; dat zijn er nu nul. De zichtbare selectie, stroom en doelcapaciteit worden wel bijgewerkt.

Als alle geselecteerde aansluitingen al bij het gekozen doelstation horen, staat er nu duidelijk **Geen verplaatsing nodig**, met uitleg hoe je verder kunt. Bij een gemengde selectie wordt aangegeven hoeveel aansluitingen al bij het doelstation horen en hoeveel werkelijk worden overgezet.

Tijdens voorbereiding, automatische of handmatige clustering, projectherstel en een actieve clusterbewerking blijven het venster en de voortgang zichtbaar, ook na Escape of de sluitknop. Tijdens het rekenen kun je de stopknop gebruiken; tijdens het definitief opslaan wacht je tot de bewerking is afgerond. Een tweede start, wijzigingen in de plugininstellingen of Home-navigatie kunnen de actieve workflow niet doorkruisen. Na succes, een fout of annulering wordt de bediening hersteld.

## Instellingen opnieuw opslaan zonder dubbele plangebieden

Een ongewijzigd plangebied wordt bij opnieuw opslaan hergebruikt. Zowel de gekozen broninhoud als de opgeslagen geometrieën en attributen worden gecontroleerd. Een andere selectie of gewijzigde vlakken krijgen een nieuwe kopie; bestaande bestanden en bronlagen blijven behouden. De keuze blijft bruikbaar nadat het QGIS-project opnieuw is geopend.

Een lege vlakkenselectie geeft direct aan dat je vlakken moet selecteren of **Alleen geselecteerde vlakken** kunt uitzetten. Een onbruikbare ontwerpstroomkolom wordt vóór de clustering gemeld, met een herstelactie. Nederlandse stroomwaarden in tekstkolommen, zoals `7,5`, blijven toegestaan.

## Herstel van de kaartachtergrond

Beschadigde opgeslagen OpenStreetMap-tegels worden opnieuw opgehaald. Downloads worden pas bewaard wanneer de volledige tegel leesbaar is; het vervangen gebeurt via een tijdelijk bestand. Een mislukte download kan daardoor geen blijvend beschadigde tegel achterlaten. Bij een volle of niet-schrijfbare cache kan een geldig opgehaalde tegel nog steeds voor de huidige kaart worden gebruikt.

Geldige opgeslagen tegels worden hergebruikt. Kaartinhoud, kleuren, resolutie en export op 600 dpi blijven behouden.

## Herhaaltests en grenzen

De tests gebruiken echte QGIS 3.40.6/PyQGIS en Qt, plus kopieën van de Den Dungen-testbestanden. De testverantwoording bevat de volledige clusteringvergelijking, herhaalde bewerkingen met undo, blokkades en bewuste uitzonderingen, opnieuw opslaan en openen, gewijzigde brongeometrie en ontwerpstroomcontroles. De oorspronkelijke invoerbestanden worden met inhoudshashes bewaakt.

Vier echte bewerkingsgevallen slagen: normaal overzetten, capaciteit met weigeren en bewust toestaan, een onbereikbare aansluiting en een gereserveerde sleufroute. Dezelfde geldige verhuizing is daarna driemaal in hetzelfde open project uitgevoerd en telkens exact teruggedraaid. Tien identieke plangebiedopslagen maken één kopie; een echte geometriewijziging maakt vervolgens een nieuwe kopie. Drie ontwerpstroomberekeningen gebruiken achtereenvolgens de oorspronkelijke huishoudentabel, een gewijzigde waarde en de oorspronkelijke tabel: na terugzetten zijn alle 2.763 uitvoerfeatures exact gelijk aan het begin. Alle 70 originele resultaat- en bronbestanden zijn ongewijzigd.

Native vensterproeven draaien onder Linux met Qt buiten beeld. Ook de uitgepakte plugin wordt met de echte PyQGIS-runtime geladen, inclusief provider, dashboard en algoritmen. De afzonderlijke QGIS Desktop-applicatie start in deze omgeving niet: een minimale proef zonder plugin faalt al vóór uitvoering van het testscript. Een volledige Desktop-sessie, handmatige Windows/Citrix-test en QGIS 4-test zijn daarom geen gevalideerde onderdelen van deze release. Runtijden hangen af van dataset, computer, downloads en exports. Een koude kaartdownload wordt apart vermeld en telt niet mee in de gecontroleerde snelheidsvergelijking.

De ontwerpstroomberekening gebruikt de verbeteringen uit v1.33.13; deze release introduceert daarvoor geen nieuwe rekenregels. Automatische sleufaanpassing, regeluitleg, Scope met buurtgrens, de verwijderde DXF-schemastationskoppeling en de Lovion-fix blijven behouden.

## Installatie

Download **ls_netontwerp_wizard-1.33.14.zip** en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.13](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.13)
