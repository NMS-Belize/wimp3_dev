from datetime import timezone
from unicodedata import category

from click import option
from django import forms
from pytz import timezone
from .models import TropicalWeatherAlertsCategory, TropicalWeatherAlerts, GeneralAlertsCategory, GeneralAlerts

from django.forms import inlineformset_factory

from django_toggle_switch_widget.widgets import DjangoToggleSwitchWidget
from django.core.exceptions import ValidationError

from django.db.models.functions import Lower
from django.db.models import Q

from django.utils import timezone

today = timezone.now().date()

ALERT_COLOR_CHOICES = [
    ("primary", "Primary (blue)"),
    ("secondary", "Secondary (grey)"),
    ("success", "Success (green)"),
    ("danger", "Danger (red)"),
    ("warning", "Warning (yellow)"),
    ("info", "Info (cyan)"),
    ("light", "Light"),
    ("dark", "Dark"),
]

ALERT_ICON_CHOICES = [
    ("", "Select an icon"),
    ("General", [
        ("fa-info-circle", "Info"),
        ("fa-exclamation-circle", "Alert"),
        ("fa-exclamation-triangle", "Warning"),
        ("fa-bell", "Notice / Bell"),
        ("fa-bullhorn", "Announcement"),
        ("fa-check-circle", "Check"),
        ("fa-ban", "Closed / Prohibited"),
    ])
]
'''("Weather", [
        ("fa-wind", "Wind"),
        ("fa-cloud-rain", "Rain"),
        ("fa-cloud-showers-heavy", "Heavy rain"),
        ("fa-bolt", "Thunderstorm"),
        ("fa-smog", "Fog / Smog"),
        ("fa-sun", "Sun / Heat"),
        ("fa-temperature-high", "High temperature"),
        ("fa-temperature-low", "Low temperature"),
        ("fa-snowflake", "Cold / Snow"),
        ("fa-tornado", "Tornado"),
        ("fa-umbrella", "Umbrella"),
    ]),
    ("Marine / Hazard", [
        ("fa-water", "Flooding / Water"),
        ("fa-ship", "Marine"),
        ("fa-anchor", "Small craft"),
        ("fa-fire", "Fire"),
    ]),'''

class ColorSelect(forms.Select):
    def create_option(
        self, name, value, label, selected, index,
        subindex=None, attrs=None
    ):

        option = super().create_option(
            name, value, label, selected, index,
            subindex=subindex, attrs=attrs
        )

        if value:

            severity_id = value.value if hasattr(value, "value") else value
            severity    = AlertLevel.objects.filter(pk=severity_id).first()

            if severity and severity.color:
                #option["attrs"]["style"] = (
                #    f"color: {severity.color} !important; "
                #)
                option["attrs"]["class"] = (f"{severity.description.lower()}")
                

        return option

class TropicalWeatherAlertsCategoryForm(forms.ModelForm):
    class Meta:
        model = TropicalWeatherAlertsCategory
        fields = ['category_name']
        labels = {   
            # <-- add human-friendly labels here
            'category_name': 'Category Name:'
        }
        widgets = {            
            'category_name': forms.TextInput(attrs={'class': 'form-control'})
        }

class TropicalWeatherAlertsForm(forms.ModelForm):
    class Meta:
        model = TropicalWeatherAlerts
        fields = ['storm_name', 'storm_category', 'description']

        labels = {   
            # <-- add human-friendly labels here
            'storm_name': 'Storm Name:',
            'storm_category': 'Category:',
            'description': 'Description:',
            
        }
        widgets = { 
            'storm_name':       forms.TextInput(attrs={"class": "form-control"}),
            'storm_category':   forms.Select(attrs={'class': 'form-select'}),
            'description':      forms.Textarea(attrs={'class': 'form-control'}),
        }

class GeneralAlertsCategoryForm(forms.ModelForm):
    class Meta:
        model = GeneralAlertsCategory
        fields = ["category_name"]
        widgets = {
            "category_name": forms.TextInput(attrs={"class": "form-control"}),
        }

class GeneralAlertsForm(forms.ModelForm):

    #alert_icon = forms.ChoiceField(choices=ALERT_ICON_CHOICES,label="Icon",widget=forms.Select(attrs={"class": "form-select data-bs-select", "data-bs-select": "icon"}),)
    #alert_color = forms.ChoiceField(choices=ALERT_COLOR_CHOICES,label="Colour",widget=forms.Select(attrs={"class": "form-select data-bs-select", "data-bs-select": "color" }),)

    alert_icon = forms.ChoiceField(
        choices=ALERT_ICON_CHOICES,
        label="Icon",
        widget=forms.RadioSelect(
            attrs={"class": "btn-check", "autocomplete": "off"}
        ),
    )

    alert_color = forms.ChoiceField(
        choices=ALERT_COLOR_CHOICES,
        label="Colour",
        widget=forms.RadioSelect(
            attrs={"class": "btn-check", "autocomplete": "off"}
        ),
    )

    class Meta:
        model = GeneralAlerts
        fields = ["alert_title","alert_category","description","alert_icon","alert_color","webpage_placement","is_published",]
        widgets = {
            "alert_title": forms.TextInput(attrs={"class": "form-control"}),
            "alert_category": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "webpage_placement": forms.Select(attrs={"class": "form-select"}),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {
            "alert_title": "Alert Title",
            "description": "Description",
            "alert_icon": "Icon",
            "alert_color": "Colour",
            "webpage_placement": "Web Page",
            "is_published": "Publish immediately",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["alert_category"].queryset = (GeneralAlertsCategory.objects.order_by("category_name"))
        self.fields["alert_category"].empty_label = "Select a category"
        self.fields["alert_color"].initial = "danger"

    '''def clean_alert_color(self):
        color = self.cleaned_data["alert_color"].strip()
        if not color.startswith("#") or len(color) not in (4, 7):
            raise forms.ValidationError("Enter a valid hex colour, e.g. #ff0000.")
        return color'''