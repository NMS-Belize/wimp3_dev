from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.contrib import messages

from django_tables2 import RequestConfig

from django.shortcuts import render, redirect, get_object_or_404

from rest_framework import viewsets

from .models import WebMenus, WebPages
from .forms import WebPagesForm, WebsiteMenuForm
from .tables import WebPagesTable, WebMenusTable
from .serializers import WebMenuNavigationSerializer

# Create your views here.
def index(request):

    buttons_main = [
        {
            "url_view": reverse("nmswebsite:website_page_list"),
            "url_add": reverse("nmswebsite:website_page_entry"),
            "image": static("/button_icons/webpage.png"),
            "text": "Website Pages",
            "permission_view": "nmswebsite.view_websitepages",
            "permission_add": "nmswebsite.add_websitepages",
        },
        {
            "url_view": reverse("nmswebsite:menu_list"),
            "url_add": reverse("nmswebsite:menu_entry"),
            "image": static("/button_icons/application.png"),
            "text": "Menus",
            "permission_view": "nmswebsite.view_websitemenus",
            "permission_add": "nmswebsite.add_websitemenus",
        },
    ]

    '''buttons_parameters = [
        {
            "url_view": reverse("alerts:tropical_alerts_category_list"),
            "url_add": reverse("alerts:tropical_alerts_category_entry"),
            "image": static("/button_icons/alert.png"),
            "text_cat": "Tropical Weather",
            "text": "Alert Category",
            "permission_view": "alerts.view_tropicalweatheralertscategory",
            "permission_add": "alerts.add_tropicalweatheralertscategory",
        },
    ]'''

    # Add permission status to each button
    for button in buttons_main:
        button["has_permission_view"] = request.user.has_perm(button["permission_view"])
        button["has_permission_add"] = request.user.has_perm(button["permission_add"])

    '''for buttonp in buttons_parameters:
        buttonp["has_permission_view"] = request.user.has_perm(buttonp["permission_view"])
        buttonp["has_permission_add"] = request.user.has_perm(buttonp["permission_add"])'''

    context = {
        'page_name': "Website Management Dashboard",
        'buttons_view': buttons_main,
        'buttons_add':  buttons_main,
        #'buttons_p_view': buttons_parameters,
        #'buttons_p_add': buttons_parameters
    }
    return render(request, 'web_home.html', context)

def website_page_list(request, id=None):
    page_name = "Website Pages List"

    qs = WebPages.objects.all().order_by('parent_page','page_order','page_title')
    table = WebPagesTable(qs, empty_text="No records available")
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(WebPages, id=id)

    return render(request, 'webpage/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Website Dashboard',
        'table': table,
        #"filter": filterset,
        'new_url':  reverse('nmswebsite:website_page_entry'),
        'back_url': reverse('nmswebsite:index'),
        #'api_url':  reverse('general-weather-forecast-list'),
    })

def website_page_entry(request, id=None):

    page_name = "Webpage Entry"

    if id:
        entry = get_object_or_404(WebPages, id=id)
    else:
        entry = None

    if request.method == 'POST':
        
        form = WebPagesForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)
            
            if not saved_entry.pk:
                saved_entry.created_by = request.user

            saved_entry.updated_by = request.user
            saved_entry.save()

            action = request.POST.get("submit_action")

            if action == "continue":
                messages.success(request,"Webpage saved successfully.")
                return redirect("nmswebsite:website_page_entry", saved_entry.id)
            elif action == "close":
                messages.success(request,"Webpage saved successfully.")
                return redirect("nmswebsite:website_page_list")
        
    else:
        form = WebPagesForm(instance=entry)

    return render(request, 'webpage/entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Website Dashboard',
        'new_url':      reverse('nmswebsite:website_page_entry'),
        'details_url':  "",
        'back_url':     reverse('nmswebsite:website_page_list'),
        #'api_url':      "/api/pest-risk/",
        'form': form,
        'entry': entry
    })

def webpage_toggle_is_published(request, id):
    record = get_object_or_404(WebPages, id=id)

    if not record.is_published:
        # Unpublish ALL records first
        #WebPages.objects.filter(is_published=True).update(is_published=False)

        # Publish selected
        record.is_published = True
        status = "published"

    else:
        # If already published → unpublish it
        record.is_published = False
        status = "unpublished"

    record.save(update_fields=["is_published"])

    messages.success(request, f"Record {status} successfully.")
    return redirect("nmswebsite:website_page_list")


def menu_entry(request, id=None):

    page_name = "Menu Entry"

    if id:
        entry = get_object_or_404(WebMenus, id=id)
    else:
        entry = None

    if request.method == 'POST':
        
        form = WebsiteMenuForm(request.POST, instance=entry)

        if form.is_valid():
            saved_entry = form.save(commit=False)
            
            if not saved_entry.pk:
                saved_entry.created_by = request.user

            saved_entry.updated_by = request.user
            saved_entry.save()

            action = request.POST.get("submit_action")

            if action == "continue":
                messages.success(request,"Menu saved successfully.")
                return redirect("nmswebsite:menu_entry", saved_entry.id)
            elif action == "close":
                messages.success(request,"Menu saved successfully.")
                return redirect("nmswebsite:menu_list")
        
    else:
        form = WebsiteMenuForm(instance=entry)

    return render(request, 'menu/parameters_entry_form.html', {
        'page_name':    page_name,
        'prev_page':    'Website Dashboard',
        'new_url':      reverse('nmswebsite:menu_entry'),
        'details_url':  "",
        'back_url':     reverse('nmswebsite:menu_list'),
        #'api_url':      "/api/pest-risk/",
        'form': form,
        'entry': entry
    })

def menu_list(request, id=None):
    page_name = "Menus List"

    qs = WebMenus.objects.all().order_by('menu_title')
    table = WebMenusTable(qs, empty_text="No records available")
    RequestConfig(request).configure(table)

    # Load entry ONLY if id is provided
    entry = None
    if id is not None:
        entry = get_object_or_404(WebMenus, id=id)

    return render(request, 'webpage/table_list_main.html', {
        'id' : id,
        'entry': entry,  
        'page_name': page_name,
        'prev_page': 'Website Dashboard',
        'table': table,
        #"filter": filterset,
        'new_url':  reverse('nmswebsite:menu_entry'),
        'back_url': reverse('nmswebsite:index'),
        #'api_url':  reverse('general-weather-forecast-list'),
    })

class WebMenuNavigationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = WebMenus.objects.order_by("pk")
    serializer_class = WebMenuNavigationSerializer