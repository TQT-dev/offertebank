# Ontwerp: geautomatiseerde offerte-database

Datum: 15 juli 2026  
Status: goedgekeurd ontwerp, gereed voor implementatieplanning

## 1. Doel

De applicatie verzamelt, structureert en publiceert zoveel mogelijk offertes uit de openbare subreddit `r/Offertes`. Bezoekers kunnen offertes zoeken, filteren en vergelijken op categorie, onderdelen, eigenschappen, prijs, datum en locatie.

De eerste versie draait lokaal en is persoonlijk en niet-commercieel. De architectuur blijft geschikt voor latere publieke en commerciële uitbreiding. Commercieel gebruik, advertenties, abonnementen of betaalde functies worden pas toegevoegd nadat de daarvoor benodigde toestemming van Reddit is verkregen.

## 2. Afbakening van de MVP

De MVP ondersteunt:

- Automatische historische import van alle posts die Reddit na goedkeuring via de officiële API beschikbaar stelt.
- Periodieke synchronisatie van nieuwe, gewijzigde en verwijderde posts.
- Tijdelijke verwerking van tekst, afbeeldingen en PDF's.
- Lokale OCR, privacydetectie en anonimisering.
- Automatische classificatie van alle soorten offertes.
- Automatische publicatie zonder handmatige goedkeuringsronde.
- Zoeken, filteren, detailweergave en vergelijking van maximaal vier offertes.
- Lokale werking met fictieve testfixtures zolang officiële Reddit-toegang ontbreekt.
- Technisch toezicht via Django Admin, zonder dagelijkse moderatieverplichting.

Niet opgenomen in de MVP:

- Gebruikersaccounts, favorieten en reacties.
- Betalingen, advertenties en abonnementen.
- Eigen offerte-inzendingen door bezoekers.
- Permanente opslag of openbare weergave van Reddit-afbeeldingen en PDF's.
- Automatische inflatiecorrectie of omrekening tussen valuta's.
- Een garantie dat iedere ooit geplaatste Reddit-post bereikbaar is.

## 3. Externe randvoorwaarden

Reddit vereist registratie en expliciete goedkeuring voordat data via de API wordt benaderd. De import gebruikt uitsluitend een officieel goedgekeurde koppeling, met herkenbare OAuth-identiteit en binnen de toegewezen limieten. Er worden geen beperkingen omzeild en er wordt geen ongeautoriseerde derde-partijarchiefdienst gebruikt.

De relevante actuele bronnen zijn:

- [Developer Platform & Accessing Reddit Data](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)
- [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/16471395473812-Moderation-Bots-Tooling)
- [Data API Terms](https://redditinc.com/policies/data-api-terms)

De applicatie moet functioneel ontwikkeld en getest kunnen worden voordat Reddit-toegang is verleend. Daarom deelt de fixture-import exact dezelfde verwerkingsinterface als de latere Reddit-adapter.

## 4. Technische architectuur

De MVP gebruikt:

- Django voor de openbare website, interne API, beheerinterface en domeinlogica.
- PostgreSQL voor offertes, classificaties, extracties en full-text zoeken.
- Redis voor de takenwachtrij.
- Een Python-achtergrondworker voor import, OCR, anonimisering en classificatie.
- Een periodieke planner voor historische import en synchronisatie.
- Containers voor een reproduceerbare lokale omgeving.

Het project blijft één modulaire Django-codebasis. Domeinonderdelen communiceren via expliciete services en taakinterfaces, zodat importbronnen, extractors en zoektechniek later afzonderlijk kunnen worden vervangen.

### 4.1 Modules

- `sources`: importadapters, bron-ID's, synchronisatie en verwijderingen.
- `processing`: downloaden, tijdelijke bestanden, tekstextractie en OCR.
- `privacy`: detectie, anonimisering en publicatieblokkades.
- `taxonomy`: hoofdcategorieën, subcategorieën en categorie-eigenschappen.
- `offers`: offertes, onderdelen, prijsregels, locaties en publicatiestatus.
- `search`: zoeken, filters, sortering en vergelijkingsquery's.
- `public`: openbare pagina's en presentatielogica.
- `operations`: taakstatussen, nieuwe pogingen, opschoning en technische logs.

### 4.2 Gegevensstroom

1. De bronadapter haalt een post op en legt het externe ID, de bronlink en synchronisatiemetadata vast.
2. De worker haalt eventuele bijlagen tijdelijk op.
3. Lokale tekstextractie en OCR maken verwerkbare tekst.
4. Het privacyfilter verwijdert of maskeert gevoelige gegevens.
5. Extractors herkennen bedragen, valuta, datums, onderdelen, merken, eenheden en locaties.
6. De classifier kent een hoofdcategorie, optionele subcategorie en betrouwbaarheid toe.
7. Publicatieregels bepalen welke velden en of de offerte openbaar worden.
8. Het tijdelijke bronmateriaal wordt verwijderd.
9. PostgreSQL levert de openbare zoek-, filter-, detail- en vergelijkingspagina's.

## 5. Datamodel

### 5.1 Bronrecord

Een bronrecord bevat:

- Brontype, aanvankelijk `reddit` of `fixture`.
- Extern post-ID en canonieke bronlink.
- Publicatie-, wijzigings- en laatste synchronisatiedatum.
- Bronstatus: actief, gewijzigd, verwijderd of ontoegankelijk.
- Technische importstatus en aantal pogingen.

De combinatie van brontype en extern ID is uniek en voorkomt dubbele imports.

### 5.2 Offerte

Een offerte bevat:

- Veilige titel en automatisch gemaakte samenvatting.
- Eén hoofdcategorie en optionele subcategorie.
- Totaalbedrag, btw-status en oorspronkelijke valuta.
- Offertedatum en bronpublicatiedatum.
- Land, provincie/regio en eventueel gemeente.
- Status: verwerkt, gepubliceerd, beperkt, privacy-geblokkeerd, technisch mislukt of verwijderd.
- Datum van laatste verwerking en versie van de extractiepipeline.

### 5.3 Onderdeel

Een offerte heeft nul of meer onderdelen. Een onderdeel bevat:

- Genormaliseerd type en veilige omschrijving.
- Merk en model indien betrouwbaar herkend.
- Aantal en eenheid.
- Stukprijs en totaalprijs.
- Flexibele, gevalideerde eigenschappen, zoals vermogen, oppervlakte, materiaal, kleur, rendement of garantie.

Flexibele eigenschappen worden volgens een definitieschema opgeslagen. Iedere definitie beschrijft naam, datatype, toegestane eenheid en de categorieën waarvoor zij relevant is. Hierdoor blijven filters typeveilig en ontstaan geen willekeurige sleutelvarianten.

### 5.4 Prijsregel

Een offerte heeft nul of meer prijsregels met een type, omschrijving, bedrag en valuta. Ondersteunde typen zijn minimaal materiaal, arbeid, voorrijkosten, korting, btw, overige kosten en eindtotaal.

### 5.5 Taxonomie

De applicatie gebruikt een beheerde hiërarchie van hoofdcategorieën en subcategorieën. De initiële lijst omvat onder meer energie, klimaat, bouw, dakwerken, isolatie, ramen en deuren, elektriciteit, sanitair, verwarming, renovatie en voertuigen. Iedere onbekende of onvoldoende betrouwbare classificatie valt onder `Overig`.

Automatische verwerking maakt niet zelfstandig openbare hoofdcategorieën aan. Veelvoorkomende clusters binnen `Overig` kunnen later als technisch voorstel worden gerapporteerd.

### 5.6 Extractiebewijs

Voor automatisch herkende velden wordt intern vastgelegd:

- De genormaliseerde waarde.
- Betrouwbaarheidsscore.
- Extractiemethode en pipelineversie.
- Extractietijdstip.
- Reden voor weglaten, schatting of blokkade.

Ruwe documenten en afbeeldingen gelden niet als permanent extractiebewijs en worden na verwerking verwijderd.

## 6. Privacy en locaties

De openbare website toont geen Reddit-gebruikersnaam en geen naam, straat, huisnummer, telefoonnummer, e-mailadres, klantnummer, exacte postcode of coördinaat uit een offerte.

Toegestane locatievelden zijn:

- Land.
- Provincie of regio.
- Gemeente of plaats wanneer deze veilig en voldoende betrouwbaar is herkend.

Een afgeleide locatie wordt als schatting gemarkeerd. Privacydetectie vindt lokaal plaats voordat tekst eventueel naar een externe AI-dienst gaat. Oorspronkelijke afbeeldingen en documenten worden nooit naar een externe AI-dienst gestuurd.

Wanneer de privacycontrole niet met voldoende zekerheid slaagt, wordt de volledige offerte niet gepubliceerd. Het systeem kan de post later automatisch met een verbeterde pipeline herverwerken. Privacyveiligheid heeft voorrang op de eis van automatische publicatie.

## 7. Extractie en classificatie

De pipeline combineert deterministische extractie en modelondersteunde classificatie:

- Lokale OCR en documentextractie leveren tekst.
- Regels en parsers herkennen bedragen, valuta's, datums, aantallen en eenheden.
- Woordenlijsten en classificatie herkennen categorieën, onderdelen, merken en modellen.
- Een optionele externe AI-dienst ontvangt uitsluitend geanonimiseerde tekst en produceert resultaten volgens een gevalideerd schema. Deze koppeling staat standaard uit en wordt pas geactiveerd na controle van de voorwaarden en privacy-instellingen van de gekozen dienst.
- Iedere extractor levert een waarde, betrouwbaarheid en herkomst.

Publicatieregels:

- Hoge betrouwbaarheid: waarde normaal tonen.
- Middelmatige betrouwbaarheid: waarde als `schatting` tonen.
- Lage betrouwbaarheid: waarde weglaten.
- Onbekende categorie: offerte onder `Overig` publiceren.
- Onzekere bedragen, valuta's of eenheden: niet in aggregaties of prijsstatistieken opnemen.
- Mogelijk resterende persoonsgegevens: volledige offerte blokkeren.

De initiële betrouwbaarheidsdrempels zijn:

- `0,90` tot en met `1,00`: hoge betrouwbaarheid.
- `0,70` tot `0,90`: middelmatige betrouwbaarheid.
- Lager dan `0,70`: niet publiceren.

Geldbedragen, valuta's, datums en locaties worden alleen openbaar getoond en geaggregeerd bij hoge betrouwbaarheid. Een mogelijke privacyvondst kent geen middelste categorie: zolang de vondst niet veilig is verwijderd, blijft de volledige offerte geblokkeerd. Alle drempels staan centraal in configuratie en wijzigingen verhogen de pipelineversie, zodat herverwerking reproduceerbaar blijft.

## 8. Synchronisatie en foutafhandeling

De eerste geautoriseerde import loopt in gelimiteerde batches vanaf de oudste posts die via de goedgekeurde Reddit-interface bereikbaar zijn. Daarna controleert de planner standaard iedere 30 minuten op nieuwe posts, dagelijks op recent gewijzigde posts en wekelijks op oudere bronrecords. Deze intervallen mogen automatisch worden vertraagd om binnen de door Reddit toegewezen limieten te blijven.

- Taken zijn idempotent en kunnen veilig opnieuw worden uitgevoerd.
- Tijdelijke storingen krijgen nieuwe pogingen met oplopende wachttijd.
- Eén mislukte post blokkeert de rest van de wachtrij niet.
- Gewijzigde posts worden opnieuw verwerkt en vervangen eerdere openbare extracties atomair.
- Verwijderde bronposts worden automatisch gedepubliceerd.
- Ontoegankelijke posts worden eerst als tijdelijk ontoegankelijk gemarkeerd. Na drie mislukte controles verspreid over minimaal zeven dagen wordt de offerte gedepubliceerd; een later herstelde bron wordt opnieuw verwerkt en gepubliceerd.
- Een opschoningstaak verwijdert achtergebleven tijdelijke bestanden.

## 9. Openbare website

### 9.1 Startpagina

De startpagina bevat een zoekveld, hoofdcategorieën, recent toegevoegde offertes en neutrale tellingen per categorie en land.

### 9.2 Overzicht

Offertekaarten tonen categorie, veilige samenvatting, totaalprijs, regio, offertedatum, ouderdom en belangrijke onderdelen. Filters omvatten:

- Categorie en subcategorie.
- Land, regio/provincie en gemeente.
- Jaar of periode.
- Minimum- en maximumprijs.
- Oorspronkelijke valuta.
- Merk en onderdeel.
- Alleen offertes met een bekend totaalbedrag.

### 9.3 Detailpagina

De detailpagina toont algemene gegevens, onderdelen, prijsopbouw, technische eigenschappen, locatie en betrouwbaarheidssignalen. Iedere pagina bevat:

- De melding dat gegevens automatisch zijn herkend.
- Offertedatum, Reddit-publicatiedatum en leesbare ouderdom.
- Het oorspronkelijke bedrag en de oorspronkelijke valuta.
- `Schatting` bij middelmatig betrouwbare gegevens.
- Een duidelijke link naar de originele Reddit-post.
- Een meldmogelijkheid voor privacy- of gegevensproblemen.

### 9.4 Vergelijken

Een bezoeker vergelijkt maximaal vier offertes naast elkaar. De pagina zet prijs, onderdelen, hoeveelheden en gedeelde categorie-eigenschappen naast elkaar. Ontbrekende of niet vergelijkbare waarden blijven leeg en worden niet kunstmatig omgerekend.

### 9.5 Categoriepagina

Categoriepagina's tonen relevante kenmerken en prijsindicatoren, zoals prijs per kWp, unit of vierkante meter. Een indicator verschijnt alleen als teller, noemer en eenheid hoge betrouwbaarheid hebben en minimaal vijf geschikte offertes beschikbaar zijn. De pagina toont daarbij altijd het aantal gebruikte offertes en de betreffende periode.

## 10. Lokale ontwikkel- en uitvoeromgeving

De lokale containeromgeving bevat Django, PostgreSQL, Redis, worker en periodieke planner. Eén gedocumenteerd startcommando start alle diensten. De website en Django Admin worden via lokale adressen bereikbaar.

Geheimen staan uitsluitend in een genegeerd `.env`-bestand. Een `.env.example` documenteert alle benodigde variabelen zonder werkelijke waarden.

Er zijn twee bronmodi:

- `fixture`: fictieve, privacyveilige posts en documenten voor ontwikkeling en demonstratie.
- `reddit`: officiële OAuth-toegang, alleen actief wanneer geldige goedkeuring en referenties zijn ingesteld.

Productiemodus faalt expliciet en veilig wanneer authenticatie ontbreekt; de applicatie valt niet stilzwijgend terug op ongeautoriseerde publieke scraping.

## 11. Teststrategie en acceptatiecriteria

Geautomatiseerde tests omvatten:

- Model- en validatietests voor bedragen, valuta's, datums en locaties.
- Parsertests voor Nederlandse en internationale notaties.
- OCR-tests met tekst, tabellen, rotatie en verschillende documentkwaliteit.
- Privacytests voor namen, adressen, e-mail, telefoon, klantnummers en postcodes.
- Classificatietests voor bekende categorieën en `Overig`.
- Integratietests van fixture-import tot openbare publicatie.
- Tests voor idempotentie, wijzigingen, duplicaten, tijdelijke fouten en verwijderde posts.
- Zoek-, filter-, sorteer- en vergelijkingstests.
- Tests die verifiëren dat tijdelijke bijlagen worden verwijderd.
- Tests die onbetrouwbare prijsgegevens uit statistieken weren.

De lokale MVP is acceptabel wanneer:

1. Een schone installatie met het gedocumenteerde startcommando werkt.
2. De fixture-backfill automatisch meerdere categorieën verwerkt.
3. Gepubliceerde fixtures doorzoekbaar en vergelijkbaar zijn.
4. Privacyfixtures aantoonbaar worden geanonimiseerd of volledig geblokkeerd.
5. Dubbele imports geen dubbele offertes maken.
6. Gewijzigde en verwijderde fixtures correct worden bijgewerkt of gedepubliceerd.
7. Alle geautomatiseerde tests slagen.
8. Er na verwerking geen tijdelijke bronbestanden achterblijven.

## 12. Beheer en latere groei

Django Admin toont technische statussen, foutredenen, nieuwe pogingen, privacyblokkades en synchronisatietijden. Het beheer is bedoeld voor diagnose en configuratie, niet als verplichte publicatiewachtrij.

Latere uitbreidingen kunnen zijn:

- Eigen geanonimiseerde inzendingen.
- Een herzien categoriebeheerproces.
- Een aparte zoekdienst bij grotere schaal.
- Een publieke API.
- Gebruikersfuncties.
- Commerciële functies na expliciete Reddit-toestemming en juridische beoordeling.

Omdat ieder record zijn bron en extractieversie bewaart, kunnen andere databronnen naast Reddit worden toegevoegd en kunnen bestaande gegevens na verbeteringen opnieuw worden geclassificeerd.
