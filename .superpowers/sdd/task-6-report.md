# Task 6 rapport: publieke offertelijst en detailpagina

## RED → GREEN

- RED: `\.venv\Scripts\python -m pytest tests/public/test_views.py -v -p no:cacheprovider` gaf na het verwijderen van 404-false-positives `29 failed`. Alle bestaande statussen en publieke gedragsgrenzen faalden aantoonbaar door de ontbrekende routes.
- GREEN: dezelfde gerichte suite, uitgebreid met veilige numerieke jaarinvoer, gaf `31 passed`.
- De productiecode consumeert uitsluitend de bestaande `Offer`, `OfferStatus`, `SourceRecord`- en `Category`-relaties en rendert bedragen uitsluitend via `Offer.public_total_amount`.

## Verificatie

- Gericht: `31 passed`.
- Volledige suite: `\.venv\Scripts\python -m pytest tests -v --import-mode=importlib -p no:cacheprovider` gaf `98 passed`.
- Django: `\.venv\Scripts\python manage.py check` gaf `System check identified no issues (0 silenced)`; `staticfiles.W004` is verdwenen.
- Een ongerichte pytest-run vanaf de worktree-root stopte vóór testuitvoering op twee reeds bestaande ontoegankelijke mappen onder `tmp/`. De expliciete volledige `tests/`-run vermijdt alleen die externe collectieroot en slaat geen projecttest over.

## Commit

- Focused commit: `feat: browse fictional offers locally`.

## Self-review

- Alleen gepubliceerde offertes passeren de querysetgrens; alle andere statussen zijn afgeschermd op lijst en detail.
- Zoekopdracht, categorie, land en jaar worden server-side gefilterd; ongeldige jaren buiten 1–9999 worden veilig genegeerd.
- De bronlink bevat `rel="noopener noreferrer"`; er is geen JavaScript, frontendframework, Reddit-call of PII toegevoegd.
- De Nederlandse templates zijn semantisch, mobielvriendelijk en tonen de disclosure op lijst en detail. Ontbrekende optionele veilige velden renderen zonder fout.
- Zorg: de briefing schrijft de disclosuretekst met de naam Reddit voor; dit is uitsluitend statische uitleg en veroorzaakt geen netwerkverkeer.

## Reviewfixes

### RED → GREEN

- RED: `\.venv\Scripts\python -m pytest tests/public/test_views.py -v -p no:cacheprovider` gaf `10 failed, 34 passed`. De failures reproduceerden Unicode- en extreem lange jaar-500's, onjuiste 3/5-cijferige filtering, vier onveilige bron-URL's, hardcoded interne links en ontbrekende CSS-overflowbescherming.
- GREEN: dezelfde gerichte suite gaf `44 passed`.
- Volledige suite: `\.venv\Scripts\python -m pytest tests -v --import-mode=importlib -p no:cacheprovider` gaf `111 passed`.
- Django: `\.venv\Scripts\python manage.py check` gaf `System check identified no issues (0 silenced)`.

### Commit

- Focused reviewcommit: `fix: harden public offer pages`.

### Self-review

- Jaarfiltering accepteert uitsluitend exact vier ASCII-cijfers via `^[0-9]{4}$`; alle overige invoer wordt vóór `int()` genegeerd.
- De detailview gebruikt `urlsplit()` en geeft alleen `http`/`https` met een niet-lege netloc als `source_url` aan de template. De template bevat geen `safe`-filter en rendert geen bronlink voor onveilige waarden.
- `STATIC_URL` en beide stylesheetasserties zijn root-relative. Interne home/teruglinks gebruiken de benoemde `public:offer_list`-route en blijven correct bij remounting.
- Countrytests bewijzen zowel een NL-match als uitsluiting van BE en vice versa.
- Globale `border-box`, begrensde grid-items en inputs, plus 2-koloms tablet- en 5-koloms desktopbreakpoints voorkomen geforceerde filteroverflow.
- Er zijn geen JavaScript-, framework-, Reddit-call-, PII- of modelwijzigingen toegevoegd.

## Kalenderjaargrens

### RED → GREEN

- RED: de gerichte jaarsuite gaf `1 failed, 13 passed`; `year=0000` veroorzaakte een `ValueError` vanuit Django's datumlookup en daarmee een 500.
- GREEN: dezelfde jaarsuite gaf `14 passed`; de volledige public-suite gaf `47 passed`.
- Volledige suite: `\.venv\Scripts\python -m pytest tests -v --import-mode=importlib -p no:cacheprovider` gaf `114 passed`.
- Django: `\.venv\Scripts\python manage.py check` gaf `System check identified no issues (0 silenced)`.

### Commit en self-review

- Focused commit: `fix: reject invalid calendar year`.
- De regex begrenst invoer vóór conversie tot exact vier ASCII-cijfers; de aanvullende bereikcheck laat alleen kalenderjaren 1–9999 door naar de ORM.
- Regressietests bewijzen dat `0000` veilig wordt genegeerd en dat de inclusieve geldige grenzen `0001` en `9999` worden toegepast.
- Alleen de jaarvalidatie, public-viewtests en dit rapport zijn gewijzigd.
