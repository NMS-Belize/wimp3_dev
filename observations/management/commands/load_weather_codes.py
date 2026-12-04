import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from observations.models import WeatherCodes

class Command(BaseCommand):
    help = "Import Weather Codes from JSON"

    def handle(self, *args, **kwargs):
        json_path = settings.BASE_DIR / "observations" / "data" / "weather_codes.json"

        with open(json_path, encoding="utf-8") as f:
            weather_codes = json.load(f)

        created_count = 0
        updated_count = 0

        with transaction.atomic():
            for code, description in weather_codes.items():
                code = str(code).zfill(2)  # "0" -> "00", "45" -> "45"

                _, created = WeatherCodes.objects.update_or_create(
                    code=code,
                    defaults={"description": description},
                )

                if created:
                    created_count += 1
                else:
                    updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Weather Codes imported: {created_count} created, {updated_count} updated."
            )
        )