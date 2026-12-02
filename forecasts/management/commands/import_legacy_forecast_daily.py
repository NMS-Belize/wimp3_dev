from django.core.management.base import BaseCommand
from django.db import connections, transaction

from forecasts.models import ForecastDaily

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

        with transaction.atomic(using="default"):
            for row in rows:
                legacy_id = row.get("id")
                if legacy_id is None or legacy_id == "":
                    skipped_count += 1
                    continue

                forecast_date = row["forecast_date"]
                if forecast_date in ("", "0000-00-00"):
                    forecast_date = None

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
                        "publish_to_web": row.get("publish_to_web"),
                        "created_by": row.get("created_by"),
                        "created_time": row.get("created_time"),
                        "updated_by": row.get("updated_by") or "",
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