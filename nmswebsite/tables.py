# tables.py
import os

import django_tables2 as tables
import calendar

from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.html import format_html as table_format_html, format_html_join
from django.utils.text import Truncator
from django.db.models import Max
from django.db.models.functions import Greatest, Coalesce

from django.conf import settings
from django.templatetags.static import static

from .models import WebPages, WebMenus
    
class WebPagesTable(tables.Table):
    edit = tables.Column(empty_values=(), verbose_name="Edit",attrs={"th": {"style": "width:75px;","class": "text-center"}, "td": {"style": "","class": "col_edit text-center"}})
    id = tables.Column(verbose_name="ID",attrs={"th": {"style": "width:75px;","class": ""}, "td": {"style": "","class": ""}})
    page_title = tables.Column(verbose_name="Page Title", attrs={"th": {"style": "width:400px;","class": ""}, "td": {"style": "","class": ""}})
    page_url = tables.Column(verbose_name="Page URL", attrs={"th": {"style": "","class": ""}, "td": {"style": "","class": ""}})
    parent_page = tables.Column(verbose_name="Parent Page", attrs={"th": {"style": "","class": ""}, "td": {"style": "","class": ""}})
    page_order = tables.Column(verbose_name="Page Order", attrs={"th": {"style": "width:100px;","class": ""}, "td": {"style": "","class": ""}})

    website_menu = tables.Column(verbose_name="Website Menu", attrs={"th": {"style": "width:200px;","class": ""}, "td": {"style": "","class": ""}})

    is_published        = tables.TemplateColumn(template_name="webpage/publish_toggle.html", verbose_name="Status", orderable=False, 
                                attrs={"th": {"style": "width:75px;", "class": "text-center "},
                                       "td": {"style": "","class": "text-center"}}
                            )
    
    delete = tables.Column(empty_values=(), verbose_name="Delete",attrs={"th": {"style": "width:75px;","class": "col_edit"},"td": {"style": "","class": "col_delete"}})

    class Meta:
        model = WebPages
        template_name = "django_tables2/bootstrap5.html"  # or bootstrap5
        fields = ("edit","page_title", "page_url","website_menu","parent_page","is_published","page_order","id","delete")

        # Add table HTML id and CSS classes here
        attrs = {
            "class": "table table-striped table-condensed table-hover tbl_wimp3" # Bootstrap-friendly styling
        }

    def render_edit(self, record):
        url = reverse("nmswebsite:website_page_entry", args=[record.id])
        return format_html('<a href="{}" class="btn_edit"><i class="fa-solid fa-pen-to-square"></i></a>', url)

    def render_page_title(self, record):
        link_html   = '<a href="{}" class="btn_link p-0 text-decoration-none fw-bold">{}</a>'
        url         = reverse("nmswebsite:website_page_entry", args=[record.id])
        return format_html(link_html, url, record.page_title)

    '''def render_delete(self, record):
        url = reverse("nmswebsite:website_page_delete", args=[record.id])
        return format_html('<a href="{}" class="btn_delete"><i class="fa-solid fa-trash"></i></a>', url)'''


class WebMenusTable(tables.Table):
    edit = tables.Column(empty_values=(), verbose_name="Edit",attrs={"th": {"style": "width:75px;","class": "text-center"}, "td": {"style": "","class": "col_edit text-center"}})
    id = tables.Column(verbose_name="ID",attrs={"th": {"style": "width:75px;","class": ""}, "td": {"style": "","class": ""}})
    menu_title = tables.Column(verbose_name="Menu Title", attrs={"th": {"style": "width:400px;","class": ""}, "td": {"style": "","class": ""}})
    menu_url = tables.Column(verbose_name="Menu URL", attrs={"th": {"style": "","class": ""}, "td": {"style": "","class": ""}})
    parent_menu = tables.Column(verbose_name="Parent Menu", attrs={"th": {"style": "","class": ""}, "td": {"style": "","class": ""}})
    page_order = tables.Column(verbose_name="Page Order", attrs={"th": {"style": "width:100px;","class": ""}, "td": {"style": "","class": ""}})

    is_published        = tables.TemplateColumn(template_name="webpage/publish_toggle.html", verbose_name="Status", orderable=False, 
                                attrs={"th": {"style": "width:75px;", "class": "text-center "},
                                       "td": {"style": "","class": "text-center"}}
                            )
    
    delete = tables.Column(empty_values=(), verbose_name="Delete",attrs={"th": {"style": "width:75px;","class": "col_edit"},"td": {"style": "","class": "col_delete"}})

    class Meta:
        model = WebMenus
        template_name = "django_tables2/bootstrap5.html"  # or bootstrap5
        fields = ("edit","menu_title", "menu_url","parent_menu","is_published","page_order","id","delete")

        # Add table HTML id and CSS classes here
        attrs = {
            "class": "table table-striped table-condensed table-hover tbl_wimp3" # Bootstrap-friendly styling
        }

    def render_edit(self, record):
        url = reverse("nmswebsite:website_page_entry", args=[record.id])
        return format_html('<a href="{}" class="btn_edit"><i class="fa-solid fa-pen-to-square"></i></a>', url)

    def render_page_title(self, record):
        link_html   = '<a href="{}" class="btn_link p-0 text-decoration-none fw-bold">{}</a>'
        url         = reverse("nmswebsite:website_page_entry", args=[record.id])
        return format_html(link_html, url, record.page_title)

    '''def render_delete(self, record):
        url = reverse("nmswebsite:website_page_delete", args=[record.id])
        return format_html('<a href="{}" class="btn_delete"><i class="fa-solid fa-trash"></i></a>', url)'''


