# Final fixes report

## Scope en faseafbakening

Alle bindende bevindingen uit `final-branch-review.md` zijn in de lokale fixture-MVP opgelost. De faseafbakening bleef intact: er is geen Reddit-, OCR-, PostgreSQL-, Redis/Celery- of vergelijkingsimplementatie toegevoegd.

## Gewijzigde bestanden

- Packaging/documentatie: `pyproject.toml`, `README.md`, `tests/test_packaging.py`
- Importgrens: `ingestion/fixtures.py`, `ingestion/services.py`, `ingestion/management/commands/import_fixtures.py`, `tests/ingestion/test_fixture_import.py`
- Publieke grens: `offers/models.py`, `public/views.py`, `templates/public/offer_list.html`, `templates/public/offer_detail.html`, `tests/public/test_views.py`, `tests/offers/test_models.py`
- Taxonomie/schema: `taxonomy/models.py`, `offers/models.py`, `taxonomy/migrations/0002_category_single_fallback_category.py`, `taxonomy/migrations/0003_category_fallback_category_active_root.py`, `offers/migrations/0002_extractionevidence_extraction_evidence_confidence_unit_interval_and_more.py`, `tests/taxonomy/test_models.py`, `tests/offers/test_models.py`
- Admin/diagnostiek: `offers/admin.py`, `sources/admin.py`, `tests/test_acceptance.py`, `tests/sources/test_models.py`
- Reviewbewijs: `.superpowers/sdd/final-fixes-report.md`

## RED/GREEN per finding

### Critical: reproduceerbare packaging

- **RED:** `python -m pytest tests/test_packaging.py -q` faalde met `KeyError: 'setuptools'`; de package-discoveryconfiguratie ontbrak.
- **GREEN:** expliciete setuptools-discovery bevat uitsluitend `offerte_site*`, `sources*`, `taxonomy*`, `offers*`, `ingestion*`, `public*` en sluit `tests*`, `docs*`, `tmp*` uit. De gerichte packagingtest eindigde met `1 passed`.
- **Clean install:** in een werkelijk verse `--without-pip`-venv onder `worktree/tmp` installeerde bestaande pip 26 gericht in de verse interpreter met `pip --python <venv> install -e ".[dev]"`. Het editable wheel bouwde, alle afhankelijkheden installeerden, en `import offerte_site, sources, taxonomy, offers, ingestion, public` gaf `PACKAGE_IMPORTS_OK`.
- De verse venv en het korte tijdelijke buildpad werden gecontroleerd verwijderd: beide existence-checks waren `False`.
- Omgevingsnotitie: gewone `venv` faalde eerst vóór projectinstallatie doordat Python 3.14 `ensurepip` in de beheerde Windows-tempmap `PermissionError` kreeg. Een eerste lange build-temppath liep daarna tegen Windows-padlengte aan. De geldige smoke gebruikte daarom `venv --without-pip`, pip `--python` en een gecontroleerd kort build-temppath. Dit veranderde niets aan het te testen editable-installatiepad.

### Important: publieke confidencegrens

- **RED:** 21 regressies faalden voor ontbrekende publieke datum-/locatieaccessors, tonen bij `None`/`0.899`, filterinferentie, nulbedrag, URL-guard, paginering en zoeklimiet.
- **GREEN:** `HIGH_CONFIDENCE = Decimal("0.90")` is centraal. Publieke accessors voor datum, land, regio en gemeente geven alleen waarden terug bij `>= 0.90`; jaar- en landfilters eisen dezelfde confidence. De gerichte model-/viewset eindigde met `68 passed`.
- Matrix getest op `None`, `0.899` en `0.900` voor lijst, detail en filters.

### Important: strikt importcontract en domeinvalidatie

- **RED:** de gerichte importsuite had 28 failures voor onbekende keys, types/lengtes, slug/codes, onveilige URL's, duplicate IDs, confidencegrenzen, veldcombinaties, ontbrekende defensieve `full_clean` en ontbrekende `CommandError`.
- **GREEN:** `60 passed` na exacte keysetvalidatie, tekenreeks-/lengtechecks, geldige slug, uppercase valuta-/landcodes, veilige `https://example.invalid`-URL zonder credentials/poort/controlchars, unieke batch-ID's, finite decimals, confidence `[0,1]` en samenhangende waarde/confidencevelden.
- `import_fixture()` valideert `SourceRecord`, `Category` en `Offer` defensief met `full_clean()` binnen een atomic servicegrens.
- Het managementcommand valideert eerst de hele batch, schrijft daarna binnen één buitenste transactie, vertaalt `ValueError`/`ValidationError` naar een beknopte `CommandError` en documenteert all-or-nothing-gedrag in de README.

### Important: taxonomie-invarianten en DB-checks

- **RED:** regressies faalden voor dubbele fallback, niet-actieve/niet-root fallback, verkeerde/root-subcategorie, ongerelateerde attribuutdefinitie, niet-afgedwongen confidencechecks en `Overig` zonder fallbackmarkering. De extra directe fallback-DB-update test faalde eveneens vóór de checkconstraint.
- **GREEN:** de gecombineerde taxonomie-/offerset eindigde eerst met `57 passed`; de aanvullende directe DB-grensset eindigde met `15 passed`.
- `Category` heeft één conditionele unieke fallback en een databasecheck dat de fallback actief en root blijft. `Overig` wordt bij import deterministisch actief/root/fallback gezet.
- `Offer.clean()` eist dat een subcategorie een direct kind van de hoofdcategorie is en valideert waarde/confidencecombinaties.
- `ItemAttribute.clean()` eist dat de definitie bij de hoofd- of subcategorie van de offerte hoort.
- Alle zeven confidencepaden hebben database-`CheckConstraint`s voor het gesloten interval `[0,1]`, inclusief nullable checks op de drie offertevelden. Directe database-updates onder en boven de grens zijn getest.

### Minor: bron-URL, nulbedrag, paginering en admin

- **RED/GREEN URL:** credentials, malformed hostnames, backslashes, controlchars en niet-`example.invalid` fixturehosts werden eerst publiek gerenderd en worden nu geweigerd; veilige HTTP(S)-links behouden `rel="noopener noreferrer"`.
- **RED/GREEN nulbedrag:** een hoog-betrouwbaar `0.00` was verborgen en wordt nu op lijst en detail als `EUR 0,00` getoond door expliciet tegen `None` te testen.
- **RED/GREEN lijst:** de lijst is gepagineerd op 20, behoudt queryparameters, heeft een page-2/querycount-test met exact twee queries en begrenst zoektekst op 200 tekens.
- **RED admin:** 3 gerichte failures bewezen ontbrekende `ItemAttribute`-registratie, ontbrekende admin-`full_clean` en ontbrekende bronmetadata.
- **GREEN admin:** `6 passed`; alle technische offertemodellen hebben gerichte `list_display`, filters en zoekvelden. Adminwrites herhalen `full_clean`; bronadmin toont attempt-, publicatie-, wijzigings- en synchronisatiemetadata met passende readonlyvelden.

## Migraties

- `taxonomy.0002_category_single_fallback_category`
- `taxonomy.0003_category_fallback_category_active_root`
- `offers.0002_extractionevidence_extraction_evidence_confidence_unit_interval_and_more`
- `python manage.py makemigrations --check --dry-run` → `No changes detected`
- Een volledig schone SQLite-migratie paste alle migraties succesvol toe.

## Finale verificatie en exacte resultaten

- `.venv\Scripts\python -m pytest` → `199 passed in 5.95s`
- `.venv\Scripts\python manage.py makemigrations --check --dry-run` → `No changes detected`
- `.venv\Scripts\python manage.py check` → `System check identified no issues (0 silenced).`
- Schone tijdelijke SQLite: alle migraties `OK`; eerste fixture-import → `3 nieuwe offertes geÃ¯mporteerd.`; tweede import → `0 nieuwe offertes geÃ¯mporteerd.`; eindstand → `offers=3 sources=3`; tempdatabase verwijderd (`False`).
- Verse editable install → `Successfully built offerte-site`, `Successfully installed ... offerte-site-0.1.0`, `PACKAGE_IMPORTS_OK`, packagingtest `1 passed in 0.11s`; tijdelijke venv/buildmap verwijderd (`False`/`False`).
- `git diff --check` → exitcode 0; alleen verwachte Windows LF→CRLF-waarschuwingen, geen whitespacefouten.

## Commit

- `7d0e39d fix: enforce foundation invariants`

## Self-review en resterende zorgen

- Geen gevonden functionele blocker binnen de afgesproken fixture-MVP.
- De publieke lijst blijft bewust beperkt tot eenvoudige SQLite/ORM-filters; Postgres/full-text/searchinfra hoort bij een latere fase.
- Voor toekomstige echte bronnen moet de source-hostpolicy per brontype expliciet worden uitgebreid. Fixturebronnen zijn nu streng op `example.invalid`; generieke toekomstige HTTP(S)-bronnen krijgen nog altijd de credential/hostname/controlchar-guard.
- Modelvalidatie dekt cross-table taxonomie-invarianten; databaseconstraints dekken wat SQLite relationeel kan afdwingen. Bulk/direct-SQL-writes kunnen cross-table `clean()` bewust omzeilen en horen daarom niet tot de ondersteunde write-API.
- De Python 3.14 `ensurepip`-permissionfout is een beperking van de beheerde lokale tempomgeving, niet van package discovery; de verse targetvenv en editable wheel zijn onafhankelijk daarvan bewezen.

## Aanvullende finale invariantfixes

### RED

- De gerichte set voor offers, taxonomy, public en admin reproduceerde de drie resterende reviewbevindingen met 8 failures: een geneste hoofdcategorie werd door model en admin geaccepteerd; bestaande `ItemAttribute`-relaties bleven geldig verklaard na mutaties van `Offer`, `AttributeDefinition` en `Category`; paginalinks namen de oorspronkelijke onbegrensde query en onbekende parameters over.
- De regressies omvatten transactionele rollbackchecks voor beide mutatierichtingen van de attribuuttaxonomie en voor zowel root- als subcategorie-parentmutaties.

### GREEN

- `Offer.clean()` eist nu altijd een rootcategorie en hercontroleert bestaande `ItemAttribute`-definities tegen de voorgestelde hoofd-/subcategorie.
- `AttributeDefinition.clean()` en `Category.clean()` gebruiken lazy modelresolutie om bestaande afhankelijke offertes en attributen defensief te valideren zonder circular imports.
- `CategoryAdmin` en `AttributeDefinitionAdmin` gebruiken dezelfde `full_clean()`-grens als de overige ondersteunde adminwrites; ongeldige mutaties worden geweigerd en data wordt niet stilzwijgend aangepast.
- Paginaparameters worden opnieuw opgebouwd uit uitsluitend de genormaliseerde allowlist `q`, `category`, `country` en geldig `year`; `q` is daarin exact tot 200 tekens afgekapt.
- De gerichte offers/taxonomy/public/admin-set eindigde met 140 passed.

### Finale checks

- Volledige testsuite: 207 tests verzameld en alle 207 groen.
- `python manage.py makemigrations --check --dry-run`: `No changes detected`.
- `python manage.py check`: `System check identified no issues (0 silenced).`
- Schone tijdelijke SQLite: eerste fixture-import `3 nieuwe offertes`, tweede import `0 nieuwe offertes`, eindstand `offers=3 sources=3`; tijdelijk script en databasebestand zijn verwijderd.
- `git diff --check`: exitcode 0; uitsluitend verwachte Windows LF-naar-CRLF-waarschuwingen, geen whitespacefouten.

### Commit

- `fix: preserve taxonomy invariants` op branch `codex/local-mvp-foundation`.
