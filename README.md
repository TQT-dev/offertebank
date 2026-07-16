# Offertebank

Lokale, niet-commerciële MVP voor het structureren en vergelijken van offertes. Open na het starten `http://127.0.0.1:8000/`.

Deze fase gebruikt uitsluitend fictieve fixtures en benadert Reddit niet. SQLite maakt de demonstratie direct uitvoerbaar op deze computer. PostgreSQL en containers volgen in de infrastructuurfase, omdat Docker momenteel niet is geïnstalleerd.

Fixture-imports zijn **all-or-nothing**: het volledige JSON-bestand wordt gevalideerd voordat de eerste databasewijziging plaatsvindt. Bij een parseer- of domeinfout wordt de hele batch teruggedraaid.

## Lokaal starten

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py import_fixtures fixtures/offers.json
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python manage.py runserver
```
