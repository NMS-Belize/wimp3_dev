from multiprocessing import context
from pyexpat.errors import messages
from django.contrib import messages

from django.core import serializers
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template import loader
from django.templatetags.static import static
from django.urls import reverse, reverse_lazy
from django_tables2 import RequestConfig

from django.contrib.auth.decorators import login_required, permission_required
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, ListView, UpdateView

from django.contrib.auth.mixins import LoginRequiredMixin

from requests import request

from django.core.management import call_command
from wimp import serializers

#from .forms import *
from .models import CAPAlerts, CAPAlertDetails, TropicalWeatherAlerts, TropicalWeatherAlertsCategory, GeneralAlerts, GeneralAlertsCategory
from .tables import CAPAlertsTable, TropicalWeatherALertsCategoryTable, TropicalWeatherALertsTable, GeneralAlertsTable, GeneralAlertsCategoryTable
from .forms import TropicalWeatherAlertsCategoryForm, TropicalWeatherAlertsForm, GeneralAlertsForm, GeneralAlertsCategoryForm
from .serializers import  CAPAlertsSerializer, CAPAlertDetailsSerializer, CAPAlertsAllSerializer, TropicalAlertsSerializer, TropicalAlertsCategoriesSerializer, GeneralAlertsSerializer

from rest_framework import viewsets

def index(request):

    buttons_main = [
        {
            "url_view": reverse("alerts:cap_alerts_list"),
            #"url_add": reverse("alerts:cap_alerts_import_page"),
            "image": static("/button_icons/cap_logo.png"),
            "text": "CAP Alerts",
            "permission_view": "alerts.view_capalerts",
            "permission_add": "alerts.add_capalerts",
        },
        {
            "url_view": reverse("alerts:tropical_alerts_list"),
            "url_add": reverse("alerts:tropical_alerts_entry"),
            "image": static("/button_icons/storm.png"),
            "text": "Tropical Weather Alerts",
            "permission_view": "alerts.view_tropicalweatheralerts",
            "permission_add": "alerts.add_tropicalweatheralerts",
        },
        {
            "url_view": reverse("alerts:general_alerts_list"),
            "url_add": reverse("alerts:general_alerts_entry"),
            "image": static("/button_icons/warning.png"),
            "text": "General Alerts",
            "permission_view": "alerts.view_tropicalweatheralerts",
            "permission_add": "alerts.add_tropicalweatheralerts",
        }
    ]

    buttons_parameters = [
        {
            "url_view": reverse("alerts:tropical_alerts_category_list"),
            "url_add": reverse("alerts:tropical_alerts_category_entry"),
            "image": static("/button_icons/alert.png"),
            "text_cat": "Tropical Weather",
            "text": "Alert Category",
            "permission_view": "alerts.view_tropicalweatheralertscategory",
            "permission_add": "alerts.add_tropicalweatheralertscategory",
        },
        {
            "url_view": reverse("alerts:general_alerts_category_list"),
            "url_add": reverse("alerts:general_alerts_category_entry"),
            "image": static("/button_icons/alert2.png"),
            "text_cat": "General Alerts",
            "text": "Alert Category",
            "permission_view": "alerts.view_generalalertscategory",
            "permission_add": "alerts.add_generalalertscategory",
        }
    ]

    # Add permission status to each button
    for button in buttons_main:
        button["has_permission_view"] = request.user.has_perm(button["permission_view"])
        button["has_permission_add"] = request.user.has_perm(button["permission_add"])

    for buttonp in buttons_parameters:
        buttonp["has_permission_view"] = request.user.has_perm(buttonp["permission_view"])
        buttonp["has_permission_add"] = request.user.has_perm(buttonp["permission_add"])

    context = {
        'page_name': "Alerts Dashboard",
        'buttons_view': buttons_main,
        'buttons_add':  buttons_main,
        'buttons_p_view': buttons_parameters,
        'buttons_p_add': buttons_parameters
    }
    return render(request, 'alerts_home.html', context)

def cap_alerts_list(request, id=None):

    page_name   = "CAP Alerts List"
    qs          = CAPAlerts.objects.all().order_by("-details__expires","-pubdate")
    table       = CAPAlertsTable(qs)

    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    
    if id is not None:
        entry = get_object_or_404(CAPAlerts, guid=id)

    context = {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': "Alerts Dashboard",
        'table': table,
        'new_url': reverse('alerts:cap_alerts_import'),
        'back_url': reverse('alerts:index'),
        'api_url': reverse('cap-list'),
    }
    return render(request, 'cap/cap_list_template.html', context)

@require_POST
def cap_alerts_import(request, id=None):

    try:
        # Execute Django management command
        call_command("fetch_cap_alerts")
        #messages.success(request,"CAP alerts fetched successfully!")
        return JsonResponse({ 
            "success": True, 
            "message": "CAP alerts fetched successfully!" ,
            "redirect_url": reverse("alerts:cap_alerts_list")
        })

    except Exception as e:
        #messages.error(request,f"Failed to fetch CAP alerts: {str(e)}")
        return JsonResponse({"success": False,"message": f"Failed to import CAP alerts: {str(e)}"}, status=500)

def cap_alerts_import_page(request, id=None):

    context = {
        "page_name": "CAP Alerts Details",
        "prev_page": "CAP Alerts List",
        "back_url": reverse("alerts:cap_alerts_list"),
    }
    return render(request,"cap/entry_form.html",context)

def cap_alerts_details(request, id=None):

    main_entry = None
    entry_details = None

    if id is not None:
        main_entry   = get_object_or_404(CAPAlerts, id=id)
        guid = main_entry.guid

        entry_details = CAPAlertDetails.objects.filter(identifier=main_entry.guid).first()

    context = {
        'page_name': "CAP Alerts Details",
        'prev_page': 'CAP Alerts List',
        'main_entry': main_entry,
        'entry_details': entry_details,
        'back_url': reverse('alerts:cap_alerts_list'),
    }
    return render(request, 'cap/table_list_details.html', context)

def cap_alert_toggle_is_published(request, id):

    record = get_object_or_404(CAPAlerts, id=id)
    record.is_published = not record.is_published
    record.save(update_fields=["is_published"])

    status = "published" if record.is_published else "unpublished"
    messages.success(request, f"Record {status} successfully.")

    return redirect("alerts:cap_alerts_list")

def tropical_alerts_category_list(request, id=None):

    page_name = "Tropical Weather Alerts Categories"
    qs = TropicalWeatherAlertsCategory.objects.all().order_by('id')
    table = TropicalWeatherALertsCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Alerts Dashboard',
        'table': table,
        'new_url':  reverse('alerts:tropical_alerts_category_entry'),
        'back_url': reverse('alerts:index'),
    }
    return render(request, 'tropical-alerts/parameters_table_list.html', context)

@login_required
def tropical_alerts_category_entry(request, id=None):

    page_name = "Tropical Weather Alert Category Entry"

    if id:
        entry = get_object_or_404(TropicalWeatherAlertsCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = TropicalWeatherAlertsCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # New and updated records
            saved_entry.updated_by = request.user
            saved_entry.save()
            return redirect('alerts:tropical_alerts_category_list', saved_entry.id)
        
    else:
        form = TropicalWeatherAlertsCategoryForm(instance=entry)

    return render(request, 'parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Alerts Dashboard',
        'new_url':      reverse('alerts:tropical_alerts_category_list'),
        'details_url':  "",
        'back_url':     reverse('alerts:tropical_alerts_category_list'),
        #'api_url':      "/api/pest-risk/",
        'form': form,
        'entry': entry
    })

def tropical_alerts_category_delete(request, id):

    entry = get_object_or_404(TropicalWeatherAlertsCategory, id=id)
    
    qs = TropicalWeatherAlertsCategory.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Tropical Weather Alert Category Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('alerts:tropical_alerts_category_list')  # redirect anywhere you prefer

    return render(request, "tropical-alerts/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('alerts:tropical_alerts_category_list'),
        'details': qs
    })

def tropical_alerts_list(request, id=None):

    page_name = "Tropical Weather Alerts"
    qs = TropicalWeatherAlerts.objects.all().order_by('id')
    table = TropicalWeatherALertsTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None

    context = {
        #'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Alerts Dashboard',
        'table': table,
        'new_url':  reverse('alerts:tropical_alerts_entry'),
        'back_url': reverse('alerts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'tropical-alerts/table_list.html', context)

@login_required
def tropical_alerts_entry(request, id=None):

    page_name = "Tropical Weather Alert Entry"

    if id:
        entry = get_object_or_404(TropicalWeatherAlerts, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = TropicalWeatherAlertsForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # New and updated records
            saved_entry.updated_by = request.user
            saved_entry.save()
            return redirect('alerts:tropical_alerts_list', saved_entry.id)
        
    else:
        form = TropicalWeatherAlertsForm(instance=entry)

    return render(request, 'tropical-alerts/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Tropical Weather Alerts',
        'new_url':      reverse('alerts:tropical_alerts_list'),
        'back_url':     reverse('alerts:tropical_alerts_list'),
        #'api_url':      "/api/pest-risk/",
        'form': form
    })

def tropical_alerts_delete(request, id):
    entry = get_object_or_404(TropicalWeatherAlerts, id=id)
    
    qs = TropicalWeatherAlerts.objects.all().order_by('id')
    qs = qs.order_by('id')
    
    page_name = "Tropical Weather Alert Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('alerts:tropical_alerts_list')  # redirect anywhere you prefer

    return render(request, "tropical-alerts/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('alerts:tropical_alerts_list'),
        'details': qs
    })

def tropical_alerts_toggle_is_published(request, id):

    record = get_object_or_404(TropicalWeatherAlerts, id=id)
    record.is_published = not record.is_published
    record.save(update_fields=["is_published"])

    status = "published" if record.is_published else "unpublished"
    messages.success(request, f"Record {status} successfully.")

    return redirect("alerts:tropical_alerts_list")


def general_alerts_category_list(request):

    page_name = "General Alerts Category"

    qs = GeneralAlertsCategory.objects.all().order_by("id")

    table = GeneralAlertsCategoryTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided

    context = {
        #'id' : id,
        'page_name': page_name,
        'prev_page': 'Alerts Dashboard',
        'table': table,
        'new_url':  reverse('alerts:general_alerts_category_entry'),
        'back_url': reverse('alerts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'general-alerts/parameters_table_list.html', context)

def general_alerts_category_entry(request, id=None):

    page_name = "General Alerts Category Entry"

    if id:
        entry = get_object_or_404(GeneralAlertsCategory, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = GeneralAlertsCategoryForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # New and updated records
            saved_entry.updated_by = request.user
            saved_entry.save()

            messages.success(request,"Entry saved successfully.")
            return redirect('alerts:general_alerts_category_list')
        else:
            messages.error(request, f"Entry could not be saved: {form.errors.as_text()}")
    else:
        form = GeneralAlertsCategoryForm(instance=entry)
        
    return render(request, 'parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'General Alerts',
        'new_url':      reverse('alerts:general_alerts_category_list'),
        'back_url':     reverse('alerts:general_alerts_category_list'),
        'form': form
    })

def general_alerts_category_delete(request, id):
    entry = get_object_or_404(GeneralAlertsCategory, id=id)

    if request.method == "POST":
        entry.delete()
        messages.success(request, "Entry deleted successfully.")
        return redirect('alerts:general_alerts_category_list')

    return render(request, 'general-alerts/parameters_delete.html', {
        'entry': entry,
        'page_name': "General Alerts Category Delete",
        'back_url': reverse('alerts:general_alerts_category_list')
    })
    
def general_alerts_delete(request, id):
    entry = get_object_or_404(GeneralAlerts, id=id)

    if request.method == "POST":
        entry.delete()
        messages.success(request, "Entry deleted successfully.")
        return redirect('alerts:general_alerts_category_list')

    return render(request, 'general-alerts/parameters_delete.html', {
        'entry': entry,
        'page_name': "General Alerts Category Delete",
        'back_url': reverse('alerts:general_alerts_category_list')
    })
    
    page_name = "Tropical Weather Alert Entry"

    if request.method == "POST":
        entry.delete()
        return redirect('alerts:tropical_alerts_list')  # redirect anywhere you prefer

    return render(request, "tropical-alerts/parameters_delete.html", {
        "entry": entry,
        'page_name': page_name,
        'back_url': reverse('alerts:tropical_alerts_list'),
        'details': qs
    })   

class AuditFormMixin:

    """Stamps created_by / updated_by from the logged-in user."""

    def form_valid(self, form):
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        form.instance.updated_by = self.request.user
        return super().form_valid(form)

def general_alerts_list(request):

    page_name = "General Alerts"

    qs = GeneralAlerts.objects.all().order_by("id")

    table = GeneralAlertsTable(qs)
    table.empty_text = "No records available"
    RequestConfig(request).configure(table)

    context = {
        'page_name': page_name,
        'prev_page': 'Alerts Dashboard',
        'table': table,
        'new_url':  reverse('alerts:general_alerts_entry'),
        'back_url': reverse('alerts:index'),
        #'api_url': "/api/pest-risk/",
    }
    return render(request, 'general-alerts/parameters_table_list.html', context)

def general_alerts_entry(request, id=None):

    page_name = "General Alerts Category Entry"
    
    if id:
        entry = get_object_or_404(GeneralAlerts, id=id)
    else:
        entry = None

    if request.method == 'POST':
        form = GeneralAlertsForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)

            # New record only
            if entry is None:
                saved_entry.created_by = request.user

            # New and updated records
            saved_entry.updated_by = request.user
            saved_entry.save()

            #messages.success(request,"Entry saved successfully.")
            #return redirect('alerts:general_alerts_list')

            action = request.POST.get("submit_action")
            
            if action == "continue":
                messages.success(request,"Alert saved successfully.")
                return redirect('alerts:general_alerts_entry', saved_entry.id)
            elif action == "close":
                messages.success(request,"Alert saved successfully.")
                return redirect("alerts:general_alerts_list")
        else:
            messages.error(request, f"Entry could not be saved: {form.errors.as_text()}")
    else:
        form = GeneralAlertsForm(instance=entry)

    return render(request, 'general-alerts/entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'General Alerts',
        'new_url':      reverse('alerts:general_alerts_list'),
        'back_url':     reverse('alerts:general_alerts_list'),
        'form': form
    })

def general_alerts_toggle_is_published(request, id):

    record = get_object_or_404(GeneralAlerts, id=id)
    record.is_published = not record.is_published
    record.save(update_fields=["is_published"])

    status = "published" if record.is_published else "unpublished"
    messages.success(request, f"Record {status} successfully.")

    return redirect("alerts:general_alerts_list")


#API endpoint that allows groups to be viewed or edited.
class CAPAlertsAllViewSet(viewsets.ModelViewSet):
   queryset = CAPAlerts.objects.all()
   serializer_class = CAPAlertsAllSerializer
   http_method_names = ['get', 'head','options']

class CAPAlertsViewSet(viewsets.ModelViewSet):
   queryset = CAPAlerts.objects.filter(is_published=True)
   serializer_class = CAPAlertsSerializer
   http_method_names = ['get', 'head','options']

class CAPAlertDetailsViewSet(viewsets.ModelViewSet):
   queryset = CAPAlertDetails.objects.all()
   serializer_class = CAPAlertDetailsSerializer
   http_method_names = ['get', 'head','options']

class TropicalAlertsAllViewSet(viewsets.ModelViewSet):
   queryset = TropicalWeatherAlerts.objects.filter(is_published=True)
   serializer_class = TropicalAlertsSerializer
   http_method_names = ['get', 'head','options']

class GeneralAlertsViewSet(viewsets.ModelViewSet):
   queryset = GeneralAlerts.objects.filter(is_published=True)
   serializer_class = GeneralAlertsSerializer
   http_method_names = ['get', 'head','options']