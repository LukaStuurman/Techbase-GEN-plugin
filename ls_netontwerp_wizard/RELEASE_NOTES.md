# LS Netontwerp Wizard v1.33.9

## Stationsoverzicht in Scope

- Het stationsoverzicht gebruikt dezelfde tabelstijl als **Clustering overzicht**: grijze kop, dunne randen, Arial en een volledige pastelgekleurde rij per station.
- De rij gebruikt een lichte variant van de stationskleur op de Scope-kaart.
- De kolommen zijn **Nr, Station, kVA, Aantal, Belast A, Max A en Benut %**.
- Aantal en belasting volgen de oorspronkelijke Scope-stationskoppelingen, niet de nieuwe clusterverdeling. Max A wordt afgeleid uit de trafocapaciteit volgens dezelfde formule als de clustering; Benut % is de belasting ten opzichte van die maximale stroom.
- Ongekoppelde aansluitingen staan in een neutrale rij. Onbekende stroom- of capaciteitsgegevens worden niet ingevuld met verzonnen waarden.
- Bestaande automatisch gegenereerde Scope-tabellen worden bij het openen gemigreerd zonder de bevroren aansluitingen of stations te wijzigen. De eerdere kVA-kaartlabels blijven behouden.

## Validatie

De uitgebreide [GitHub-regressiecontrole](https://github.com/LukaStuurman/Techbase-GEN-plugin/actions/runs/45391150556) op de functionele wijzigingen is geslaagd, inclusief native QGIS Scope-, kleur-, clustering- en projecthersteltests. De releasecommit wijzigt daarnaast alleen het versienummer en documentatie.

De tests gebruiken testnetten en projectfixtures; geen nieuwe volledige berekening op actuele GEN-productiedata of afzonderlijke Windows/QGIS 4-test.

## Installatie

Download de ZIP en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.8](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.8) · [Pull request #36](https://github.com/LukaStuurman/Techbase-GEN-plugin/pull/36)
