from django.core.management.base import BaseCommand
from apps.attributes.seed_data import seed_default_attributes


class Command(BaseCommand):
    help = "Seed default category-specific attributes and parent-child hierarchies."

    def handle(self, *args, **options):
        created = seed_default_attributes()
        self.stdout.write(
            self.style.SUCCESS(f"Successfully seeded attributes (newly created: {created}).")
        )
