from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ingestion.fixtures import load_fixture_offers
from ingestion.services import import_fixture


class Command(BaseCommand):
    help = "Importeer fictieve, privacyveilige offertes."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)

    def handle(self, *args, **options):
        try:
            fixtures = load_fixture_offers(options["path"])
            created = 0
            with transaction.atomic():
                for fixture in fixtures:
                    _, was_created = import_fixture(fixture)
                    created += int(was_created)
        except (ValueError, ValidationError) as error:
            raise CommandError(f"Fixture-import afgebroken: {error}") from error
        self.stdout.write(
            self.style.SUCCESS(f"{created} nieuwe offertes geïmporteerd.")
        )
