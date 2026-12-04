from datetime import timezone
from unicodedata import category

from django_ckeditor_5.widgets import CKEditor5Widget

from click import option
from django import forms
from pytz import timezone
from .models import WebPages, WebMenus

from django.utils import timezone

today = timezone.now().date()

class WebPagesForm(forms.ModelForm):
    class Meta:
        model = WebPages
        fields = ['page_title','page_url','page_content','enable_page_content','parent_page','page_order','is_published','target_blank','disable_link','website_menu','hide_title','icon_class']
        labels = {   
            # <-- add human-friendly labels here
            'page_title': 'Title:',
            'page_url': 'URL:',
            'page_content': 'Content:',
            'enable_page_content': 'Enable Content:',
            'parent_page': 'Parent Page:',
            'page_order': 'Page Order:',
            'is_published': 'Is Published:',
            'target_blank': 'Open in New Tab:',
            'disable_link': 'Disable Link:',
        }
        widgets = {            
            'page_title': forms.TextInput(attrs={'class': 'form-control'}),
            'page_url': forms.TextInput(attrs={'class': 'form-control'}),
            "page_content": CKEditor5Widget(attrs={"class": "django_ckeditor_5"},config_name="default"),
            'parent_page': forms.Select(attrs={'class': 'form-select select2'}),
            'page_order': forms.NumberInput(attrs={'class': 'form-control','style': 'width: 120px;'}),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            'target_blank': forms.CheckboxInput(attrs={"class": "form-check-input"}),
            'disable_link': forms.CheckboxInput(attrs={"class": "form-check-input"}),
            'enable_page_content': forms.CheckboxInput(attrs={"class": "form-check-input"}),
            'website_menu': forms.Select(attrs={"class": "form-select select2"}),
            'hide_title': forms.CheckboxInput(attrs={"class": "form-check-input"}),
            'icon_class': forms.TextInput(attrs={"class": "form-control"}),
        }

class WebsiteMenuForm(forms.ModelForm):
    class Meta:
        model = WebMenus
        fields = ['menu_title','is_published']
        labels = {   
            # <-- add human-friendly labels here
            'menu_title': 'Menu Title:',
            'is_published': 'Is Published:'
        }
        widgets = {            
            'menu_title': forms.TextInput(attrs={'class': 'form-control'}),
            'is_published': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }
    
