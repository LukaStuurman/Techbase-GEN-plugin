# LS Netontwerp Wizard v1.33.8

## Trafocapaciteit op Scope

- Elk bestaand station in de Scope-kaart toont onder de stationsnaam de capaciteit in kVA. Dezelfde waarde staat in de extra kolom **kVA** van het stationsoverzicht.
- De werk-Scope volgt de gekozen trafocapaciteitskolom en geldige handmatige capaciteitsoverrides. De definitieve Scope bewaart de capaciteit in haar eigen momentopname, ook voor stations die niet meer in de clustering worden gebruikt.
- Ontbrekende of ongeldige gekozen capaciteit wordt als onbekend weergegeven; oude KVA/Max_A-waarden mogen de expliciete keuze niet overschrijven.
- Een oud werkproject krijgt de capaciteit bij hervatten van de workflow; voor oude resultaatprojecten kan **Berekend project herstellen** worden gebruikt. Bij oudere resultaten zonder broninventaris zijn alleen nog aanwezige capaciteitsgegevens beschikbaar.
- De eerder herstelde clustering, stationstoewijzing en projectherstel blijven ongewijzigd.

## Installatie

Download de ZIP en installeer via **QGIS → Plugins → Plugins beheren en installeren → Installeren vanuit ZIP**. Herstart QGIS.

[Vorige release v1.33.7](https://github.com/LukaStuurman/Techbase-GEN-plugin/releases/tag/v1.33.7)
