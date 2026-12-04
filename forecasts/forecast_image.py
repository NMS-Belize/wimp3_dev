"""WIMP3 general forecast PNG. Import general_forecast_image in forecasts/views.py."""
import json
import os
import re
from datetime import timedelta
from functools import lru_cache
from html import unescape
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import connections
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.html import strip_tags
from PIL import Image, ImageDraw, ImageFont

from . import models

NAVY = "#0B3450"
TEAL = "#006782"
MISSING = "—"
DAILY_FIRST_OFFSET = 0  # 0 starts on the issue date, 1 on the next day.
DAILY_ICON_DIR = "weather_icons"


def plain(value):
    if value is None:
        return ""
    text = re.sub(r"<br\s*/?>|</(?:div|p|li)>", "\n", str(value), flags=re.I)
    return unescape(strip_tags(text)).strip()


def joined(*parts, sep=" "):
    return sep.join(s for part in parts if (s := plain(part)))


def named(obj):
    return plain(getattr(obj, "description", obj))


def units(value, suffix):
    s = plain(value)
    if s and re.fullmatch(r"[-+.\d\s–°]+", s):
        return s.rstrip("° ") + suffix
    return s


def conditions(raw, related, order=()):
    rows = list(related.all())
    order = order if isinstance(order, list) else []
    positions = {str(pk): i for i, pk in enumerate(order)}
    rows.sort(key=lambda r: (positions.get(str(r.pk), len(positions)), r.pk))
    if rows:
        return joined(*(named(row) for row in rows), sep=" / ")
    s = plain(raw)
    return "" if s.startswith("[") or s.isdigit() else s


def general_marine(f):
    def wind(shift=False):
        prefix = "wind_shift_" if shift else "wind_"
        direction = conditions(getattr(f, prefix + "direction"),
                               getattr(f, prefix + "direction_m2m"),
                               getattr(f, prefix + "direction_order"))
        condition = conditions(getattr(f, prefix + "condition"),
                               getattr(f, prefix + "condition_m2m"))
        variable = "Light and variable" if not shift and f.light_variable == 1 else ""
        return joined(variable, direction, units(getattr(f, prefix + "speed"), " kt"), condition)

    def changing(initial, later):
        return joined(initial, "becoming " + later if later else "", sep="\n")

    return {
        "winds": changing(wind(), wind(True)),
        "sea": changing(conditions(f.sea_state, f.sea_state_m2m),
                        conditions(f.sea_state_shift, f.sea_state_shift_m2m)),
        "waves": changing(units(f.wave, " ft"), units(f.wave_shift, " ft")),
    }


def parameter_text(value, model):
    """Read a label, a legacy numeric key, or an ordered JSON list of keys."""
    raw = plain(value)
    if not raw or (not raw.startswith("[") and not raw.isdecimal()):
        return raw
    try:
        values = json.loads(raw) if raw.startswith("[") else [raw]
    except ValueError:
        return ""
    if not isinstance(values, list):
        return ""
    ids = [int(str(v)) for v in values if str(v).isascii() and str(v).isdecimal()]
    labels = model.objects.in_bulk(ids) if ids else {}
    parts = []
    for v in values:
        item = str(v)
        if item.isascii() and item.isdecimal():
            item = named(labels.get(int(item)))
        if item:
            parts.append(item)
    return " / ".join(parts)


def marine_values(detail, condition_model):
    def selected(manager, legacy):
        values = [named(item) for item in manager.all()]
        return joined(*values, sep=" / ") or parameter_text(legacy, manager.model)

    return {
        "winds": joined(selected(detail.wind_direction_m2m, detail.wind_direction),
                        units(detail.wind_speed, " kt"),
                        parameter_text(detail.wind_condition, condition_model)),
        "sea": selected(detail.sea_state_m2m, detail.sea_state),
        "waves": units(detail.waves, " ft"),
        "notes": plain(detail.additional_info),
    }


def marine_for_issue(f, marine):
    if marine is None:
        return general_marine(f)
    data = {"synopsis": plain(marine.synopsis), "sst": units(marine.sea_surface_temperature, " °F")}
    rows = (marine.forecast_marine_details.select_related("marine_category")
            .prefetch_related("wind_direction_m2m", "sea_state_m2m").order_by("-pk"))
    # The compact marine panel covers the two periods of the issue day.
    periods = {}
    for row in rows:
        period = named(row.marine_category).casefold()
        if period in ("today", "tonight") and period not in periods:
            periods[period] = marine_values(row, f.wind_condition_m2m.model)

    def by_period(key):
        return "\n".join(f"{p.title()}: {periods[p][key]}" for p in ("today", "tonight")
                         if p in periods and periods[p][key])

    for key in ("winds", "sea", "waves"):
        data[key] = by_period(key)
    data["synopsis"] = joined(data["synopsis"], by_period("notes"), sep="\n")
    for kind, model in (("sun", models.SunRiseSet), ("moon", models.MoonRiseSet)):
        move, day = kind + "_move_category", kind + "_day_category"
        rows = model.objects.filter(marine_forecast=marine).select_related(move, day)
        for row in rows:
            date = getattr(row, kind + "_date", None)
            if date != f.forecast_date and (date or named(getattr(row, day)).lower() != "today"):
                continue
            event = named(getattr(row, move)).lower().replace(" ", "")
            if event in ("rise", "set"):
                event = kind + event
            t = getattr(row, kind + "_time")
            if event in (kind + "rise", kind + "set") and t:
                data[event] = t.strftime("%I:%M %p").lstrip("0")
    return data


def daily_for_issue(f):
    first = f.forecast_date + timedelta(days=DAILY_FIRST_OFFSET)
    dates = [first + timedelta(days=i) for i in range(4)]
    model = getattr(models, "ForecastDaily", None)
    by_date = {}
    if model is not None:
        connection = connections[model.objects.db]
        if model._meta.db_table in connection.introspection.table_names():
            rows = model.objects.filter(forecast_date__in=dates, publish_to_web=True)
            for row in rows.order_by("forecast_date", "-pk"):
                by_date.setdefault(row.forecast_date, row)

    def decode(value, labels):
        s = plain(value)
        if not s.startswith("[") and not s.isdigit():
            return s
        try:
            keys = json.loads(s)
        except ValueError:
            return ""
        if not isinstance(keys, list):
            keys = [keys]
        return joined(*(labels.get(str(pk)) for pk in keys), sep=" / ")

    directions, condition_labels = {}, {}
    if by_date:
        for relation, labels in ((f.wind_direction_m2m, directions),
                                 (f.wind_condition_m2m, condition_labels)):
            labels.update((str(row.pk), named(row)) for row in relation.model.objects.all())

    def temperature(high, low):
        return joined("H " + units(high, "°F") if plain(high) else "",
                      "L " + units(low, "°F") if plain(low) else "", sep="\n")

    result = []
    for date in dates:
        row = by_date.get(date)
        values = {"date": date.strftime("%a %d %b")}
        if row:
            values.update(
                day_icon=row.forecast_image, night_icon=row.forecast_image_night,
                description=row.forecast_description,
                wind=joined("Light and variable" if row.light_variable == 1 else "",
                            decode(row.wind_direction, directions), units(row.wind_speed, " kt"),
                            decode(row.wind_condition, condition_labels)),
                coast=temperature(row.coast_high, row.coast_low),
                inland=temperature(row.inland_high, row.inland_low),
            )
        if date == f.forecast_date:
            for place in ("coast", "inland"):
                if not values.get(place):
                    values[place] = temperature(getattr(f, place + "_high_f"),
                                                getattr(f, place + "_low_f"))
        result.append(values)
    return result


def forecast_panels(f):
    marine = models.ForecastMarine.objects.filter(
        forecast_date=f.forecast_date, forecast_time__lte=f.forecast_time, is_published=True,
    ).order_by("-forecast_time", "-pk").first()
    alerts, tropical = [plain(f.advisory)], []
    if marine and plain(marine.advisory) and plain(marine.advisory) != alerts[0]:
        alerts.append("Marine advisory: " + plain(marine.advisory))
    seen_cap, seen_tropical = set(), set()
    for issue in (f, marine):
        if issue is None:
            continue
        for item in issue.cap_alerts.all():
            if item.pk not in seen_cap:
                alerts.append(joined(item.headline or item.event, item.description, item.instruction, sep="\n"))
                seen_cap.add(item.pk)
        for item in issue.tropical_alerts.all():
            if item.pk not in seen_tropical:
                tropical.append(joined(item.storm_name, item.description, sep="\n"))
                seen_tropical.add(item.pk)
    return {
        "date": f.forecast_date.strftime("%b %d, %Y"),
        "time": f.forecast_time.strftime("%I:%M %p").lstrip("0"),
        "outlook": f.outlook, "situation": f.general_situation, "forecast": f.twenty_four_hour_forecast,
        "alerts": joined(*alerts, sep="\n\n") or "No advisory or CAP alert attached to this issue.",
        "tropical": joined(*tropical, sep="\n\n") or "No tropical update attached to this issue.",
        "days": daily_for_issue(f), "marine": marine_for_issue(f, marine),
    }


@lru_cache(maxsize=96)
def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, face, width):
    lines = []
    for para in text.splitlines():
        line = ""
        for word in para.split():
            trial = (line + " " + word).strip()
            if draw.textbbox((0, 0), trial, font=face)[2] <= width:
                line = trial
                continue
            if line:
                lines.append(line)
            line = word
            if draw.textbbox((0, 0), word, font=face)[2] > width:
                line = ""
                for char in word:
                    if line and draw.textbbox((0, 0), line + char, font=face)[2] > width:
                        lines.append(line)
                        line = ""
                    line += char
        lines.append(line)
    return lines


class ForecastCanvas:
    def __init__(self, image, regular, bold):
        self.image = image.convert("RGBA")
        self.draw = ImageDraw.Draw(self.image)
        self.sx = image.width / 1280
        self.sy = image.height / 1024
        self.scale = min(self.sx, self.sy)
        self.regular, self.bold = str(regular), str(bold)
        self.continued = []

    def box(self, rect):
        return tuple(round(p * scale) for p, scale in zip(rect, (self.sx, self.sy, self.sx, self.sy)))

    def text(self, label, rect, value, size=16, minimum=11, bold=False, center=False, color=NAVY):
        text = plain(value) or MISSING
        x, y, right, bottom = self.box(rect)
        width, height = right - x, bottom - y
        for points in range(size, minimum - 1, -1):
            face = font(self.bold if bold else self.regular, max(1, round(points * self.scale)))
            lines = wrap(self.draw, text, face, width)
            spacing = max(1, round(points * self.scale * 0.15))
            body = "\n".join(lines)
            opts = dict(font=face, spacing=spacing, align="center" if center else "left")
            left, top, r, b = self.draw.multiline_textbbox((0, 0), body, **opts)
            if r - left <= width and b - top <= height:
                break
        else:
            self.continued.append((label, text))
            marker = f"[{len(self.continued)}]"
            lo, hi = 0, len(lines)
            while lo < hi:
                n = (lo + hi + 1) // 2
                candidate = "\n".join(lines[:n] + [marker])
                bounds = self.draw.multiline_textbbox((0, 0), candidate, **opts)
                if bounds[3] - bounds[1] <= height and bounds[2] - bounds[0] <= width:
                    lo = n
                else:
                    hi = n - 1
            body = "\n".join(lines[:lo] + [marker])
            left, top, r, b = self.draw.multiline_textbbox((0, 0), body, **opts)
        dx = (width - (r - left)) // 2 if center else 0
        dy = (height - (b - top)) // 2 if center else 0
        tile = Image.new("RGBA", (width, height))
        ImageDraw.Draw(tile).multiline_text((dx-left, dy-top), body, fill=color, **opts)
        self.image.alpha_composite(tile, (x, y))

    def icon(self, rect, value):
        name = plain(getattr(value, "name", value)).replace("\\", "/")
        path = PurePosixPath(name)
        if not name or path.is_absolute() or ".." in path.parts or ":" in name:
            return False
        candidates = [name] if "/" in name else [f"{DAILY_ICON_DIR}/{name}", name]
        filename = next((found for key in candidates if (found := finders.find(key))), None)
        if not filename:
            return False
        x, y, r, b = self.box(rect)
        with Image.open(filename) as src:
            icon = src.convert("RGBA")
        ratio = min((r-x) / icon.width, (b-y) / icon.height)
        icon = icon.resize((max(1, round(icon.width*ratio)), max(1, round(icon.height*ratio))),
                           Image.Resampling.LANCZOS)
        self.image.alpha_composite(icon, ((x+r-icon.width)//2, (y+b-icon.height)//2))
        return True

    def finish(self):
        if not self.continued:
            return self.image
        pad = max(1, round(22 * self.scale))
        face = font(self.regular, max(1, round(16 * self.scale)))
        heading = font(self.bold, max(1, round(18 * self.scale)))
        blocks = []
        for i, (label, value) in enumerate(self.continued, 1):
            for text, f in ((f"[{i}] {label}", heading), (value, face)):
                body = "\n".join(wrap(self.draw, text, f, self.image.width - 2 * pad))
                spacing = max(1, pad // 5)
                left, top, _, bottom = self.draw.multiline_textbbox((0, 0), body, font=f, spacing=spacing)
                blocks.append((body, f, left, top, bottom-top, spacing))
        output = Image.new("RGBA", (self.image.width, self.image.height + pad +
                           sum(h + pad//2 for _, _, _, _, h, _ in blocks)), "white")
        output.paste(self.image)
        draw, y = ImageDraw.Draw(output), self.image.height + pad//2
        for body, f, left, top, h, spacing in blocks:
            draw.multiline_text((pad-left, y-top), body, fill=NAVY, font=f, spacing=spacing)
            y += h + pad//2
        return output


def render(background, regular, bold, data):
    c = ForecastCanvas(background, regular, bold)
    c.text("Issued", (826, 191, 1038, 245), joined(data["date"], data["time"], sep="\n"),
           size=19, bold=True, center=True, color="white")
    c.text("Outlook heading", (34, 324, 165, 351), "24-HR OUTLOOK", size=15, bold=True, color=TEAL)
    c.text("24-hour outlook", (34, 358, 164, 518), data["outlook"], size=15)
    c.text("General situation", (186, 358, 397, 518), data["situation"])
    c.text("24-hour forecast", (421, 358, 725, 518), data["forecast"])
    c.text("Weather alerts", (764, 322, 1241, 406), data["alerts"])
    c.text("Tropical weather outlook", (764, 486, 1073, 573), data["tropical"])
    for x, day in zip((33, 213, 394, 574), data["days"]):
        date = day["date"]

        def cell(label, rect, value, size, minimum=11):
            l, t, r, b = rect
            c.text(f"{date} • {label}", (x+l,t,x+r,b), value, size=size,
                   minimum=minimum, center=True)

        cell("Date", (0, 600, 149, 633), date, 18)
        for i, period in enumerate(("day", "night")):
            l = i * 74
            if not c.icon((x+l+4, 655, x+l+69, 724), day.get(period + "_icon")):
                cell(period, (l+2, 655, l+72, 724), MISSING, 15)
        if day.get("description"):
            cell("Conditions", (0, 727, 149, 766), day["description"], 13)
        cell("Wind", (34, 767, 149, 799), day.get("wind"), 13)
        cell("Coast", (1, 826, 73, 868), day.get("coast"), 15)
        cell("Inland", (77, 826, 148, 868), day.get("inland"), 15)
    m = data["marine"]
    for key, rect, size, center in (
        ("synopsis", (770, 675, 1240, 729), 16, False),
        ("winds", (811, 766, 940, 795), 14, True),
        ("sea", (998, 766, 1082, 795), 14, True),
        ("waves", (1138, 766, 1241, 795), 14, True),
        ("sst", (813, 827, 951, 868), 18, True),
        ("sunrise", (1002, 825, 1096, 843), 14, True),
        ("sunset", (1002, 860, 1096, 878), 14, True),
        ("moonrise", (1139, 825, 1244, 843), 14, True),
        ("moonset", (1139, 860, 1244, 878), 14, True),
    ):
        c.text("Marine " + key, rect, m.get(key), size=size, center=center)
    return c.finish()


def general_forecast_image(request, id):
    forecast = get_object_or_404(models.ForecastGeneral, id=id)
    background = finders.find("images/daily_weather_bg.png")
    if not background:
        raise FileNotFoundError("Missing static image: images/daily_weather_bg.png")
    font_dir = Path(settings.BASE_DIR) / "static" / "fonts"
    with Image.open(background) as template:
        image = render(template, font_dir / "OpenSans-Regular.ttf",
                       font_dir / "OpenSans-Bold.ttf", forecast_panels(forecast))
    filename = f"General_Forecast_{forecast.forecast_date:%Y-%m-%d}_{forecast.forecast_time:%H%M}_NMS_BZ.png"
    directory = Path(settings.MEDIA_ROOT) / "general_forecast" / "images"
    directory.mkdir(parents=True, exist_ok=True)
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    payload = buffer.getvalue()
    with NamedTemporaryFile(dir=directory, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        path.write_bytes(payload)
        if settings.FILE_UPLOAD_PERMISSIONS is not None:
            path.chmod(settings.FILE_UPLOAD_PERMISSIONS)
        os.replace(path, directory / filename)
    finally:
        path.unlink(missing_ok=True)
    response = HttpResponse(payload, content_type="image/png")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response
