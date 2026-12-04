from django.db import connections, transaction

from forecasts.models import ForecastDaily

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

LEGACY_USER_MAP = {
    "0": "forecaster",
    "1": "smatura",
    "2": "dscott",
    "3": "drudon",
    "4": "rgordon",
    "5": "aguy",
    "6": "fwellington",
    "7": "mgentle",
    "8": "maugustine",  # Legacy username: msmith
    "9": "syoung",
    "10": "amoldonado",
    "11": "tmatthews",
    "12": "sgill",
    "13": "twright",
    "14": "mguzman",
    "15": "lcoyok",
    "17": "ccumberbatch",
    "18": "observer",
    "20": "crosalez",
    "21": "jvelasquez",
    "22": "amaldonado",
    "23": "amai",
    "admin": "smatura",
    "msmith": "maugustine",
}

class Command(BaseCommand):

    help = "Import ForecastDaily records from the legacy MySQL database."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0
        skipped_count = 0

        sql = """
            SELECT
                id,
                forecast_date,
                forecast_image,
                forecast_image_night,
                forecast_description,
                light_variable,
                wind_speed,
                wind_direction,
                wind_condition,
                wind_caution,
                temp_caution,
                coast_high,
                coast_low,
                temp_caution_in,
                inland_high,
                inland_low,
                forecaster_id,
                publish_to_web,
                created_by,
                created_time,
                updated_by,
                updated_time,
                auto_update
            FROM tbl_forecast_daily
            ORDER BY id
        """

        try:
            with connections["legacy"].cursor() as cursor:
                cursor.execute(sql)

                column_names = [
                    column[0]
                    for column in cursor.description
                ]

                rows = [
                    dict(zip(column_names, row))
                    for row in cursor.fetchall()
                ]

        except Exception as exc:
            self.stderr.write(
                self.style.ERROR(f"Could not read the legacy database: {exc}")
            )
            return

        User = get_user_model()
        users_by_username = User.objects.using("default").in_bulk(field_name="username")

        def resolve_user(value, field_name, forecast_id):
            if value is None:
                return None

            key = str(value).strip()
            if not key:
                return None

            if key.isdecimal() and key not in LEGACY_USER_MAP:
                raise CommandError(
                    f"Forecast {forecast_id}: {field_name} contains legacy user ID {key}. "
                    "Add its WIMP3 username to LEGACY_USER_MAP."
                )

            username = LEGACY_USER_MAP.get(key, key)
            user = users_by_username.get(username)
            if user is None:
                raise CommandError(
                    f"Forecast {forecast_id}: {field_name}={value!r} maps to "
                    f"{username!r}, but that WIMP3 account could not be found."
                )

            return user

        with transaction.atomic(using="default"):
            for row in rows:
                legacy_id = row.get("id")
                if legacy_id is None or legacy_id == "":
                    skipped_count += 1
                    continue

                forecast_date = row["forecast_date"]
                if forecast_date in ("", "0000-00-00"):
                    forecast_date = None

                created_user = resolve_user(row.get("created_by"), "created_by", legacy_id)
                updated_user = resolve_user(row.get("updated_by"), "updated_by", legacy_id)

                _, created = ForecastDaily.objects.using("default").update_or_create(
                    id=legacy_id,
                    defaults={
                        "forecast_date": forecast_date,
                        "forecast_image": row.get("forecast_image") or "",
                        "forecast_image_night": row.get("forecast_image_night") or "",
                        "forecast_description": row.get("forecast_description") or "",
                        "light_variable": row.get("light_variable"),
                        "wind_speed": row.get("wind_speed") or "",
                        "wind_direction": row.get("wind_direction") or "",
                        "wind_condition": row.get("wind_condition") or "",
                        "wind_caution": row.get("wind_caution"),
                        "temp_caution": row.get("temp_caution"),
                        "coast_high": row.get("coast_high") or "",
                        "coast_low": row.get("coast_low") or "",
                        "temp_caution_in": row.get("temp_caution_in"),
                        "inland_high": row.get("inland_high") or "",
                        "inland_low": row.get("inland_low") or "",
                        "forecaster_id": row.get("forecaster_id"),
                        "is_published": row.get("publish_to_web"),
                        "created_by": created_user,
                        "created_time": row.get("created_time"),
                        "updated_by": updated_user,
                        "updated_time": row.get("updated_time"),
                        "auto_update": row.get("auto_update"),
                    },
                )

                if created:
                    created_count += 1
                else:
                    updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Legacy forecast import completed. "
                f"Created: {created_count}, "
                f"Updated: {updated_count}, "
                f"Skipped: {skipped_count}."
            )
        )