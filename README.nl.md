# ETZone (Nederlands)

[English README](README.md)

Home Assistant-integratie (Marketplace / HACS custom repository) die een **Remeha eTwist** combineert met
**tado slimme radiatorknoppen** voor zoneregeling. Alles stel je in via de interface.

> **Status: niet getest op een echte installatie.** Geschreven zonder toegang tot Home Assistant,
> Remeha of tado. Begin met alleen de zone-schakelaars en houd de brug uit.

## Wat het doet
- Per gekozen radiatorknop: een schakelaar **Zone ...** en een getal **Doel ...**.
  Zone aan → tado-knop op *heat* met het doel. Zone uit → knop *off*.
- **Warmtevraag zones** (binary sensor): aan zodra een ingeschakelde kamer meer dan de hysterese
  onder doel zit; blijft aan tot het doel is gehaald, met in- en uitschakelvertraging.
- **Warmtevraag-brug** (schakelaar): bij warmtevraag zet de integratie het eTwist-setpoint tijdelijk op
  *kamertemperatuur eTwist + boost* (maximaal het ingestelde maximum, nooit lager dan het oorspronkelijke
  setpoint). Is de vraag weg, dan zet hij het oorspronkelijke setpoint terug. Dat setpoint wordt bewaard,
  ook na een herstart. Zonder brug raakt de integratie de eTwist niet aan.
- **Zoneregeling actief** (hoofdschakelaar, standaard uit): zolang die uit staat, wordt er niets naar
  tado of de eTwist geschreven.

## Vereisten
- eTwist als enige regelaar op de ketel (tado-thermostaat weg), via de HA-integratie
  [remeha_home](https://github.com/msvisser/remeha_home) (geeft een `climate`-entiteit).
- De tado-integratie in HA met de radiatorknoppen (`climate`-entiteiten).
- Home Assistant 2024.12 of nieuwer (de Marketplace vraagt 2026.11 of nieuwer; oudere versies gebruiken HACS).

## Installeren

### Home Assistant Marketplace (2026.11 of nieuwer)
1. Open **Instellingen → Marketplace**, accepteer de risicomelding en kies **Add from link** (rechtsboven; de Nederlandse knoptekst kan afwijken).
2. Vul bij **GitHub link** `Wunterslauss/ETZone` in en kies **Add**. Home Assistant vraagt om een GitHub-verbinding (apparaatlogin, alleen leesrechten op publieke repo's).
3. Open de ETZone-pagina en kies **Install**. Is een herstart nodig, gebruik dan de reparatie onder Instellingen → Systeem → Reparaties.
4. Instellingen → Apparaten en services → Integratie toevoegen → *ETZone*.
5. Kies de eTwist en de radiatorknoppen. Onder *Configureren* pas je hysterese, boost, maximaal setpoint, vertragingen, de minimale tijd tussen eTwist-wijzigingen en het overnemen van tado-wijzigingen aan.

### Oudere Home Assistant met HACS
HACS → ⋮ → *Custom repositories* → `https://github.com/Wunterslauss/ETZone`, categorie *Integration*, download *ETZone*, herstart en ga verder bij stap 4.

Repository: https://github.com/Wunterslauss/ETZone

## Veilig testen
1. Laat *Zoneregeling actief* uit; controleer of de sensor **Warmtevraag zones** klopt.
2. Zet *Zoneregeling actief* aan, brug uit: kijk of de tado-knoppen de doelen volgen.
3. Test handmatig in Ontwikkelhulpmiddelen → Acties of `climate.set_temperature` op je eTwist werkt
   en of het zijn schema overschrijft. **Dit weet ik niet zeker.**
4. Zet de brug pas daarna aan en volg een dag lang ketel- en warmtepompgedrag.

## Beperkingen
- Remeha Home en tado zijn cloud-API's. Daarom schrijft de integratie alleen bij een echt verschil
  en met een minimale tijd tussen eTwist-wijzigingen.
- Synchronisatie werkt twee kanten op: een wijziging in de tado-app of op een thermostaatkaart wordt overgenomen in de zoneschakelaar en het doel (optie *Wijzigingen uit de tado-app of een thermostaatkaart overnemen*, standaard aan). Met de optie uit wordt zo'n wijziging bij de volgende synchronisatie
  (elke 30 minuten of bij wijziging van zone/doel) teruggezet.
- Bij een hybride systeem bepaalt Remeha of de warmtepomp of de ketel draait. Een hoger
  eTwist-setpoint kan het gasverbruik beïnvloeden.
- Kamers die je uit de lijst haalt laten oude entiteiten achter; verwijder die handmatig.

## Tests
```powershell
pip install -r requirements_test.txt
pytest tests
```
Op Windows past `tests/conftest.py` de socket-blokkade van pytest-socket aan, omdat asyncio daar een lokaal socketpaar nodig heeft.

## Licentie

MIT, zie [LICENSE](LICENSE).
