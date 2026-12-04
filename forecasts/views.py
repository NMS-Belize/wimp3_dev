import os, json, re
from click import style

from datetime import timezone, timedelta, datetime

from django.conf import settings
from django.contrib import messages
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Prefetch
from django.http import JsonResponse, FileResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.test import RequestFactory
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_POST

from io import BytesIO

from django_tables2 import RequestConfig

from pathlib import Path
from PIL import Image as PILImage, ImageDraw, ImageFont

from reportlab.lib import styles
from rest_framework import status, viewsets
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

from .forecast_image_old import general_forecast_image

from forecasts.forms import (DistrictForecastDetailsForm, DistrictForecastForm, DistrictForecastInstructionsCategoryForm, DistrictForecastInstructionsForm, DistrictForecastPublishForm, 
                             MunicipalityForecastForm, MunicipalityZoneForm, MunicipalityForecastPublishForm, MunicipalityForecastDetailEditForm, 
                             SeverityForm, ProbabilityForm, WindDirectionForm, WindConditionForm, SeaStateForm, 
                             GeneralForecastCategoryForm, ForecastGeneralForm, ForecastDiscussionForm, 
                             ForecastMarineForm, MarineForecastDetailsCategoryForm, MarineForecastCategoryForm,
                            MoonMovementForm, MoonDayTimeCategoryForm, 
                            SunMovementForm, SunDayTimeCategoryForm,
                            TideLevelForm, TideDayTimeCategoryForm
)
from forecasts.tables import (DistrictForecastDetailsTable, DistrictForecastTable, MunicipalityForecastTable, MunicipalityForecastDetailsTable, MunicipalityZoneTable, WeatherConditionsTable, 
                              InstructionsCategoryTable, SeverityTable, ProbabilityTable, InstructionsTable, WindDirectionTable, WindConditionTable, SeaStateTable, 
                              ForecastGeneralTable, ForecastGeneralCategoryTable, ForecastDiscussionTable, ForecastDailyTable,
                              ForecastMarineTable, ForecastMarineCategoryTable, ForecastMarineEntryDetailsTable, 
                              TidesTable, TideLevelTable, TideDayTimeCategoryTable, TidesAllTable,
                              SunTable,  SunDayTimeCategoryTable, SunMoveCategoryTable, 
                              MoonTable, MoonDayTimeCategoryTable, MoonMoveCategoryTable
)
from forecasts.models import (
    ForecastGeneral, ForescastGeneralCategory, WindDirection, WindCondition, SeaState,
    MunicipalityForecast, MunicipalityZone, MunicipalityForecastDetails, WeatherConditions, WindSpeed, 
    ForecastDiscussion, ForecastDaily, 
    ForecastMarine, ForecastMarineCategory, ForecastMarineDetailsCategory, 
    ForecastMarineDetails,
    Tides, TideDayCategory, TideLevelCategory, 
    SunRiseSet, MoonRiseSet, SunDayCategory, 
    MoonDayCategory, SunMovementCategory, MoonMovementCategory, 
    DistrictForecast, DistrictForecastInstructions, DistrictForecastDetails, DistrictForecastInstructionsCategory, 
    Severity, Probability
)

from forecasts.filters import ForecastGeneralFilter, ForecastMarineFilter, ForecastMunicipalityFilter, DistrictForecastFilter
from system_core.models import District

from forecasts.serializers import DistrictForecastSerializer, DistrictForecastDetailsSerializer, GeneralForecastSerializer, MarineForecastSerializer, MarineForecastDetailsSerializer, MunicipalityForecastSerializer

PAGE_WIDTH, PAGE_HEIGHT = letter

pdfmetrics.registerFont(TTFont("OpenSans-Regular","static/fonts/OpenSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("OpenSans-Light","static/fonts/OpenSans-Light.ttf"))
pdfmetrics.registerFont(TTFont("OpenSans-SemiBold","static/fonts/OpenSans-SemiBold.ttf"))
pdfmetrics.registerFont(TTFont("OpenSans-Bold","static/fonts/OpenSans-Bold.ttf"))

def index(request):

    buttons_main = [
        {
            "url_view": reverse("forecasts:general_forecast_list"),
            "url_add": reverse("forecasts:general_forecast_entry_new"),
            "image": static("/button_icons/forecast.png"),
            "text": "General Weather Forecasts",
            "permission_view": "forecasts.view_forecastgeneral",
            "permission_add": "forecasts.add_forecastgeneral",
            "permission_change": "forecasts.change_forecastgeneral",
            "permission_delete": "forecasts.delete_forecastgeneral"
        },
        {
            "url_view": reverse("forecasts:marine_forecast_list"),
            "url_add": reverse("forecasts:marine_forecast_entry"),
            "image": static("/button_icons/marine-forecast.png"),
            "text": "Marine Forecast",
            "permission_view": "forecasts.view_forecastmarine",
            "permission_add": "forecasts.add_forecastmarine",
            "permission_change": "forecasts.change_forecastmarine",
            "permission_delete": "forecasts.delete_forecastmarine",
        },
        {
            "url_view": reverse("forecasts:district_forecast_list"),
            "url_add": reverse("forecasts:district_forecast_entry"),
            "image": static("/button_icons/district-forecast.png"),
            "text": "District Forecast",
            "permission_view": "forecasts.view_districtforecast",
            "permission_add": "forecasts.add_districtforecast",
            "permission_change": "forecasts.change_districtforecast",
            "permission_delete": "forecasts.delete_districtforecast",
        },
        {
            "url_view": reverse("forecasts:municipality_forecast_list"),
            "url_add": reverse("forecasts:municipality_forecast_entry"),
            "image": static("/button_icons/municipality.png"),
            "text": "Municipality Forecast",
            "permission_view": "forecasts.view_municipalityforecast",
            "permission_add": "forecasts.add_municipalityforecast",
            "permission_change": "forecasts.change_municipalityforecast",
            "permission_delete": "forecasts.delete_municipalityforecast",
        },
        {
            "url_view": reverse("forecasts:forecast_daily_list"),
            "url_add": reverse("forecasts:municipality_forecast_entry"),
            "image": static("/button_icons/municipality.png"),
            "text": "Daily Forecast",
            "permission_view": "forecasts.view_forecastdaily",
            "permission_add": "forecasts.add_forecastdaily",
            "permission_change": "forecasts.change_forecastdaily",
            "permission_delete": "forecasts.delete_forecastdaily",
        },
        {
            "url_view": reverse("forecasts:discussion_list"),
            "url_add": reverse("forecasts:discussion_entry"),
            "image": static("/button_icons/qa.png"),
            "text": "Forecast Discussion",
            "permission_view": "forecasts.view_forecastdiscussion",
            "permission_add": "forecasts.add_forecastdiscussion",
            "permission_change": "forecasts.change_forecastdiscussion",
            "permission_delete": "forecasts.delete_forecastdiscussion",
        }
    ]

    buttons_parameters = [
        {
            "url_view": reverse("forecasts:general_forecast_category_list"),
            "url_add": reverse("forecasts:general_forecast_category_entry"),
            "image": static("/button_icons/day-and-night.png"),
            "text_cat": "General Forecast",
            "text": "Category",
            "permission_view": "forecasts.view_forescastgeneralcategory",
            "permission_add": "forecasts.add_forescastgeneralcategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:marine_forecast_category_list"),
            "url_add": reverse("forecasts:marine_forecast_category_entry"),
            "image": static("/button_icons/day-and-night.png"),
            "text_cat": "Marine Forecast",
            "text": "Category",
            "permission_view": "forecasts.view_forescastmarinecategory",
            "permission_add": "forecasts.add_forescastmarinecategory",
            "parameters_group": 2
        },
        {
            "url_view": reverse("forecasts:marine_forecast_details_category_list"),
            "url_add": reverse("forecasts:marine_forecast_details_category_entry"),
            "image": static("/button_icons/classification.png"),
            "text_cat": "Marine Forecast",
            "text": "Details Category",
            "permission_view": "forecasts.view_forecastmarinedetails",
            "permission_add": "forecasts.add_forecastmarinedetails",
            "parameters_group": 2
        },
        {
            "url_view": reverse("forecasts:sea_state_list"),
            "url_add": reverse("forecasts:sea_state_entry"),
            "image": static("/button_icons/ocean.png"),
            "text_cat": "Marine Forecast",
            "text": "Sea State",
            "permission_view": "forecasts.view_seastates",
            "permission_add": "forecasts.add_seastate",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:instructions_list"),
            "url_add": reverse("forecasts:instructions_entry"),
            "image": static("/button_icons/options.png"),
            "text_cat": "District Forecast",
            "text": "Instructions Category",
            "permission_view": "forecasts.view_districtforecastinstructions",
            "permission_add": "forecasts.add_districtforecastinstructions",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:instructions_category_list"),
            "url_add": reverse("forecasts:instructions_category_entry"),
            "image": static("/button_icons/productivity.png"),
            "text_cat": "District Forecast",
            "text": "Instructions",
            "permission_view": "forecasts.view_districtforecastinstructionscategory",
            "permission_add": "forecasts.add_districtforecastinstructionscategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:municipality_area_list"),
            "url_add": reverse("forecasts:municipality_area_entry"),
            "image": static("/button_icons/district.png"),
            "text_cat": "Municipality Forecast",
            "text": "Area/Zone",
            "permission_view": "forecasts.view_municipalityzone",
            "permission_add": "forecasts.add_municipalityzone",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:wind_direction_list"),
            "url_add": reverse("forecasts:wind_direction_entry"),
            "image": static("/button_icons/compass.png"),
            "text_cat": "Municipality Forecast",
            "text": "Wind Direction",
            "permission_view": "forecasts.view_winddirection",
            "permission_add": "forecasts.add_winddirection",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:wind_speed_list"),
            #"url_add": reverse("forecasts:wind_speed_entry"),
            "image": static("/button_icons/barometer.png"),
            "text_cat": "Municipality Forecast",
            "text": "Wind Speed",
            "permission_view": "forecasts.view_windspeed",
            "permission_add": "forecasts.add_windspeed",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:wind_condition_list"),
            "url_add": reverse("forecasts:wind_condition_entry"),
            "image": static("/button_icons/wind.png"),
            "text_cat": "Municipality Forecast",
            "text": "Wind Conditions",
            "permission_view": "forecasts.view_windcondition",
            "permission_add": "forecasts.add_windcondition",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:weather_conditions_list"),
            #"url_add": reverse("forecasts:weather_conditions_entry"),
            "image": static("/button_icons/meteorology.png"),
            "text_cat": "Municipality Forecast",
            "text": "Weather Conditions",
            "permission_view": "forecasts.view_weatherconditions",
            "permission_add": "forecasts.add_weatherconditions",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:tide_day_category_list"),
            "url_add": reverse("forecasts:tide_day_category_entry"),
            "image": static("/button_icons/tide.png"),
            "text_cat": "Tides",
            "text": "Day/Time Category",
            "permission_view": "forecasts.view_tides",
            "permission_add": "forecasts.add_tides",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:tide_level_category_list"),
            "url_add": reverse("forecasts:tide_level_category_entry"),
            "image": static("/button_icons/moonrise.png"),
            "text_cat": "Tides",
            "text": "Level Category",
            "permission_view": "forecasts.view_tidelevelcategory",
            "permission_add": "forecasts.add_tidelevelcategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:sun_day_category_list"),
            "url_add": reverse("forecasts:sun_day_category_entry"),
            "image": static("/button_icons/sun.png"),
            "text_cat": "Sun",
            "text": "Day/Time Category",
            "permission_view": "forecasts.view_sundaycategory",
            "permission_add": "forecasts.add_sundaycategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:sun_move_category_list"),
            "url_add": reverse("forecasts:sun_move_category_entry"),
            "image": static("/button_icons/sun-move.png"),
            "text_cat": "Sun",
            "text": "Movement Category",
            "permission_view": "forecasts.view_sunmovementcategory",
            "permission_add": "forecasts.add_sunmovementcategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:moon_move_category_list"),
            "url_add": reverse("forecasts:moon_move_category_entry"),
            "image": static("/button_icons/moonrise.png"),
            "text_cat": "Moon",
            "text": "Movement Category",
            "permission_view": "forecasts.view_moonmovementcategory",
            "permission_add": "forecasts.add_moonmovementcategory",
            "parameters_group": 1
        },
        {
            "url_view": reverse("forecasts:moon_day_category_list"),
            "url_add": reverse("forecasts:moon_day_category_entry"),
            "image": static("/button_icons/tide.png"),
            "text_cat": "Moon",
            "text": "Day/Time Category",
            "permission_view": "forecasts.view_moondaycategory",
            "permission_add": "forecasts.add_moondaycategory",
            "parameters_group": 1
        },
    ]
    
    # Add permission status to each button
    for button in buttons_main:
        button["has_permission_view"] = request.user.has_perm(button["permission_view"])
        button["has_permission_add"] = request.user.has_perm(button["permission_add"])

    for buttonp in buttons_parameters:
        buttonp["has_permission_view"] = request.user.has_perm(buttonp["permission_view"])
        buttonp["has_permission_add"] = request.user.has_perm(buttonp["permission_add"])

    context = {
        'page_name':    'Weather Forecasts',
        'buttons_view': buttons_main,
        'buttons_add':  buttons_main,
        'buttons_p_view': buttons_parameters,
        'buttons_p_add': buttons_parameters
    }
    return render(request, 'forecasts_home.html', context)

############# GENERAL WEATHER FORECASTS: Main Entries #############
def general_forecast_list(request, id=None):
    page_name = "General Weather Forecasts"
    qs = ForecastGeneral.objects.all().order_by('forecast_date', 'forecast_time')

    filterset = ForecastGeneralFilter(request.GET, queryset=qs)
        
    table = ForecastGeneralTable(filterset.qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(ForecastGeneral, id=id)

    return render(request, 'general-weather-forecast/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        "filter": filterset,
        'new_url':  reverse('forecasts:general_forecast_entry_new'),
        'back_url': reverse('forecasts:index'),
        'webpage_url': "forecast/general-weather-forecast/",
        'api_url':  reverse('general-weather-forecast-list'),
    })

def general_forecast_entry(request, id=None):

    page_name = "General Forecast Entry"
    audio_url = None

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastGeneral, id=id)
        previous_entry  = (ForecastGeneral.objects.filter(id__lt=entry.id).order_by('-id').first())
        next_entry      = (ForecastGeneral.objects.filter(id__gt=entry.id).order_by('id').first())

        # 1. Current FileField upload
        if entry.audio_file:
            try:
                if os.path.exists(entry.audio_file.path):
                    audio_url = entry.audio_file.url
            except (ValueError, OSError):
                pass

        # 2. Check legacy/pre-stored audio file
            if not audio_url and entry.forecast_date and entry.forecast_time:
        
                legacy_filename = (f"{entry.forecast_date}_{entry.forecast_time.strftime('%H%M_%p')}_NMS_BZ.mp3")
        
                legacy_path = os.path.join(settings.MEDIA_ROOT, "forecast", "general", "audio", legacy_filename)
        
                if os.path.exists(legacy_path):
                    audio_url = (f"{settings.MEDIA_URL}forecast/general/audio/{legacy_filename}")

    else:
        entry = None
        previous_entry  = None
        next_entry      = None

    if request.method == 'POST':
        form = ForecastGeneralForm(request.POST, request.FILES, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)
            audio_field = ForecastGeneral._meta.get_field("audio_file")

            # New record
            if saved_entry.pk is None:
                saved_entry.created_by = request.user

            # CREATE + UPDATE
            saved_entry.updated_by = request.user

            # If this forecast is being published,
            # unpublish all other forecasts first
            if form.cleaned_data.get("is_published"):
                ForecastGeneral.objects.exclude(pk=saved_entry.pk).update(is_published=False)

            saved_entry.save()

            form.save_m2m()

            # Generate PDF after successful commit
            transaction.on_commit(
                lambda forecast_id=saved_entry.id:
                    general_forecast_generate_pdf(request,forecast_id,auto_generate=True)
            )
            #messages.success(request, "Forecast Details saved successfully.")

            action = request.POST.get("submit_action")

            if action == "continue":
                messages.success(request,"General Weather Forecast saved successfully.")
                return redirect('forecasts:general_forecast_entry', saved_entry.id)
            elif action == "close":
                messages.success(request,"General Weather Forecast saved successfully.")
                return redirect("forecasts:general_forecast_list")
        else:
            messages.error(request, f"Entry could not be saved: {form.errors.as_text()}")

    else:
        form = ForecastGeneralForm(instance=entry)

    return render(request, 'general-weather-forecast/entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'General Weather Forecast',
        'new_url':      reverse('forecasts:general_forecast_list'),
        'back_url':     reverse('forecasts:general_forecast_list'),
        'form': form,
        'entry': entry,
        "audio_url": audio_url,
        'previous_entry': previous_entry,
        'next_entry': next_entry,
    })

def general_forecast_delete(request, id):
    
    entry = get_object_or_404(ForecastGeneral, id=id)

    qs = ForecastGeneral.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "DELETE General Weather Forecast Entry"

    if request.method == "POST":
        entry.delete()
        messages.success(request, f"Record {id} deleted successfully.")
        return redirect('forecasts:general_forecast_list')  # redirect anywhere you prefer
        
    return render(request, "general-weather-forecast/entry_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'details': qs
    })

def general_forecast_generate_pdf(request, id=None, auto_generate=False):

    forecast = get_object_or_404(ForecastGeneral, id=id)
    print(forecast.wind_direction_m2m)

    # Folder where PDF will be saved
    folder_path = os.path.join(settings.MEDIA_ROOT, "forecast", "general", "doc")
    os.makedirs(folder_path, exist_ok=True)

    # Full PDF file path
    filename = (
        f"General_Forecast_"
        f"{forecast.forecast_date}_"
        f"{forecast.forecast_time.strftime('%I%M_%p')}_"
        f"NMS_BZ.pdf"
    )
    file_path = os.path.join(folder_path, filename)

    doc = SimpleDocTemplate(file_path, pagesize=letter, leftMargin=0.5 * inch, rightMargin=0.5 * inch, topMargin=1.8 * inch, bottomMargin=0.5 * inch)

    styles = getSampleStyleSheet()
    elements = []

    main_title  = ParagraphStyle("MainTitle",   parent = styles["Title"],   fontName = "OpenSans-SemiBold", fontSize = 14, leading = 20, alignment = TA_LEFT, textColor = "#00537A", spaceAfter = 4)
    date_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 10, alignment = TA_RIGHT, textColor = "#235558", spaceAfter = 0)

    sub_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 14, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 2)

    # ALERT TITLES
    alert_title     = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 16, alignment = TA_LEFT, backColor=colors.HexColor("#f8e5e5"), textColor = "#82312f", spaceAfter = 2)
    talert_title    = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 16, alignment = TA_LEFT, backColor=colors.HexColor("#ddf2f3"), textColor = "#2c676c", spaceAfter = 2)

    # ALERT SUBTITLES
    cat_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 9, leading = 12, alignment = TA_LEFT, textColor = "#82312f", spaceAfter = 2)
    tcat_title  = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 9, leading = 12, alignment = TA_LEFT, textColor = "#235558", spaceAfter = 2)

    main_text   = ParagraphStyle("MainText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 9, leading = 14, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 5)

    foot_text   = ParagraphStyle("FootText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 8, leading = 12, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 2)
    table_head  = ParagraphStyle("TableHeader", parent = styles["Normal"],  fontName = "OpenSans-Bold",     fontSize = 9, leading = 9, spaceAfter = 0, textColor = "#000000", )
    table_first = ParagraphStyle("TableCol1",   parent = styles["Normal"],  fontName ="OpenSans-Bold",       fontSize = 10 )
    table_body  = ParagraphStyle("TableBody",   parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 10, leading = 12, spaceAfter = 0 )
    risk_text   = ParagraphStyle("RiskText",    parent = styles["Normal"],  fontName = "OpenSans-Bold",     fontSize = 10, spaceAfter = 40 )

    wind = ""

    # New M2M data: WIND DIRECTION
    if forecast.wind_direction_m2m.exists():
        wind += "-".join(forecast.wind_direction_m2m.values_list("description",flat=True))
    # Legacy JSON/string data
    elif forecast.wind_direction:
        try:
            direction_ids = json.loads(forecast.wind_direction)
            wind += "-".join(WindDirection.objects.filter(id__in=direction_ids).values_list("description",flat=True))
        except (json.JSONDecodeError, TypeError):
            wind += str(forecast.wind_direction)

    # WIND SPEED
    if forecast.wind_speed is not None:
        wind += ", "
        wind += f"{forecast.wind_speed} kts"

    # New M2M data: WIND CONDITION
    if forecast.wind_condition_m2m.exists():
        wind += " | "
        wind += "-".join(forecast.wind_condition_m2m.values_list("description",flat=True))
    # Legacy JSON/string data
    elif forecast.wind_condition:
        try:
            condition_ids = json.loads(forecast.wind_condition)
            wind += " | "
            wind += "-".join(WindCondition.objects.filter(id__in=condition_ids).values_list("description",flat=True))
        except (json.JSONDecodeError, TypeError):
            wind += str(forecast.wind_condition)

    # New M2M data: WIND SHIFT DIRECTION
    if forecast.wind_shift_direction_m2m.exists():
        wind += " BECOMING "
        wind += "-".join(forecast.wind_shift_direction_m2m.values_list("description",flat=True))
    # Legacy JSON/string data
    elif forecast.wind_shift_direction:
        try:
            sdirection_ids = json.loads(forecast.wind_shift_direction)
            wind += " BECOMING "
            wind += "-".join(WindDirection.objects.filter(id__in=sdirection_ids).values_list("description",flat=True))
        except (json.JSONDecodeError, TypeError):
            wind += str(forecast.wind_shift_direction)

    wind_shift = ""

    # WIND SHIFT SPEED
    if forecast.wind_shift_speed is not None and forecast.wind_shift_speed.strip():
        wind_shift += ", "
        wind_shift += f"{forecast.wind_shift_speed} kts"

    # New M2M data
    if forecast.wind_shift_condition_m2m.exists():
        wind_shift += "-".join(forecast.wind_shift_condition_m2m.values_list("description",flat=True))
    # Legacy JSON/string data
    elif forecast.wind_shift_condition:
        try:
            shdirection_ids = json.loads(forecast.wind_shift_condition)
            wind_shift += "-".join(WindCondition.objects.filter(id__in=shdirection_ids).values_list("description",flat=True))
        except (json.JSONDecodeError, TypeError):
            wind_shift += str(forecast.wind_shift_condition)

    sea = ""

    # New M2M data: SEA STATE
    if forecast.sea_state_m2m.exists():
        sea += "-".join(forecast.sea_state_m2m.values_list("description",flat=True))
    # Legacy JSON/string data
    elif forecast.sea_state:
        try:
            sea_state_ids = json.loads(forecast.sea_state)
            sea += "-".join(SeaState.objects.filter(id__in=sea_state_ids).values_list("description",flat=True))
        except (json.JSONDecodeError, TypeError):
            sea += str(forecast.sea_state)

    waves = ""
    
    # WAVES
    if forecast.wave is not None and forecast.wave.strip():
        waves += f"{forecast.wave} kts"

    # WAVES SHIFT
    if forecast.wave_shift is not None and forecast.wave_shift.strip():
        waves += " BECOMING "
        waves += f"{forecast.wave_shift} kts"

    if wind_shift:
        wind += wind_shift

    available_width = doc.width

    data_head = [[ Paragraph("General Weather Forecast", main_title), Paragraph(f"{forecast.forecast_date.strftime('%B %d, %Y')}, "f"{forecast.forecast_time.strftime('%I:%M %p')}", date_title) ]]

    header_table = Table(data_head, colWidths=[ available_width * 0.5, available_width * 0.5 ])

    data = [[Paragraph("WINDS", table_head), Paragraph("SEA CONDITIONS", table_head), Paragraph("WAVES <font size='8'>(MIN)</font>", table_head) ]]
    data.append([ Paragraph(wind, table_body), Paragraph(sea, table_body), Paragraph(waves, table_body) ])

    table = Table(data, colWidths=[ available_width * 0.32, available_width * 0.35, available_width * 0.32 ], repeatRows = 1)

    style = TableStyle([
        #("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ffffff")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("ALIGN", (1, 1), (4, -1), "CENTER"),
        #("VALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("ALIGN", (0, 1), (-1, -1), "LEFT"),
        
        # Data rows
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        #("GRID", (0, 0), (-1, -1), 0.5, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ])

    for row in range(2, len(data), 2):
        style.add("LINEBELOW",(0, row),(-1, row),0.5, colors.HexColor("#b2d9d0"))
    
    forecaster = ""
    if forecast.created_by:
        forecaster = forecast.created_by.get_full_name() or forecast.created_by.username

    header_table.setStyle(style)
    elements.append(header_table)
    elements.append(Spacer(1, 6))

    elements.append(Paragraph(f"General Situation", sub_title))
    elements.append(Paragraph(f"{forecast.general_situation}", main_text))
    elements.append(Spacer(1, 6))

    elements.append(Paragraph(f"24-Hour Forecast", sub_title))
    elements.append(Paragraph(f"{forecast.twenty_four_hour_forecast}", main_text))
    elements.append(Spacer(1, 6))

    table.setStyle(style)
    elements.append(Paragraph(f"Marine Conditions", sub_title))
    elements.append(table)
    elements.append(Spacer(1, 12))
            
    # New M2M data: Tropical Weather Outlook
    if forecast.cap_alerts.exists():

        elements.append(Paragraph(f"&nbsp;&nbsp;*** Alerts & Advisories ***", alert_title))

        for alert in forecast.cap_alerts.all():
            elements.append(Paragraph(f"{alert.headline}", cat_title))

            if alert.description:
                elements.append(Paragraph(f"{alert.description}", main_text))

            elements.append(Spacer(1, 6))

    elements.append(Paragraph(f"Outlook", sub_title))
    elements.append(Paragraph(f"{forecast.outlook}", main_text))
    elements.append(Spacer(1, 6))

    tropical_weather_outlook = ""
        
    # New M2M data: Tropical Weather Outlook
    if forecast.tropical_alerts.exists():

        elements.append(Paragraph("&nbsp;&nbsp;*** Tropical Weather Outlook ***", talert_title))

        for storm in forecast.tropical_alerts.all():

            # Storm name
            if storm.storm_name or storm.storm_category:
                elements.append(Paragraph(f"<b>{storm.storm_category}, {storm.storm_name}</b>", tcat_title))

            # Description
            if storm.description:
                elements.append(Paragraph(f"{storm.description}", main_text))

            # Space between storms
            elements.append(Spacer(1, 6))
        
    elements.append(Paragraph(f"Forecaster: {forecaster} | Date Created: {forecast.created_datetime.strftime('%B %d, %Y, %I:%M %p')} | Last Updated: {forecast.updated_datetime.strftime('%B %d, %Y, %I:%M %p')}", foot_text))

    doc.build(elements,
        onFirstPage=add_background_wafs_full,
        onLaterPages=add_background_wafs_full
    )
    available_width = doc.width

    # Return saved PDF as download
    #return FileResponse(open(file_path, "rb"), as_attachment=False, filename=filename)

    #messages.success(request, "PDF saved successfully.")

    #return redirect("forecasts:general_forecast_list")
    # AUTOMATIC GENERATION - No redirect
    if auto_generate:
        return file_path

    # MANUAL GENERATION - Redirect to list
    messages.success(request, "PDF saved successfully.")

    return redirect("forecasts:general_forecast_list")

def draw_wrapped_text(draw,text,x,y,font,fill,max_width,line_spacing=12):

    words = text.split()
    line = ""

    for word in words:

        test_line = f"{line} {word}".strip()

        bbox = draw.textbbox((0, 0),test_line,font=font)

        width = bbox[2] - bbox[0]

        if width <= max_width:
            line = test_line

        else:
            draw.text((x, y),line,font=font,fill=fill)

            bbox = draw.textbbox((0, 0),line,font=font)

            line_height = bbox[3] - bbox[1]

            y += line_height + line_spacing
            line = word

    if line:
        draw.text((x, y),line,font=font,fill=fill)

        bbox = draw.textbbox((0, 0),line,font=font)

        y += (bbox[3] - bbox[1]) + line_spacing

    return y

'''def general_forecast_image(request, id):

    forecast = get_object_or_404(ForecastGeneral, id=id)
    background_path = finders.find("images/daily_weather_bg.png")

    if not background_path:
        raise FileNotFoundError("General forecast background image not found.")

    image = PILImage.open(background_path).convert("RGBA")

    # Get dimensions directly from the background
    WIDTH, HEIGHT = image.size

    # Drawing layer
    draw = ImageDraw.Draw(image)

    # IMAGE SETTINGS
    #WIDTH = 1600
    #HEIGHT = 900

    #image   = PILImage.new("RGB", (WIDTH, HEIGHT), "#EAF4F8")
    #draw    = ImageDraw.Draw(image)

    # FONTS
    # Change these paths if necessary
    font_dir        = Path(settings.BASE_DIR) / "static" / "fonts"
    font_light     = font_dir / "OpenSans-Light.ttf"
    font_regular    = font_dir / "OpenSans-Regular.ttf"
    font_bold       = font_dir / "OpenSans-Bold.ttf"
    font_semibold   = font_dir / "OpenSans-SemiBold.ttf"

    title_font      = ImageFont.truetype(str(font_bold),26)
    heading_font    = ImageFont.truetype(str(font_bold),20)
    normal_font     = ImageFont.truetype(str(font_regular),16)
    small_font      = ImageFont.truetype(str(font_regular),14)

    # COLORS - WIMP3 STYLE
    NAVY = "#0B1E33"
    TEAL = "#013C58"
    AQUA = "#229EBD"
    LIGHT_AQUA = "#63BBCF"
    WHITE = "#FFFFFF"
    GREY = "#5F6B73"

    SPACE = 30

    y = 140

    
    #draw.rectangle([(0, 0), (WIDTH, 100)],fill=NAVY)

    # TITLE
    draw.text((70, y),"GENERAL WEATHER FORECAST",font=title_font, fill=NAVY)
    bbox = draw.textbbox((70, y),"GENERAL WEATHER FORECAST",font=normal_font)
    y = bbox[3] + 35

    # DATE / TIME
    forecast_date = forecast.forecast_date.strftime("%b %d, %Y")
    forecast_time = forecast.forecast_time.strftime("%I:%M %p")

    draw.text((70, y),f"Date: {forecast_date}, {forecast_time}",font=heading_font,fill=TEAL)
    bbox = draw.textbbox((70, y),"",font=normal_font)
    y = bbox[3] + SPACE

    # ADD GENERAL SITUATION
    draw.text((70, y),"General Situation",font=heading_font,fill=TEAL)
    bbox = draw.textbbox((70, y),"",font=normal_font)
    y = bbox[3] + SPACE

    
    situation = getattr(forecast,"general_situation","No general situation available.")
    y = draw_wrapped_text(draw,str(situation),70,y,normal_font,NAVY,max_width=1450)

    # 24HR WEATHER FORECAST
    y += 60
    draw.text((70, y),"24-Hour Forecast",font=heading_font,fill=TEAL)
    y += 30
    forecast_text = getattr(forecast,"twenty_four_hour_forecast","No forecast available.")
    draw_wrapped_text(draw,str(forecast_text),70,y,normal_font,NAVY,max_width=1450)

    # 24HR WEATHER FORECAST
    y += 60
    draw.text((70, y),"24-Hour Outlook",font=heading_font,fill=TEAL)
    y += 30
    outlook = getattr(forecast,"outlook","No forecast available.")
    draw_wrapped_text(draw,str(outlook),70,y,normal_font,NAVY,max_width=1450)

    # FOOTER
    footer_y = HEIGHT - 80

    #draw.rectangle([(0, footer_y), (WIDTH, HEIGHT)],fill=TEAL)

    draw.text((70, footer_y + 25),"National Meteorological Service of Belize",font=small_font,fill=WHITE)

    # SAVE TO MEDIA DIRECTORY
    filename = (
        f"General_Forecast_"
        f"{forecast.forecast_date.strftime('%Y-%m-%d')}_"
        f"{forecast.forecast_time.strftime('%H%M')}_"
        f"NMS_BZ.png"
    )

    directory = Path(settings.MEDIA_ROOT) / "general_forecast" / "images"
    directory.mkdir(parents=True, exist_ok=True)

    filepath = directory / filename

    image.save(filepath, format="PNG", optimize=True)

    # WRITE PNG TO BROWSER
    buffer = BytesIO()

    image.save(buffer,format="PNG",optimize=True)

    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(),content_type="image/png")
    # inline = display image in browser
    response["Content-Disposition"] = (f'inline; filename="{filename}"')
    return response'''

def general_forecast_toggle_is_published(request, id):
    record = get_object_or_404(ForecastGeneral, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        ForecastGeneral.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("forecasts:general_forecast_list")

@require_POST
def general_forecast_toggle_is_published_ajax(request, id):
    record = get_object_or_404(ForecastGeneral, id=id)

    is_published = request.POST.get("is_published") == "true"

    if is_published:
        ForecastGeneral.objects.exclude(id=record.id).update(is_published=False)

    record.is_published = is_published
    record.save(update_fields=["is_published"])

    return JsonResponse({
        "success": True,
        "is_published": record.is_published
    })

############# GENERAL FORECASTS: Category #############
def general_forecast_category_list(request, id=None):
    page_name = "General Forecast Categories"
    qs = ForescastGeneralCategory.objects.all().order_by('id')

    table = ForecastGeneralCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        #'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:general_forecast_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'district-forecast/parameters_table_list.html', context)

def general_forecast_category_entry(request, id=None):

    page_name = "General Forecast Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForescastGeneralCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = GeneralForecastCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:general_forecast_category_list', saved_entry.id)
        
    else:
        form = GeneralForecastCategoryForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'General Weather Forecast Categories',
        'new_url':      reverse('forecasts:general_forecast_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:general_forecast_category_list'),
        'form': form,
        'entry': entry
    })

def general_forecast_category_delete(request, id):
    
    entry = get_object_or_404(ForescastGeneralCategory, id=id)

    qs = ForescastGeneralCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "General Forecast Categories Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:general_forecast_category_list')  # redirect anywhere you prefer

    return render(request, "district-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:general_forecast_category_list'),
        'details': qs
    })

def is_admin(user):
    return user.is_authenticated and user.is_staff

@login_required
@user_passes_test(is_admin)
@require_POST
def import_general_weather_forecast_categories(request):
    try:
        call_command("import_forecast_general_category")
        messages.success(request,"General Weather Forecast Categories imported successfully.")

    except Exception as error:
        messages.error(request,f"General Weather Forecast Categories import failed: {error}")

    return redirect("forecasts:index")

############# FORECAST DAILY #############
def forecast_daily_list(request, id=None):

    page_name = "Daily Forecasts"
    qs = ForecastDaily.objects.all().order_by('forecast_date')

    filterset = ForecastGeneralFilter(request.GET, queryset=qs)
        
    table = ForecastDailyTable(filterset.qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(ForecastDaily, id=id)

    return render(request, 'daily-forecast/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        "filter": filterset,
        'new_url':  reverse('forecasts:discussion_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url':  reverse('general-weather-forecast-list'),
    })

def daily_forecast_toggle_is_published(request, id):
    record = get_object_or_404(ForecastDaily, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        #ForecastDaily.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("forecasts:daily_forecast_list")

############# FORECAST DISCUSSION #############
def discussion_list(request, id=None):
    page_name = "Forecast Discussions"
    qs = ForecastDiscussion.objects.all().order_by('forecast_date', 'forecast_time')

    filterset = ForecastGeneralFilter(request.GET, queryset=qs)
        
    table = ForecastDiscussionTable(filterset.qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(ForecastDiscussion, id=id)

    return render(request, 'discussion/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        "filter": filterset,
        'new_url':  reverse('forecasts:discussion_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url':  reverse('general-weather-forecast-list'),
    })

def discussion_entry(request, id=None):

    page_name = "Forecast Discussion Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastDiscussion, id=id)
    else:
        entry = None

    if request.method == 'POST':

        form = ForecastDiscussionForm(request.POST, instance=entry)

        if form.is_valid():

            saved_entry = form.save(commit=False)

            if not saved_entry.pk:
                saved_entry.created_by = request.user

            saved_entry.updated_by = request.user
            saved_entry.save()

            action = request.POST.get("submit_action")

            if action == "continue":
                messages.success(request,"Forecast discussion saved successfully.")
                return redirect("forecasts:discussion_entry", saved_entry.id)
            elif action == "close":
                messages.success(request,"Forecast discussion saved successfully.")
                return redirect("forecasts:discussion_list")
        else:
            messages.error(request,f"ERRORS:{form.errors}")
            #return redirect('forecasts:discussion_list', saved_entry.id)
        
    else:
        form = ForecastDiscussionForm(instance=entry)

    return render(request, 'discussion/entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Forecast Discussions',
        'new_url':      reverse('forecasts:discussion_entry'),
        'back_url':     reverse('forecasts:discussion_list'),
        'form': form,
        'entry': entry
    })

def discussion_entry_view(request, id=None):

    page_name = "Forecast Discussion"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastDiscussion, id=id)
        forecast_date = entry.general_forecast
    else:
        entry = None
        forecast_date = None
        
    return render(request, 'discussion/entry_form_view.html', {
        'page_name':    page_name,
        'prev_page':    'Forecast Discussions',
        'new_url':      reverse('forecasts:discussion_entry'),
        'back_url':     reverse('forecasts:discussion_list'),
        'entry': entry
    })

def discussion_delete(request, id):
    
    entry = get_object_or_404(ForecastDiscussion, id=id)

    qs = ForecastDiscussion.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Forecast Discussion Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:discussion_list')  # redirect anywhere you prefer

    return render(request, "discussion/entry_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:discussion_list'),
        'details': qs
    })

############# MARINE FORECAST / Entries #############
def marine_forecast_list(request, id=None):

    page_name = "Marine Forecasts"
    qs = ForecastMarine.objects.all().order_by("-forecast_date","-forecast_category")

    filterset = ForecastMarineFilter(request.GET, queryset=qs)
    
    table = ForecastMarineTable(filterset.qs)
    table.empty_text = "No records available"
    table.order_by = ("-forecast_date", "-forecast_category")

    RequestConfig(request).configure(table)

    return render(request, 'marine-forecast/table_list_main.html', {
        'id' : id,
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        "filter": filterset,
        'new_url':  reverse('forecasts:marine_forecast_entry'),
        'back_url': reverse('forecasts:index'),
        'api_url':  reverse('marine-forecast-list'),
    })

def marine_forecast_entry(request, id=None):

    page_name = "Marine Forecast Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastMarine, id=id)
        qsd = ForecastMarineDetails.objects.filter(marine_forecast_id=id)
        qst = Tides.objects.filter(marine_forecast_id=id)
        qss = SunRiseSet.objects.filter(marine_forecast_id=id)
        qsm = MoonRiseSet.objects.filter(marine_forecast_id=id)

        previous_entry  = (ForecastMarine.objects.filter(id__lt=entry.id).order_by('-id').first())
        next_entry      = (ForecastMarine.objects.filter(id__gt=entry.id).order_by('id').first())
    else:
        entry = None
        qsd = ForecastMarineDetails.objects.none()
        qst = Tides.objects.none()
        qss = SunRiseSet.objects.none()
        qsm = MoonRiseSet.objects.none()

        previous_entry  = None
        next_entry      = None

    #filterset = ForecastMarineFilter(request.GET, queryset=qs)
    #table = ForecastMarineTable(filterset.qs)

    details_table = ForecastMarineEntryDetailsTable(qsd,prefix="details-")
    details_table.empty_text = "No records available"
    details_table.order_by = ("id")

    tides_table = TidesTable(qst,prefix="tides-")
    tides_table.empty_text = "No records available"
    tides_table.order_by = ("id")

    sun_table = SunTable(qss,prefix="sun-")
    sun_table.empty_text = "No records available"
    sun_table.order_by = ("id")

    moon_table = MoonTable(qsm,prefix="moon-")
    moon_table.empty_text = "No records available"
    moon_table.order_by = ("id")
    
    pdf_url = None

    # 2. Check legacy/pre-stored audio file
    '''if entry.forecast_date and entry.forecast_time:

        legacy_filename = (f"Marine_Forecast_{entry.forecast_date}_{entry.forecast_time.strftime('%I%M_%p')}_NMS_BZ.mp3")
        print(legacy_filename)

        legacy_path = os.path.join(settings.MEDIA_ROOT, "forecast", "marine", "doc", legacy_filename)

        if os.path.exists(legacy_path):
            pdf_url = (f"{settings.MEDIA_URL}forecast/marine/doc/{legacy_filename}")'''

    if request.method == 'POST':
        form = ForecastMarineForm(request.POST, request.FILES, instance=entry)

        if form.is_valid():

            with transaction.atomic():

                is_new = entry is None

                saved_entry = form.save(commit=False)

                if is_new:
                    saved_entry.created_by = request.user

                # CREATE + UPDATE
                saved_entry.updated_by = request.user

                # If this forecast is being published, unpublish all other forecasts first
                if form.cleaned_data.get("is_published"):
                    ForecastMarine.objects.exclude(pk=saved_entry.pk).update(is_published=False)
                
                saved_entry.save()
                form.save_m2m()

                if is_new:
                    marine_details_category = ForecastMarineDetailsCategory.objects.all().order_by("id")[:5]
                    
                    for d in marine_details_category:
                        ForecastMarineDetails.objects.get_or_create(marine_forecast=saved_entry,marine_category=d)

                    tide_day = TideDayCategory.objects.all().order_by("id")[:2]
                    tide_category = TideLevelCategory.objects.all().order_by("id")[:2]

                    for td in tide_day:
                        for t in tide_category:
                            Tides.objects.get_or_create(marine_forecast=saved_entry, tide_level_category=t, tide_day_category=td)

                    sun_category = SunMovementCategory.objects.all().order_by("id")[:2]

                    for s in sun_category:
                        SunRiseSet.objects.get_or_create(marine_forecast=saved_entry,sun_move_category=s)

                    moon_category = MoonMovementCategory.objects.all().order_by("id")[:2]
                                            
                    for m in moon_category:
                        MoonRiseSet.objects.get_or_create(marine_forecast=saved_entry,moon_move_category=m)

                # Generate PDF after successful commit
                transaction.on_commit(
                    lambda forecast_id=saved_entry.id:
                        marine_forecast_generate_pdf(request,forecast_id,auto_generate=True)
                )
                        
                action = request.POST.get("submit_action")
                
                if action == "continue":
                    messages.success(request,"Forecast discussion saved successfully.")
                    return redirect("forecasts:marine_forecast_entry", saved_entry.id)
                elif action == "close":
                    messages.success(request,"Forecast discussion saved successfully.")
                    return redirect("forecasts:marine_forecast_list")
        else:
            messages.error(request, f"Form could not be saved: {form.errors.as_text()}")
            return redirect('forecasts:marine_forecast_entry') #, saved_entry.id
           
    else:
        form = ForecastMarineForm(instance=entry)

    return render(request, 'marine-forecast/entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Marine Forecast',
        'new_url':      reverse('forecasts:marine_forecast_entry'),
        'back_url':     reverse('forecasts:marine_forecast_list'),
        'form': form,
        'entry': entry,
        'details_table': details_table,
        'tides_table': tides_table,
        'sun_table': sun_table,
        'moon_table': moon_table,
        #"pdf_url": pdf_url,
        'previous_entry': previous_entry,
        'next_entry': next_entry,
    })

def marine_forecast_generate_pdf(request, id=None, auto_generate=False):

    forecast = get_object_or_404(ForecastMarine, id=id)
    marine_details = ForecastMarineDetails.objects.filter(marine_forecast_id=id)
    marine_tides = Tides.objects.filter(marine_forecast_id=id).order_by('id')
    marine_sun = SunRiseSet.objects.filter(marine_forecast_id=id).order_by('id')
    marine_moon = MoonRiseSet.objects.filter(marine_forecast_id=id).order_by('id')

    # Folder where PDF will be saved
    folder_path = os.path.join(settings.MEDIA_ROOT, "forecast", "marine", "doc")
    os.makedirs(folder_path, exist_ok=True)

    # Full PDF file path
    filename = (
        f"Marine_Forecast_"
        f"{forecast.forecast_date}_"
        f"{forecast.forecast_time.strftime('%I%M_%p')}_"
        f"NMS_BZ.pdf"
    )
    file_path = os.path.join(folder_path, filename)

    doc = SimpleDocTemplate(file_path, pagesize=letter, leftMargin=0.5 * inch, rightMargin=0.5 * inch, topMargin=1.8 * inch, bottomMargin=0.5 * inch)

    styles = getSampleStyleSheet()
    elements = []

    main_title  = ParagraphStyle("MainTitle",   parent = styles["Title"],   fontName = "OpenSans-SemiBold", fontSize = 14, leading = 20, alignment = TA_LEFT, textColor = "#00537A", spaceAfter = 4)
    date_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 10, alignment = TA_RIGHT, textColor = "#235558", spaceAfter = 0)

    sub_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 14, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 2)
    sub_title_2   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 12, alignment = TA_LEFT, textColor = "#00537A", spaceAfter = 0)

    # ALERT TITLES
    alert_title     = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 16, alignment = TA_LEFT, backColor=colors.HexColor("#f8e5e5"), textColor = "#82312f", spaceAfter = 2)
    talert_title    = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 16, alignment = TA_LEFT, backColor=colors.HexColor("#ddf2f3"), textColor = "#2c676c", spaceAfter = 2)

    # ALERT SUBTITLES
    cat_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 9, leading = 12, alignment = TA_LEFT, textColor = "#82312f", spaceAfter = 2)
    tcat_title  = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 9, leading = 12, alignment = TA_LEFT, textColor = "#235558", spaceAfter = 2)

    main_text   = ParagraphStyle("MainText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 9, leading = 14, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 5)

    foot_text   = ParagraphStyle("FootText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 8, leading = 12, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 2)
    table_head  = ParagraphStyle("TableHeader", parent = styles["Normal"],  fontName = "OpenSans-Bold",     fontSize = 9, leading = 9, spaceAfter = 0, textColor = "#000000", )
    table_body  = ParagraphStyle("TableBody",   parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 10, leading = 12, spaceAfter = 0 )

    available_width = doc.width

    data_head = [[ Paragraph("Marine Forecast", main_title), Paragraph(f"{forecast.forecast_date.strftime('%B %d, %Y')}, "f"{forecast.forecast_time.strftime('%I:%M %p')}", date_title) ]]

    header_table = Table(data_head, colWidths=[ available_width * 0.5, available_width * 0.5 ])

    data_details = [[Paragraph("", table_head), Paragraph("WINDS", table_head), Paragraph("SEA", table_head), Paragraph("WAVES", table_head), Paragraph("DETAILS", table_head) ]]

    for detail in marine_details:

        wind = ""

        if detail.wind_direction_m2m.exists():
            wind += "-".join(detail.wind_direction_m2m.values_list("description",flat=True))
        # Legacy JSON/string data
        elif detail.wind_direction:
            try:
                direction_ids = json.loads(detail.wind_direction)
                wind += "-".join(WindDirection.objects.filter(id__in=direction_ids).values_list("description",flat=True))
            except (json.JSONDecodeError, TypeError):
                wind += str(detail.wind_direction)

        # WIND SPEED
        if detail.wind_speed is not None:
            wind += ", "
            wind += f"{detail.wind_speed} kts"

        # WIND CONDITION
        if detail.wind_condition and str(detail.wind_condition).strip().isdigit():

            condition = WindCondition.objects.filter(id=detail.wind_condition).first()

            if (condition and (condition.description == 'Light + Variable') or (condition.description == 'Light+Variable')):
                wind = f"Light + Variable"
            else:
                wind += f", {condition.description}"

        sea = ""
        
        # New M2M data: SEA STATE
        if detail.sea_state_m2m.exists():
            sea += " to ".join(detail.sea_state_m2m.values_list("description",flat=True))
        # Legacy JSON/string data
        elif detail.sea_state:
            try:
                sea_state_ids = json.loads(detail.sea_state)
                sea += "-".join(SeaState.objects.filter(id__in=sea_state_ids).values_list("description",flat=True))
            except (json.JSONDecodeError, TypeError):
                sea += str(detail.sea_state)

        data_details.append([ 
            Paragraph(str(f'{detail.marine_category}' or ""), table_body), 
            Paragraph(str(f'{wind}' or ""), table_body), 
            Paragraph(str(f'{sea}' or ""), table_body),
            Paragraph(str(f'{detail.waves} ft' or ""), table_body),
            Paragraph(str(f'{detail.additional_info}' or ""), table_body) 
        ])

    data = [[Paragraph("SEA SURFACE Temperature", table_head), Paragraph("MINIMUM Temperature", table_head), Paragraph("MAXIMUM Temperature", table_head) ]]
    data.append([ Paragraph(str(f'{forecast.sea_surface_temperature} °F' or ""), table_body), Paragraph(str(f'{forecast.min_temperature} °F' or ""), table_body), Paragraph(str(f'{forecast.max_temperature} °F' or ""), table_body) ])

    data_tides = [[Paragraph("", table_head), Paragraph("", table_head), Paragraph("", table_head) ]]

    for tide in marine_tides:
        tide_time_display = None
        if tide.tide_time:
            tide_time_display = tide.tide_time.strftime("%I:%M %p").lstrip("0")
        data_tides.append([ Paragraph(str(f'{tide.tide_day_category}' or ""), table_head), Paragraph(str(f'{tide.tide_level_category}' or ""), table_body), Paragraph(str(f'{tide_time_display}' or ""), table_body) ])

    data_sun_moon = [[Paragraph("", table_head), Paragraph("", table_head), Paragraph("", table_head) ]]

    for sun in marine_sun:
        sun_time_display = None
        if sun.sun_time:
            sun_time_display = sun.sun_time.strftime("%I:%M %p").lstrip("0")
        data_sun_moon.append([ Paragraph(str(f'{sun.sun_move_category}' or ""), table_head), Paragraph(str(f'{sun.sun_day_category}' or ""), table_body), Paragraph(str(f'{sun_time_display}' or ""), table_body) ])

    for moon in marine_moon:
        moon_time_display = None
        if moon.moon_time:
            moon_time_display = moon.moon_time.strftime("%I:%M %p").lstrip("0")
        data_sun_moon.append([ Paragraph(str(f'{moon.moon_move_category}' or ""), table_head), Paragraph(str(f'{moon.moon_day_category}' or ""), table_body), Paragraph(str(f'{moon_time_display}' or ""), table_body) ])
    
    table_temps     = Table(data, colWidths=[ available_width * 0.32, available_width * 0.35, available_width * 0.32 ], repeatRows = 1)
    table_details   = Table(data_details, colWidths=[ available_width * 0.18, available_width * 0.2, available_width * 0.2, available_width * 0.1, available_width * 0.31 ], repeatRows = 1)
    
    table_tides     = Table(data_tides, colWidths=[ available_width * 0.2, available_width * 0.2, available_width * 0.59 ], repeatRows = 1)
    table_sun_moon  = Table(data_sun_moon, colWidths=[ available_width * 0.2, available_width * 0.2, available_width * 0.59 ], repeatRows = 1)
    
    style = TableStyle([
        #("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ffffff")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("ALIGN", (1, 1), (4, -1), "CENTER"),
        #("VALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("ALIGN", (0, 1), (-1, -1), "LEFT"),
        
        # Data rows
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        #("GRID", (0, 0), (-1, -1), 0.5, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ])

    for row in range(2, len(data), 2):
        style.add("LINEBELOW",(0, row),(-1, row),0.5, colors.HexColor("#b2d9d0"))
    
    forecaster = ""
    if forecast.created_by:
        forecaster = forecast.created_by.get_full_name() or forecast.created_by.username

    header_table.setStyle(style)
    elements.append(header_table)
    elements.append(Spacer(1, 6))

    elements.append(Paragraph(f"Synopsis", sub_title))
    elements.append(Paragraph(f"{forecast.synopsis}", main_text))
    elements.append(Spacer(1, 6))

    table_details.setStyle(style)
    elements.append(Paragraph(f"Marine Conditions", sub_title))
    elements.append(table_details)
    elements.append(Spacer(1, 12))

    table_temps.setStyle(style)
    elements.append(table_temps)
    elements.append(Spacer(1, 12))
            
    # New M2M data: Tropical Weather Outlook
    if forecast.cap_alerts.exists():

        elements.append(Paragraph(f"&nbsp;&nbsp;*** Alerts & Advisories ***", alert_title))

        for alert in forecast.cap_alerts.all():
            elements.append(Paragraph(f"{alert.headline}", cat_title))

            if alert.description:
                elements.append(Paragraph(f"{alert.description}", main_text))

            elements.append(Spacer(1, 6))
        
    # New M2M data: Tropical Weather Outlook
    if forecast.tropical_alerts.exists():

        elements.append(Paragraph("&nbsp;&nbsp;*** Tropical Weather Outlook ***", talert_title))

        for storm in forecast.tropical_alerts.all():

            # Storm name
            if storm.storm_name or storm.storm_category:
                elements.append(Paragraph(f"<b>{storm.storm_category}, {storm.storm_name}</b>", tcat_title))

            # Description
            if storm.description:
                elements.append(Paragraph(f"{storm.description}", main_text))

            # Space between storms
            elements.append(Spacer(1, 6))

    elements.append(Paragraph(f"Astronomical Condition", sub_title))
    elements.append(Spacer(1, 4))

    elements.append(Paragraph(f"Tides", sub_title_2))
    table_tides.setStyle(style)
    elements.append(table_tides)
    elements.append(Spacer(1, 10))

    elements.append(Paragraph(f"Sun/Moon", sub_title_2))
    table_tides.setStyle(style)
    elements.append(table_sun_moon)

    elements.append(Spacer(1, 12))
    
    elements.append(Paragraph(f"Forecaster: {forecaster} | Date Created: {forecast.created_datetime.strftime('%B %d, %Y, %I:%M %p')} | Last Updated: {forecast.updated_datetime.strftime('%B %d, %Y, %I:%M %p')}", foot_text))

    doc.build(elements,
        onFirstPage=add_background_wafs_full,
        onLaterPages=add_background_wafs_full
    )
    available_width = doc.width

    # Return saved PDF as download
    #return FileResponse(open(file_path, "rb"), as_attachment=False, filename=filename)
    #messages.success(request, "PDF saved successfully.")
    #return redirect("forecasts:marine_forecast_list")

    # AUTOMATIC GENERATION - No redirect
    if auto_generate:
        return file_path

    # MANUAL GENERATION - Redirect to list
    messages.success(request, "PDF saved successfully.")

    return redirect("forecasts:marine_forecast_list")


def marine_forecast_delete(request, id):
    
    entry = get_object_or_404(ForecastMarine, id=id)

    qs = ForecastMarine.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Marine Forecast Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:marine_forecast_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:marine_forecast_list'),
        'details': qs
    })

@require_POST
def marine_details_delete(request, id):

    entry = get_object_or_404(ForecastMarineDetails, id=id)
    
    qs = ForecastMarineDetails.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    if not id:
        return JsonResponse({ "success": False, "error": "ID is required." })
    else:
        entry.delete()
        messages.success(request, "Marine forecast details deleted successfully.")
        return JsonResponse({ "success": True })

############# MARINE FORECAST / CATEGORIES #############
def marine_forecast_category_list(request, id=None):
    page_name = "Marine Forecast Categories"
    qs = ForecastMarineCategory.objects.all().order_by('id')

    table = ForecastMarineCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        #'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:marine_forecast_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def marine_forecast_category_entry(request, id=None):

    page_name = "Marine Forecast Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastMarineCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MarineForecastCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:marine_forecast_category_list')
        
    else:
        form = MarineForecastCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Marine Forecast Categories',
        'new_url':      reverse('forecasts:marine_forecast_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:marine_forecast_category_list'),
        'form': form,
        'entry': entry
    })

def marine_forecast_toggle_is_published(request, id):
    record = get_object_or_404(ForecastMarine, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        ForecastMarine.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("forecasts:marine_forecast_list")

############# SEA STATE #############
def sea_state_list(request, id=None):
    page_name = "Sea State List"
    qs = SeaState.objects.all().order_by('id')
        
    table = SeaStateTable(qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(SeaState, id=id)

    return render(request, 'marine-forecast/parameters_table_list.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:sea_state_entry'),
        'back_url': reverse('forecasts:index'),
    })

def sea_state_entry(request, id=None):

    page_name = "Sea State Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(SeaState, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = SeaStateForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:sea_state_list', saved_entry.id)
    else:
        form = SeaStateForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name': page_name,
        'prev_page': 'Wind Direction List',
        'new_url':  reverse('forecasts:sea_state_entry'),
        'back_url': reverse('forecasts:sea_state_list'),
        'form': form,
        'entry': entry
    })

def sea_state_delete(request, id):
    
    entry = get_object_or_404(SeaState, id=id)

    qs = SeaState.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Sea State Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:sea_state_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:sea_state_list'),
        'details': qs
    })

############# WIND DIRECTION #############
def wind_direction_list(request, id=None):
    page_name = "Wind Direction"
    qs = WindDirection.objects.all().order_by('id')
        
    table = WindDirectionTable(qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(WindDirection, id=id)

    return render(request, 'marine-forecast/parameters_table_list.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:wind_direction_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url':  reverse('general-weather-forecast-list'),
    })

def wind_direction_entry(request, id=None):

    page_name = "Wind Direction Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(WindDirection, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = WindDirectionForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:wind_direction_list', saved_entry.id)
    else:
        form = WindDirectionForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name': page_name,
        'prev_page': 'Wind Direction List',
        'new_url':  reverse('forecasts:wind_direction_entry'),
        'back_url': reverse('forecasts:wind_direction_list'),
        'form': form,
        'entry': entry
    })

def wind_direction_delete(request, id):
    
    entry = get_object_or_404(WindDirection, id=id)

    qs = WindDirection.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Wind Direction Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:wind_direction_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:wind_direction_list'),
        'details': qs
    })

############# WIND CONDITION #############
def wind_condition_list(request, id=None):
    page_name = "Wind Conditions"
    qs = WindCondition.objects.all().order_by('id')
        
    table = WindConditionTable(qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(WindCondition, id=id)

    return render(request, 'marine-forecast/parameters_table_list.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:wind_condition_entry'),
        'back_url': reverse('forecasts:index'),
    })

def wind_condition_entry(request, id=None):

    page_name = "Wind Direction Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(WindCondition, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = WindConditionForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:wind_condition_list', saved_entry.id)
    else:
        form = WindConditionForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name': page_name,
        'prev_page': 'Wind Direction List',
        'new_url':  reverse('forecasts:wind_condition_entry'),
        'back_url': reverse('forecasts:wind_condition_list'),
        'form': form,
        'entry': entry
    })

def wind_condition_delete(request, id):
    
    entry = get_object_or_404(WindCondition, id=id)

    qs = WindCondition.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Wind Condition Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:wind_condition_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:wind_condition_list'),
        'details': qs
    })

############# MARINE FORECAST / DETAILS #############
def marine_forecast_details_entry(request, id=None):

    page_name = "Marine Forecast Details Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastMarineDetailsCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MarineForecastDetailsCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:marine_forecast_details_category_list')
        
    else:
        form = MarineForecastDetailsCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Marine Forecast Details Categories',
        'new_url':      reverse('forecasts:marine_forecast_details_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:marine_forecast_details_category_list'),
        'form': form,
        'entry': entry
    })

@require_POST
def marine_forecast_details_inline_update(request):

    record_id = request.POST.get("id")
    field = request.POST.get("field")

    allowed_fields = ["wind_speed","wind_direction","wind_condition","sea_state","waves","additional_info"]

    if field not in allowed_fields:
        return JsonResponse({"success": False,"error": "Invalid field"}, status=400)
    
    record = get_object_or_404(ForecastMarineDetails,id=record_id)

    value = None
    values = None
    
    if field == "wind_direction":
        values = request.POST.getlist("values")
        record.wind_direction_m2m.set(values)
    elif field == "sea_state":
        values = request.POST.getlist("values")
        record.sea_state_m2m.set(values)
    else:
        value = request.POST.get("value","")
        setattr(record, field, value)

    # If your model has updated_by
    #if hasattr(record, "updated_by"):
    #    record.updated_by = request.user
    #    record.save(update_fields=["updated_by"])

    record.save()
    return JsonResponse({"success": True,"id": record.id,"field": field,"value": value, "values": values })

@require_POST
def marine_forecast_tides_inline_update(request):

    record_id = request.POST.get("id")
    field = request.POST.get("field")
    value = request.POST.get("value","")

    record = get_object_or_404(Tides,id=record_id)

    allowed_fields = ["tide_day_category","tide_level_category","tide_time"]

    if field not in allowed_fields:
        return JsonResponse({"success": False,"error": "Invalid field"}, status=400)

    try:
        if field == "tide_day_category":
            record.tide_day_category_id = int(value) if value else None

        elif field == "tide_level_category":
            record.tide_level_category_id = int(value) if value else None

        elif field == "tide_time":
            if not value:
                record.tide_time = None
            else:
                try:
                    value = value.strip().upper()
                    value = re.sub(r"\s*(AM|PM)$", r" \1", value)
                    record.tide_time = datetime.strptime(value,"%I:%M %p").time()

                except ValueError:
                    return JsonResponse({ "success": False, "error": "Enter a valid time, e.g. 05:05 AM or 07:54 PM"}, status=400)

        record.save()
        return JsonResponse({ "success": True, "id": record.id, "field": field, "value": value })

    except Exception as e:
        return JsonResponse({ "success": False, "error": str(e) }, status=400)

@require_POST
def sun_inline_update(request):

    record_id = request.POST.get("id")
    field = request.POST.get("field")
    value = request.POST.get("value","")

    record = get_object_or_404(SunRiseSet,id=record_id)

    allowed_fields = ["sun_day_category","sun_time"]

    if field not in allowed_fields:
        return JsonResponse({"success": False,"error": "Invalid field"}, status=400)

    try:
        if field == "sun_day_category":
            record.sun_day_category_id = int(value) if value else None

        elif field == "sun_time":
            if not value:
                value = None
            else:
                try:
                    value = value.strip().upper()
                    value = re.sub(r"\s*(AM|PM)$", r" \1", value)
                    record.sun_time = datetime.strptime(value,"%I:%M %p").time()

                except ValueError:
                    return JsonResponse({ "success": False, "error": "Enter a valid time, e.g. 05:05 AM or 07:54 PM"}, status=400)

        #setattr(record, field, value)
        record.save()

        return JsonResponse({ "success": True, "id": record.id, "field": field, "value": value })

    except Exception as e:
        return JsonResponse({ "success": False, "error": str(e) }, status=400)

@require_POST
def moon_inline_update(request):

    record_id = request.POST.get("id")
    field = request.POST.get("field")
    value = request.POST.get("value","")

    record = get_object_or_404(MoonRiseSet,id=record_id)

    allowed_fields = ["moon_day_category","moon_time"]

    if field not in allowed_fields:
        return JsonResponse({"success": False,"error": "Invalid field"}, status=400)

    try:
        if field == "moon_day_category":
            record.moon_day_category_id = int(value) if value else None

        elif field == "moon_time":
            if not value:
                value = None
            else:
                try:
                    value = value.strip().upper()
                    value = re.sub(r"\s*(AM|PM)$", r" \1", value)
                    record.moon_time = datetime.strptime(value,"%I:%M %p").time()

                except ValueError:
                    return JsonResponse({ "success": False, "error": "Enter a valid time, e.g. 05:05 AM or 07:54 PM"}, status=400)

        #setattr(record, field, value)
        record.save()

        return JsonResponse({ "success": True, "id": record.id, "field": field, "value": value })

    except Exception as e:
        return JsonResponse({ "success": False, "error": str(e) }, status=400)

############# MARINE FORECAST / DETAILS / Categories #############
def marine_forecast_details_category_list(request, id=None):

    page_name = "Marine Forecast Details Categories"
    qs = ForecastMarineDetailsCategory.objects.all().order_by('id')

    table = ForecastMarineCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:marine_forecast_details_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def marine_forecast_details_category_entry(request, id=None):

    page_name = "Marine Forecast Details Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(ForecastMarineDetailsCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MarineForecastDetailsCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:marine_forecast_details_category_list')
        
    else:
        form = MarineForecastDetailsCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Marine Forecast Details Categories',
        'new_url':      reverse('forecasts:marine_forecast_details_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:marine_forecast_details_category_list'),
        'form': form,
        'entry': entry
    })

def marine_forecast_details_category_delete(request, id):
    
    entry = get_object_or_404(ForecastMarineDetailsCategory, id=id)

    qs = ForecastMarineDetailsCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Marine Forecast Details (Category)"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:marine_forecast_details_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:marine_forecast_details_category_list'),
        'details': qs
    })

############# MARINE FORECAST / TIDES  #############
def tide_delete(request, id):
    
    entry = get_object_or_404(Tides, id=id)

    qs = Tides.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Tides"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:marine_forecast_entry',id)  # redirect anywhere you prefer

    return render(request, "discussion/entry_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:discussion_list'),
        'details': qs
    })
############# MARINE FORECAST / SUN  #############

def sun_day_category_list(request, id=None):

    page_name = "Sun Day/Time Categories"
    qs = SunDayCategory.objects.all().order_by('id')

    table = SunDayTimeCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:sun_day_category_entry'),
        'back_url': reverse('forecasts:index'),
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def sun_day_category_entry(request, id=None):

    page_name = "Sun Day/Time Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(SunDayCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = SunDayTimeCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:sun_day_category_list')
        
    else:
        form = SunDayTimeCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Sun Day/Time Categories',
        'new_url':      reverse('forecasts:sun_day_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:sun_day_category_list'),
        'form': form,
        'entry': entry
    })

def sun_day_category_delete(request, id):
    
    entry = get_object_or_404(SunDayCategory, id=id)

    qs = SunDayCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Sun Day/Time Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:sun_day_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:sun_day_category_list'),
        'details': qs
    })

def sun_move_category_list(request, id=None):

    page_name = "Sun Movement Categories"
    qs = SunMovementCategory.objects.all().order_by('id')

    table = SunMoveCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:sun_move_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def sun_move_category_entry(request, id=None):

    page_name = "Sun Movement Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(SunMovementCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = SunMovementForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:sun_move_category_list')
    else:
        form = SunMovementForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Sun Day/Time Categories',
        'new_url':      reverse('forecasts:sun_move_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:sun_move_category_list'),
        'form': form,
        'entry': entry
    })

def sun_move_category_delete(request, id):
    
    entry = get_object_or_404(SunMovementCategory, id=id)

    qs = SunMovementCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Sun Movement Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:sun_move_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:sun_move_category_list'),
        'details': qs
    })

############# MARINE FORECAST / MOON  #############

def moon_day_category_list(request, id=None):

    page_name = "Moon Day/Time Categories"
    qs = MoonDayCategory.objects.all().order_by('id')

    table = MoonDayTimeCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:moon_day_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def moon_day_category_entry(request, id=None):

    page_name = "Moon Day/Time Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(MoonDayCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MoonDayTimeCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:moon_day_category_list')
        
    else:
        form = MoonDayTimeCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Moon Day/Time Categories',
        'new_url':      reverse('forecasts:moon_day_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:moon_day_category_list'),
        'form': form,
        'entry': entry
    })

def moon_day_category_delete(request, id):
    
    entry = get_object_or_404(MoonDayCategory, id=id)

    qs = MoonDayCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Moon Movement Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:moon_day_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:moon_day_category_list'),
        'details': qs
    })

def moon_move_category_list(request, id=None):

    page_name = "Moon Movement Categories"
    qs = MoonMovementCategory.objects.all().order_by('id')

    table = MoonMoveCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:moon_move_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def moon_move_category_entry(request, id=None):

    page_name = "Moon Movement Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(MoonMovementCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MoonMovementForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:moon_move_category_list')
    else:
        form = MoonMovementForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Moon Day/Time Categories',
        'new_url':      reverse('forecasts:moon_day_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:moon_day_category_list'),
        'form': form,
        'entry': entry
    })

def moon_move_category_delete(request, id):
    
    entry = get_object_or_404(MoonMovementCategory, id=id)

    qs = MoonMovementCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Moon Movement Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:moon_move_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:moon_move_category_list'),
        'details': qs
    })

############# MARINE FORECAST / TIDES  #############

def tide_level_category_list(request, id=None):

    page_name = "Tide Level Categories"
    qs = TideLevelCategory.objects.all().order_by('id')

    table = TideLevelTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:tide_level_category_entry'),
        'back_url': reverse('forecasts:index'),
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def tide_level_category_entry(request, id=None):

    page_name = "Tide Level Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(TideLevelCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = TideLevelForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:tide_level_category_list')
    else:
        form = TideLevelForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Tide Level Categories',
        'new_url':      reverse('forecasts:tide_level_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:tide_level_category_list'),
        'form': form,
        'entry': entry
    })

def tide_level_category_delete(request, id):
    
    entry = get_object_or_404(TideLevelCategory, id=id)

    qs = TideLevelCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Tide Level Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:tide_level_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:tide_level_category_list'),
        'details': qs
    })

def tide_day_category_list(request, id=None):

    page_name = "Tide Day/Time Categories"
    qs = TideDayCategory.objects.all().order_by('id')

    table = TideDayTimeCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:tide_day_category_entry'),
        'back_url': reverse('forecasts:index'),
    }
    return render(request, 'marine-forecast/parameters_table_list.html', context)

def tide_day_category_entry(request, id=None):

    page_name = "Tide Day Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(TideDayCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = TideDayTimeCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:tide_day_category_list')
    else:
        form = TideDayTimeCategoryForm(instance=entry)

    return render(request, 'marine-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Tide Level Categories',
        'new_url':      reverse('forecasts:tide_day_category_entry'),
        'details_url':  "",
        'back_url':     reverse('forecasts:tide_day_category_list'),
        'form': form,
        'entry': entry
    })

def tide_day_category_delete(request, id):
    
    entry = get_object_or_404(TideDayCategory, id=id)

    qs = TideDayCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Tide Level Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:tide_day_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:tide_day_category_list'),
        'details': qs
    })

############# ASTRONOMICAL CONDITIONS #############
def tides_list(request, id=None):

    page_name = "Astronomical Conditions List"
    qs = Tides.objects.all().order_by('tide_date','tide_time')
        
    table = TidesAllTable(qs)    
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(Tides, id=id)

    return render(request, 'marine-forecast/parameters_table_list.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:sea_state_entry'),
        'back_url': reverse('forecasts:index'),
    })


############# DISTRICT FORECATSTS: Risk Level Entry #############
def instructions_list(request, id=None):
    page_name = "Instructions Entries"
    qs = DistrictForecastInstructions.objects.select_related("category").order_by(
            "category__category_name",
            "description",
        )
    table = InstructionsTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    '''if id is not None:
        entry = get_object_or_404(PestRiskEntryMainListing, id=id)'''

    context = {
        #'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'District Forecast',
        'table': table,
        'new_url':  reverse('forecasts:instructions_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'district-forecast/parameters_table_list.html', context)

'''def tide_level_category_delete(request, id):
    
    entry = get_object_or_404(MoonMovementCategory, id=id)

    qs = MoonMovementCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Moon Movement Category Delete"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:moon_move_category_list')  # redirect anywhere you prefer

    return render(request, "marine-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:moon_move_category_list'),
        'details': qs
    })'''

def instructions_entry(request, id=None):

    page_name = "Instructions Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(DistrictForecastInstructions, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = DistrictForecastInstructionsForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:instructions_list', saved_entry.id)
        
    else:
        form = DistrictForecastInstructionsForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'District Forecast Instructions',
        'new_url':      reverse('forecasts:instructions_list'),
        'details_url':  "",
        'back_url':     reverse('forecasts:instructions_list'),
        'api_url':      "/api/pest-risk/",
        'form': form,
        'entry': entry
    })

def instructions_delete(request, id):
    
    entry = get_object_or_404(DistrictForecastInstructions, id=id)

    qs = DistrictForecastInstructions.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "District Forecast Instructions Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('forecasts:instructions_list')  # redirect anywhere you prefer

    return render(request, "district-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('forecasts:instructions_list'),
        'details': qs
    })

@require_POST
def district_forecast_instructions_ajax_add(request):
    
    description = request.POST.get("description", "").strip()
    category = request.POST.get("category", "").strip()

    if not description:
        return JsonResponse({
            "success": False,
            "error": "Description is required."
        })

    if not category:
        return JsonResponse({
            "success": False,
            "error": "Category is required."
        })

    item = DistrictForecastInstructions.objects.create(description=description, category_id=category)

    return JsonResponse({
        "success": True,
        "id": item.id,
        "description": str(item),
        "category": item.category.category_name if item.category else None,
        "category_id": item.category_id if item.category else None
    })

############# DISTRICT FORECASTS: Instructions Category #############
def instructions_category_list(request, id=None):
    
    page_name = "Instructions Category Entries"
    qs = DistrictForecastInstructionsCategory.objects.all()
    table = InstructionsCategoryTable(qs)
    table.empty_text = "No records available"
    table.order_by = "category_name"

    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    '''if id is not None:
        entry = get_object_or_404(PestRiskEntryMainListing, id=id)'''

    context = {
        #'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'District Forecast Instructions',
        'table': table,
        'new_url':  reverse('forecasts:instructions_category_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'district-forecast/parameters_table_list.html', context)

def instructions_category_entry(request, id=None):

    page_name = "Instructions Category Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(DistrictForecastInstructionsCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = DistrictForecastInstructionsCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:instructions_category_list', saved_entry.id)
        
    else:
        form = DistrictForecastInstructionsCategoryForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Instructions Category List',
        'new_url':      reverse('forecasts:instructions_category_list'),
        'details_url':  "",
        'back_url':     reverse('forecasts:instructions_category_list'),
        'api_url':      "/api/pest-risk/",
        'form': form,
        'entry': entry
    })

############# DISTRICT FORECASTS: Severity #############
def severity_list(request, id=None):
    page_name = "Severity Entries"
    qs = Severity.objects.all().order_by('-id')
    table = SeverityTable(qs)
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(Severity, id=id)

    
    return render(request, 'district-forecast/parameters_table_list.html', {
       'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:severity_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    })

def severity_entry(request, id=None):

    page_name = "Severity Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(Severity, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = SeverityForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:severity_list', saved_entry.id)
    else:
        form = SeverityForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name': page_name,
        'new_url':  reverse('forecasts:severity_entry'),
        'back_url': reverse('forecasts:severity_list'),
        #'api_url': reverse('zones-list'),
        'form': form,
        'entry': entry
    })

def severity_delete(request, id):
    
    entry = get_object_or_404(Severity, id=id)

    qs = Severity.objects.all().order_by('id')
    # Filter details by parent listing
    qs = qs.order_by('id')
    
    page_name = "Severity Entry"

    if request.method == "POST":
        entry.delete()
        
        return redirect('forecasts:severity_list')  # redirect anywhere you prefer

    return render(request, "district-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'details': qs
    })

############# DISTRICT FORECASTS: Probability #############
def probability_list(request, id=None):
    page_name = "Probability Entries"
    qs = Probability.objects.all().order_by('-id')
    table = ProbabilityTable(qs)
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(Probability, id=id)

    
    return render(request, 'district-forecast/parameters_table_list.html', {
       'id' : id,
        'entry': entry,  
        'page_name': page_name,
        "prev_page": 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:probability_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url': "/api/pest-risk/",
    })

def probability_entry(request, id=None):

    page_name = "Probability Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(Probability, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = ProbabilityForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:probability_list', saved_entry.id)
    else:
        form = ProbabilityForm(instance=entry)

    return render(request, 'district-forecast/parameters_entry_form.html', {
        'page_name': page_name,
        'new_url':  reverse('forecasts:probability_entry'),
        'back_url': reverse('forecasts:probability_list'),
        #'api_url': reverse('zones-list'),
        'form': form,
        'entry': entry
    })

def probability_delete(request, id):
    
    entry = get_object_or_404(Probability, id=id)

    qs = Probability.objects.all().order_by('id')
    # Filter details by parent listing
    qs = qs.order_by('id')
    
    page_name = "Probability Entry"

    if request.method == "POST":
        entry.delete()
        
        return redirect('forecasts:probability_list')  # redirect anywhere you prefer

    return render(request, "district-forecast/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'details': qs
    })

############# DISTRICT FORECASTS: Main Entries #############
def district_forecast_list(request, id=None):
    page_name = "District Level Forecasts"
    qs = DistrictForecast.objects.all().order_by('-id')

    filterset = DistrictForecastFilter(request.GET, queryset=qs)

    table = DistrictForecastTable(filterset.qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    return render(request, 'district-forecast/table_list_main.html', {
        'id' : id,
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        'filter': filterset,
        'new_url':  reverse('forecasts:district_forecast_entry'),
        'back_url': reverse('forecasts:index'),
        'api_url':  reverse('district-forecast-list'),
    })

def district_forecast_entry(request, id=None):

    page_name = "District Forecast Entry"

    if id:
        entry = get_object_or_404(DistrictForecast, id=id)
    else:
        entry = None

    if request.method == 'POST':

        form = DistrictForecastForm(request.POST, instance=entry)

        if form.is_valid():

            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # Every save/update
            saved_entry.updated_by = request.user

            # IMPORTANT: save before using in ForeignKey queries
            saved_entry.save()

            # If your form has many-to-many fields
            form.save_m2m()

            districts = District.objects.all().order_by("id")[:6]

            for district in districts:
                DistrictForecastDetails.objects.get_or_create(
                    forecast=saved_entry,
                    district=district
                )

            return redirect(
                'forecasts:district_forecast_details_entry',
                saved_entry.id
            )

        else:
            print(form.errors)

    else:
        form = DistrictForecastForm(instance=entry)

    return render(request, 'district-forecast/entry_form.html', {
        'page_name': page_name,
        'prev_page': "District Forecast",
        'new_url':  reverse('forecasts:district_forecast_entry'),
        'back_url':  reverse('forecasts:district_forecast_list'),
        'form': form,
        'entry': entry,
    })

def district_forecast_delete(request, id):
    
    entry = get_object_or_404(DistrictForecast, id=id)

    qs = DistrictForecast.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "DELETE District Forecast Entry"

    if request.method == "POST":
        entry.delete()
        messages.success(request, f"Record {id} deleted successfully.")
        return redirect('forecasts:district_forecast_list')  # redirect anywhere you prefer
        
    return render(request, "district-forecast/district_forecast_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'details': qs
    })

def district_forecast_toggle_is_published(request, id):
    record = get_object_or_404(DistrictForecast, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        DistrictForecast.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("forecasts:district_forecast_list")

@require_POST
def district_forecast_toggle_is_published_ajax(request, id):
    record = get_object_or_404(DistrictForecast, id=id)

    is_published = request.POST.get("is_published") == "true"

    if is_published:
        DistrictForecast.objects.exclude(id=record.id).update(is_published=False)

    record.is_published = is_published
    record.save(update_fields=["is_published"])

    return JsonResponse({
        "success": True,
        "is_published": record.is_published
    })

def district_forecast_generate_pdf(request, id=None):

    forecast = get_object_or_404(DistrictForecast, id=id)

    # Create a file-like buffer to receive PDF data
    #buffer = io.BytesIO()

    # Folder where PDF will be saved
    folder_path = os.path.join(settings.MEDIA_ROOT, "forecast", "district","doc")
    os.makedirs(folder_path, exist_ok=True)

    # Full PDF file path
    filename = f"District_Forecast_{forecast.forecast_date}_NMS_BZ.pdf"
    file_path = os.path.join(folder_path, filename)

    doc = SimpleDocTemplate(file_path, pagesize=letter, leftMargin=0.5 * inch, rightMargin=0.5 * inch, topMargin=2 * inch, bottomMargin=0.5 * inch)

    styles = getSampleStyleSheet()
    elements = []

    main_title  = ParagraphStyle("MainTitle",   parent = styles["Title"],   fontName = "OpenSans-SemiBold", fontSize = 22, leading = 26, alignment = TA_LEFT, textColor = "#00537A", spaceAfter = 10)
    sub_title   = ParagraphStyle("SubTitle",    parent = styles["Title"],   fontName = "OpenSans-Bold",     fontSize = 10, leading = 14, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 10)
    main_text   = ParagraphStyle("MainText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 10, leading = 18, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 6)
    foot_text   = ParagraphStyle("FootText",    parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 8, leading = 12, alignment = TA_LEFT, textColor = "#000000", spaceAfter = 2)
    table_head  = ParagraphStyle("TableHeader", parent = styles["Normal"],  fontName = "OpenSans-Bold",     fontSize = 9, leading = 9, spaceAfter = 10 )
    table_first = ParagraphStyle("TableCol1",   parent = styles["Normal"],  fontName  ="OpenSans-Bold",       fontSize = 10 )
    table_body  = ParagraphStyle("TableBody",   parent = styles["Normal"],  fontName = "OpenSans-Regular",  fontSize = 10, leading = 12, spaceAfter = 0 )
    risk_text   = ParagraphStyle("RiskText",    parent = styles["Normal"],  fontName = "OpenSans-Bold",     fontSize = 10, spaceAfter = 40 )

    details = DistrictForecastDetails.objects.filter(forecast=forecast).select_related("district").order_by("district__district_name")

    data = [[
        Paragraph("DISTRICT", table_head),
        Paragraph("WEATHER CONDITIONS", table_head),
        Paragraph("TEMP<br/><font size='8'>(MIN)</font>", table_head),
        Paragraph("TEMP<br/><font size='8'>(MAX)</font>", table_head),
        Paragraph("RAINFALL<br/><font size='8'>(24HR)</font>", table_head),
        Paragraph("WINDS", table_head),
    ]]

    for item in details:
        wind = ""
        if item.winds_min is not None and item.winds_max is not None:
            wind = f"{item.winds_min}-{item.winds_max} kts"
        
        weather_prob    = item.prob_weather_conditions.description.upper() if item.prob_weather_conditions else ""
        temp_min_prob   = item.prob_temp_min.description.upper() if item.prob_temp_min else ""
        temp_max_prob   = item.prob_temp_max.description.upper() if item.prob_temp_max else ""
        precip_prob     = item.prob_precip_max.description.upper() if item.prob_precip_max else ""
        wind_prob       = item.prob_winds.description.upper() if item.prob_winds else ""

        weather_color   = get_risk_color(item.prob_weather_conditions_id)
        temp_min_color  = get_risk_color(item.prob_temp_min_id)
        temp_max_color  = get_risk_color(item.prob_temp_max_id)
        precip_color    = get_risk_color(item.prob_precip_max_id)
        wind_color      = get_risk_color(item.prob_winds_id)

        weather_text    = item.weather_conditions or ""
        temp_min_text   = f"{item.temp_min}°F" if item.temp_min is not None else ""
        temp_max_text   = f"{item.temp_max}°F" if item.temp_max is not None else ""
        precip_text     = f"{item.precip_max:.1f} in" if item.precip_max is not None else ""
        wind_text       = wind
        
        weather_prob_text   = (f"<font size='8' color='{weather_color}'>{weather_prob}</font>") if weather_prob else ""
        temp_min_prob_text  = (f"<font size='8' color='{temp_min_color}'>{temp_min_prob}</font>") if temp_min_prob else ""
        temp_max_prob_text  = (f"<font size='8' color='{temp_max_color}'>{temp_max_prob}</font>") if temp_max_prob else ""
        precip_prob_text    = (f"<font size='8' color='{precip_color}'>{precip_prob}</font>") if precip_prob else ""
        wind_prob_text      = (f"<font size='8' color='{wind_color}'>{wind_prob}</font>") if wind_prob else ""

        data.append([
            Paragraph(item.district.district_name if item.district else "", table_first),
            Paragraph(weather_text, table_body),
            Paragraph(temp_min_text, table_body),
            Paragraph(temp_max_text, table_body),
            Paragraph(precip_text, table_body),
            Paragraph(wind_text, table_body),
        ])
        data.append([
            Paragraph("<font color='#000000' size='8'>Risk Level: </font>", table_body),
            Paragraph(weather_prob_text, risk_text),
            Paragraph(temp_min_prob_text, risk_text),
            Paragraph(temp_max_prob_text, risk_text),
            Paragraph(precip_prob_text, risk_text),
            Paragraph(wind_prob_text, risk_text),
        ])

    available_width = doc.width

    table = Table(
        data,
        colWidths=[
            available_width * 0.15,
            available_width * 0.38,
            available_width * 0.10,
            available_width * 0.10,
            available_width * 0.12,
            available_width * 0.15,
        ],
        repeatRows = 1
    )

    style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#b2d9d0")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("ALIGN", (1, 1), (4, -1), "CENTER"),
        #("VALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),

        ("ALIGN", (0, 1), (-1, -1), "LEFT"),
        
        # Data rows
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        #("GRID", (0, 0), (-1, -1), 0.5, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ])

    for row in range(2, len(data), 2):
        style.add("LINEBELOW",(0, row),(-1, row),0.5, colors.HexColor("#b2d9d0"))
    
    table.setStyle(style)

    forecaster = ""
    if forecast.created_by:
        forecaster = forecast.created_by.get_full_name() or forecast.created_by.username

    elements.append(Paragraph("District Level Forecast", main_title))
    elements.append(Paragraph(f"Forecast Date: {forecast.forecast_date.strftime('%B %d, %Y')}", sub_title))
    elements.append(table)
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"Forecaster: {forecaster}", foot_text))
    elements.append(Paragraph(f"Date Created: {forecast.created_datetime.strftime('%B %d, %Y | %I:%M %p')}; Last Updated: {forecast.updated_datetime.strftime('%B %d, %Y | %I:%M %p')}", foot_text))

    doc.build(elements,
        onFirstPage=add_background_wafs_full,
        onLaterPages=add_background_wafs_full
    )
    available_width = doc.width

    # Return saved PDF as download
    return FileResponse(open(file_path, "rb"), as_attachment=False, filename=filename)

############# DISTRICT FORECASTS: Details List #############
def district_forecast_details_list(request, id=None, fk=None):

    #print(fk);
    page_name = "District Forecast Entry"

    # Parent forecast
    parent_entry = get_object_or_404(DistrictForecast, id=id)

    # Get only details for this forecast
    qs = DistrictForecastDetails.objects.filter(forecast_id=id).order_by('id')
    table = DistrictForecastDetailsTable(qs)
    RequestConfig(request).configure(table)

    print("Forecast ID:", id)
    print("Details count:", qs.count())
    print(qs.query)

    return render(request, 'district-forecast/table_list_details.html', {
        'id' : id,
        'page_name': page_name,
        'table': table,
        #'entry': entry,
        'parent_entry': parent_entry,
        'new_url': reverse('forecasts:district_forecast_details_entry'),
        'back_url': reverse('forecasts:district_forecast_list'),
        'details_url': reverse('forecasts:district_forecast_details_entry', kwargs={'id': id}),
    })

def district_forecast_details_entry(request, id):

    page_name = "District Forecast Details"
    qs = DistrictForecastDetails.objects.filter(forecast_id=id).order_by('id')

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(DistrictForecast, id=id)
    else:
        entry = None

    table = DistrictForecastDetailsTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    if request.method == 'POST':
        print(request.POST)
        form = DistrictForecastPublishForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            messages.success(request, "Record saved successfully.")
            #return redirect('forecasts:district_forecast_details_entry', saved_entry.id)            

            # Save & Close button
            #if 'btn_submit_close' in request.POST:
            #   return redirect('forecasts:district_forecast_list')

            # Regular Save button
            return redirect('forecasts:district_forecast_details_entry', saved_entry.id)  
            
        else:
            messages.error(request, "Please correct the errors below.")
            print(form.errors)  # check terminal
    else:
        form = DistrictForecastPublishForm(instance=entry)

    return render(request, 'district-forecast/table_list_details_entry_form.html', {
        'page_name': page_name,
        'forecast_id': id,
        'new_url':  reverse('forecasts:district_forecast_entry'),
        'prev_page': 'District Forecasts',
        'back_url': reverse('forecasts:district_forecast_list'),
        #'details_url': reverse('forecasts:district_forecast_details_entry', kwargs={'id': id}),
        #'api_url': reverse('zones-list'),
        'form': form,
        'entry': entry,
        'table':    table,
    })

def district_forecast_details_entry_item(request, id=None, fk=None):

    page_name = "District Forecast Details Entry"
    
    # If fk exists => update, else => create new
    if fk:
        main_entry = get_object_or_404(DistrictForecast, id=fk)
    else:
        main_entry = None
    
    # If id exists => update, else => create new
    if id:
        item_entry = get_object_or_404(DistrictForecastDetails, id=id, forecast_id=fk)
    else:
        item_entry = None

    if request.method == 'POST':
        form = DistrictForecastDetailsForm(request.POST, instance=item_entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)

            if not saved_entry.pk:
                saved_entry.created_by = request.user

            saved_entry.updated_by = request.user

            # Make sure the detail belongs to this forecast
            saved_entry.forecast = main_entry

            saved_entry.save()
            form.save_m2m()
            
            messages.success(request, "Record saved successfully.")

            # Save & Close button
            if 'btn_submit_close' in request.POST:
                return redirect('forecasts:district_forecast_details_entry',fk)

            # Regular Save button
            return redirect('forecasts:district_forecast_details_entry_item',fk,saved_entry.id)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = DistrictForecastDetailsForm(instance=item_entry)

    return render(request, 'district-forecast/entry_form_details.html', {
        'page_name': page_name,
        'prev_page': 'District Forecasts',
        'id': id,
        'forecast_id': fk,
        'main_entry': main_entry,
        'item_entry': item_entry,
        'form': form,
        'forecast_id': fk,
        'back_url': reverse('forecasts:district_forecast_details_entry', kwargs={'id': fk}),
    })

def add_background_wafs_full(canvas, doc):
    canvas.saveState()
    canvas.drawImage("static/images/letterhead/nms_wafs_full.jpg",0,0,width=PAGE_WIDTH,height=PAGE_HEIGHT,preserveAspectRatio=False,mask='auto')
    canvas.restoreState()

def add_background_climat_full(canvas, doc):
    canvas.saveState()
    canvas.drawImage("static/images/letterhead/nms_clim_full.jpg",0,0,width=PAGE_WIDTH,height=PAGE_HEIGHT,preserveAspectRatio=False,mask='auto')
    canvas.restoreState()

def get_risk_color(level):
    if not level:
        return "#000000"

    if level == 1:
        return "#3CAEA3"      # Green
    elif level == 2:
        return "#FCBF49"      # Amber
    elif level == 3:
        return "#fd7e14"      # Orange
    elif level == 4:
        return "#D62828"      # Red

    return "#000000"


############# MUNICIPALITY FORECASTS: Main Entries #############
def municipality_forecast_list(request, id=None):
    page_name = "Municipality Forecasts"
    qs = MunicipalityForecast.objects.all().order_by('-id')

    filterset = ForecastMunicipalityFilter(request.GET, queryset=qs)

    table = MunicipalityForecastTable(filterset.qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(MunicipalityForecast, id=id)

    return render(request, 'municipality-forecast/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Weather Forecasts',
        'table': table,
        "filter": filterset,
        'new_url':  reverse('forecasts:municipality_forecast_entry'),
        'back_url': reverse('forecasts:index'),
        #'api_url':  reverse('district-forecast-list'),
    })

def municipality_forecast_entry(request, id=None):

    page_name = "Municipality Forecast Entry"

    if id:
        entry = get_object_or_404(MunicipalityForecast, id=id)
    else:
        entry = None

    if request.method == 'POST':

        form = MunicipalityForecastForm(request.POST, instance=entry)

        if form.is_valid():

            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # Every save/update
            saved_entry.updated_by = request.user

            # IMPORTANT: save before using in ForeignKey queries
            saved_entry.save()

            # If your form has many-to-many fields
            form.save_m2m()

            messages.success(request, "Record saved successfully.")

            municipality_zones = MunicipalityZone.objects.all().order_by("id")[:9]

            for zone in municipality_zones:
                MunicipalityForecastDetails.objects.get_or_create(municipality_forecast=saved_entry,municipality_area=zone)

            return redirect('forecasts:municipality_forecast_details_entry',saved_entry.id)

        else:
            messages.error(request, "Unable to save record.")
            print(form.errors)

    else:
        form = MunicipalityForecastForm(instance=entry)

    return render(request, 'municipality-forecast/entry_form.html', {
        'page_name': page_name,
        'prev_page': "Municipality Forecasts",
        'new_url':  reverse('forecasts:municipality_forecast_entry'),
        'back_url':  reverse('forecasts:municipality_forecast_list'),
        'form': form,
        'entry': entry,
    })

def municipality_forecast_details_list(request, id=None, fk=None):

    #print(fk);
    page_name = "Municipality Forecast Entry"

    # Parent forecast
    parent_entry = get_object_or_404(MunicipalityForecast, id=id)

    # Get only details for this forecast
    qs = MunicipalityForecastDetails.objects.filter(municipality_forecast_id=id).order_by('id')
    table = MunicipalityForecastDetailsTable(qs)
    RequestConfig(request).configure(table)

    print("Forecast ID:", id)
    print("Details count:", qs.count())
    print(qs.query)

    return render(request, 'municipality-forecast/table_list_details.html', {
        'id' : id,
        'page_name': page_name,
        'prev_page': "Municipality Forecasts",
        'table': table,
        #'entry': entry,
        'parent_entry': parent_entry,
        'new_url': reverse('forecasts:municipality_forecast_details_entry'),
        'back_url': reverse('forecasts:municipality_forecast_list'),
        'details_url': reverse('forecasts:municipality_forecast_details_entry', kwargs={'id': id}),
    })

def municipality_forecast_details_entry(request, id):
    entry = get_object_or_404(MunicipalityForecast, id=id)
    details = list(
        MunicipalityForecastDetails.objects
        .filter(municipality_forecast_id=entry.pk)
        .order_by("id")
    )
    data = request.POST if request.method == "POST" else None
    form = MunicipalityForecastPublishForm(data, instance=entry)
    detail_forms = {
        detail.pk: MunicipalityForecastDetailEditForm(
            data, instance=detail, prefix=f"detail-{detail.pk}"
        )
        for detail in details
    }

    if request.method == "POST":
        # Evaluate every form so all errors appear at once.
        parent_valid = form.is_valid()
        row_results = [row_form.is_valid() for row_form in detail_forms.values()]
        expected_ids = {str(detail.pk) for detail in details}
        submitted_ids = request.POST.getlist("detail_ids")
        complete_submission = (
            set(submitted_ids) == expected_ids
            and len(submitted_ids) == len(expected_ids)
        )
        if not complete_submission:
            form.add_error(
                None,
                "The submitted rows do not match this forecast. "
                "Reload the page and try again.",
            )

        if parent_valid and all(row_results) and complete_submission:
            with transaction.atomic():
                form.save()
                for row_form in detail_forms.values():
                    row_form.save()
            messages.success(request, "Forecast changes saved successfully.")
            if "btn_submit_close" in request.POST:
                return redirect("forecasts:municipality_forecast_list")
            return redirect("forecasts:municipality_forecast_details_entry", id=entry.pk)

        messages.error(request, "Please correct the errors below. Changes were not saved.")

    # Render every row; do not apply RequestConfig pagination here.
    table = MunicipalityForecastDetailsTable(
        details, detail_forms=detail_forms, orderable=False
    )
    table.empty_text = "No records available"
    return render(request, "municipality-forecast/table_list_details_entry_form.html", {
        "page_name": "Municipality Forecast Details",
        "forecast_id": entry.pk,
        "new_url": reverse("forecasts:municipality_forecast_entry"),
        "prev_page": "Municipality Forecasts",
        "back_url": reverse("forecasts:municipality_forecast_list"),
        "form": form,
        "entry": entry,
        "table": table,
        "detail_forms": list(detail_forms.values()),
    })


'''def municipality_forecast_details_entry(request, id):

    page_name = "Municipality Forecast Details"
    qs = MunicipalityForecastDetails.objects.filter(municipality_forecast_id=id).order_by('id')

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(MunicipalityForecast, id=id)
    else:
        entry = None

    table = MunicipalityForecastDetailsTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    if request.method == 'POST':
        #print(request.POST)
        form = MunicipalityForecastPublishForm(request.POST, instance=entry)

        if form.is_valid():
            #saved_entry = form.save()    # Creates or updates
            messages.success(request, "Record saved successfully.")
            #return redirect('forecasts:district_forecast_details_entry', saved_entry.id)            

            # Save & Close button
            #if 'btn_submit_close' in request.POST:
            #   return redirect('forecasts:district_forecast_list')

            # Regular Save button
            #return redirect('forecasts:district_forecast_details_entry', saved_entry.id)  
            
        else:
            messages.error(request, "Please correct the errors below.")
            print(form.errors)  # check terminal
    else:
        form = MunicipalityForecastPublishForm(instance=entry)

    return render(request, 'municipality-forecast/table_list_details_entry_form.html', {
        'page_name': page_name,
        'forecast_id': id,
        'new_url':  reverse('forecasts:municipality_forecast_entry'),
        'prev_page': 'Municipality Forecasts',
        'back_url': reverse('forecasts:municipality_forecast_list'),
        #'details_url': reverse('forecasts:district_forecast_details_entry', kwargs={'id': id}),
        #'api_url': reverse('zones-list'),
        'form': form,
        'entry': entry,
        'table':    table,
    })'''

def municipality_forecast_delete(request, id):
    
    entry = get_object_or_404(MunicipalityForecast, id=id)

    qs = MunicipalityForecast.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "DELETE Municipality Forecast Entry"

    if request.method == "POST":
        entry.delete()
        messages.success(request, f"Record {id} deleted successfully.")
        return redirect('forecasts:municipality_forecast_list')  # redirect anywhere you prefer
        
    return render(request, "municipality-forecast/entry_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'details': qs
    })


@require_POST
def municipality_forecast_inline_update(request):

    record_id = request.POST.get("id")
    field = request.POST.get("field")

    allowed_fields = ["temp_max","temp_min","wind_speed","wind_condition","weather_condition","image_day","image_night"]

    if field not in allowed_fields:
        return JsonResponse({"success": False,"error": "Invalid field"}, status=400)
    
    record = get_object_or_404(MunicipalityForecastDetails,id=record_id)

    value = None
    values = None

    if field == "wind_condition":
        record.wind_condition_id = int(value) if value else None
    elif field == "wind_speed":
        record.wind_speed_id = int(value) if value else None
    elif field == "weather_condition":
        record.weather_condition_id = int(value) if value else None
    elif field == "image_day":
        record.image_day_id = int(value) if value else None
    elif field == "image_night":
        record.image_night_id = int(value) if value else None
    else:
        value = request.POST.get("value","")
        setattr(record, field, value)

    # If your model has updated_by
    #if hasattr(record, "updated_by"):
    #    record.updated_by = request.user
    #    record.save(update_fields=["updated_by"])

    record.save()
    return JsonResponse({"success": True,"id": record.id,"field": field,"value": value, "values": values })

def municipality_forecast_toggle_is_published(request, id):
    record = get_object_or_404(MunicipalityForecast, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        MunicipalityForecast.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("forecasts:municipality_forecast_list")

@require_POST
def municipality_forecast_toggle_is_published_ajax(request, id):
    record = get_object_or_404(MunicipalityForecast, id=id)

    is_published = request.POST.get("is_published") == "true"

    if is_published:
        MunicipalityForecast.objects.exclude(id=record.id).update(is_published=False)

    record.is_published = is_published
    record.save(update_fields=["is_published"])

    return JsonResponse({
        "success": True,
        "is_published": record.is_published
    })


def municipality_area_list(request, id=None):
    page_name = "Municipality Areas"
    qs = MunicipalityZone.objects.all().order_by('id')
    table = MunicipalityZoneTable(qs)
    RequestConfig(request).configure(table)
    
    return render(request, 'municipality-forecast/parameters_table_list.html', {
       'id' : id,
        'page_name': page_name,
        "prev_page": 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:municipality_area_entry'),
        'back_url': reverse('forecasts:index'),
    })

def municipality_area_entry(request, id=None):

    page_name = "Municipality Area Entry"

    # If id exists => update, else => create new
    if id:
        entry = get_object_or_404(MunicipalityZone, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = MunicipalityZoneForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save()    # Creates or updates
            return redirect('forecasts:municipality_area_list')
        
    else:
        form = MunicipalityZoneForm(instance=entry)

    return render(request, 'municipality-forecast/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Municipality Areas',
        'new_url':      reverse('forecasts:municipality_area_list'),
        'details_url':  "",
        'back_url':     reverse('forecasts:municipality_area_list'),
        'form': form,
        'entry': entry
    })

def weather_conditions_list(request, id=None):
    page_name = "Weather Conditions"
    qs = WeatherConditions.objects.all().order_by('id')
    table = WeatherConditionsTable(qs)
    RequestConfig(request).configure(table)
    
    return render(request, 'municipality-forecast/parameters_table_list.html', {
       'id' : id,
        'page_name': page_name,
        "prev_page": 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:municipality_area_entry'),
        'back_url': reverse('forecasts:index'),
    })

def wind_speed_list(request, id=None):
    page_name = "Wind Speed"
    qs = WindSpeed.objects.all().order_by('id')
    table = WeatherConditionsTable(qs)
    RequestConfig(request).configure(table)
    
    return render(request, 'municipality-forecast/parameters_table_list.html', {
       'id' : id,
        'page_name': page_name,
        "prev_page": 'Weather Forecasts',
        'table': table,
        'new_url':  reverse('forecasts:municipality_area_entry'),
        'back_url': reverse('forecasts:index'),
    })

class WIMP2FilesAPIView(APIView):

    #permission_classes = [AllowAny]
    http_method_names = ['get', 'head','options']

    def get(self, request):
        audio_dir   = os.path.join(settings.MEDIA_ROOT, "forecast", "general", "audio")
        gen_pdf_dir = os.path.join(settings.MEDIA_ROOT, "forecast", "general", "doc")
        mar_pdf_dir = os.path.join(settings.MEDIA_ROOT, "forecast", "marine", "doc")
        avi_pdf_dir = os.path.join(settings.MEDIA_ROOT, "forecast", "aviation", "doc")
        day_pdf_dir = os.path.join(settings.MEDIA_ROOT, "forecast", "daily", "doc")

        audio_url = None
        gen_pdf_url = None
        mar_pdf_url = None
        avi_pdf_url = None
        day_pdf_url = None

        # Find newest audio file
        if os.path.exists(audio_dir):
            audio_files = [
                f for f in os.listdir(audio_dir)
                if f.lower().endswith(".mp3")
            ]

            if audio_files:
                newest_audio = max(audio_files, key=lambda f: os.path.getmtime(os.path.join(audio_dir, f)))
                audio_url = request.build_absolute_uri(settings.MEDIA_URL + "forecast/general/audio/" + newest_audio)

        # Find newest General / PDF file
        if os.path.exists(gen_pdf_dir):
            gen_pdf_url = [
                f for f in os.listdir(gen_pdf_dir)
                if f.lower().endswith(".pdf")
            ]

            if gen_pdf_url:
                newest_pdf_gen  = max(gen_pdf_url, key=lambda f: os.path.getmtime(os.path.join(gen_pdf_dir, f)))
                gen_pdf_url     = request.build_absolute_uri(settings.MEDIA_URL + "forecast/general/doc/" + newest_pdf_gen)

        # Find newest Marine / PDF file
        if os.path.exists(mar_pdf_dir):
            mar_pdf_url = [
                f for f in os.listdir(mar_pdf_dir)
                if f.lower().endswith(".pdf")
            ]

            if mar_pdf_url:
                newest_pdf_mar  = max(mar_pdf_url, key=lambda f: os.path.getmtime(os.path.join(mar_pdf_dir, f)))
                mar_pdf_url     = request.build_absolute_uri(settings.MEDIA_URL + "forecast/marine/doc/" + newest_pdf_mar)

        # Find newest Aviation / PDF file
        if os.path.exists(avi_pdf_dir):
            avi_pdf_url = [
                f for f in os.listdir(avi_pdf_dir)
                if f.lower().endswith(".pdf")
            ]

            if avi_pdf_url:
                newest_pdf_avi  = max(avi_pdf_url, key=lambda f: os.path.getmtime(os.path.join(avi_pdf_dir, f)))
                avi_pdf_url     = request.build_absolute_uri(settings.MEDIA_URL + "forecast/aviation/doc/" + newest_pdf_avi)


        # Find newest Daily (4-Day) / PDF file
        if os.path.exists(day_pdf_dir):
            day_pdf_url = [
                f for f in os.listdir(day_pdf_dir)
                if f.lower().endswith(".pdf")
            ]

            if day_pdf_url:
                newest_pdf_day  = max(day_pdf_url, key=lambda f: os.path.getmtime(os.path.join(day_pdf_dir, f)))
                day_pdf_url     = request.build_absolute_uri(settings.MEDIA_URL + "forecast/daily/doc/" + newest_pdf_day)

        return Response({
            "audio":        audio_url,
            "general_pdf":  gen_pdf_url,
            "marine_pdf":   mar_pdf_url,
            "aviation_pdf": avi_pdf_url,
            "daily_pdf":    day_pdf_url
        })
    
class DistrictForecastDetailsViewSet(viewsets.ModelViewSet):
   queryset = DistrictForecastDetails.objects.all().order_by('id')
   serializer_class = DistrictForecastDetailsSerializer
   http_method_names = ['get', 'head','options']

class DistrictForecastAllViewSet(viewsets.ModelViewSet):
    queryset = DistrictForecast.objects.all().order_by("-forecast_date").prefetch_related("district_forecast_details")
    serializer_class = DistrictForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']

class DistrictForecastViewSet(viewsets.ModelViewSet):
    queryset = DistrictForecast.objects.filter(is_published=True).prefetch_related("district_forecast_details")
    serializer_class = DistrictForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']

class GeneralForecastAllViewSet(viewsets.ModelViewSet):
    queryset = ForecastGeneral.objects.all().order_by("-forecast_date","-forecast_time")
    serializer_class = GeneralForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']

class GeneralForecastViewSet(viewsets.ModelViewSet):
    queryset = ForecastGeneral.objects.filter(is_published=True)
    serializer_class = GeneralForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']

class MarineForecastDetailsViewSet(viewsets.ModelViewSet):
   queryset = ForecastMarineDetails.objects.all().order_by('id')
   serializer_class = MarineForecastDetailsSerializer
   http_method_names = ['get', 'head','options']

class MarineForecastViewSet(viewsets.ModelViewSet):
    queryset = ForecastMarine.objects.filter(is_published=True)
    serializer_class = MarineForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']

class MunicipalityForecastViewSet(viewsets.ModelViewSet):
    #queryset = MunicipalityForecast.objects.filter(is_published=True).prefetch_related("forecast_municipality_details")
    queryset = (MunicipalityForecast.objects.filter(is_published=True)
                .prefetch_related(Prefetch("forecast_municipality_details",queryset=MunicipalityForecastDetails.objects.select_related("municipality_area","wind_speed","wind_condition","weather_condition","icon_day","icon_night"))
        )
    )
    serializer_class = MunicipalityForecastSerializer
    pagination_class = None
    http_method_names = ['get', 'head','options']