from pathlib import Path

from django.core.management.base import BaseCommand

from ingestion.fixtures import load_fixture_offers
from ingestion.services import import_fixture


class Command(BaseCommand):
    help = "Importeer fictieve, privacyveilige offertes."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)

    def handle(self, *args, **options):
        created = 0
        for fixture in load_fixture_offers(options["path"]):
            _, was_created = import_fixture(fixture)
            created += int(was_created)
        self.stdout.write(
            self.style.SUCCESS(f"{created} nieuwe offertes geïmporteerd.")
        )
