from collections import defaultdict

from django.db.models import Q
from rest_framework import serializers

from .models import WebMenus, WebPages

class WebPageNavigationSerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = WebPages
        fields = (
            "id",
            "page_title",
            "hide_title",
            "icon_class",
            "page_url",
            "target_blank",
            "disable_link",
            "page_order",
            "children",
        )

    def get_children(self, page):
        children = self.context["pages_by_parent"].get(page.pk, ())
        return WebPageNavigationSerializer(
            children, many=True, context=self.context
        ).data


class WebMenuNavigationSerializer(serializers.ModelSerializer):
    
    items = serializers.SerializerMethodField()

    class Meta:
        model = WebMenus
        fields = ("id", "items")

    def get_items(self, menu):
        pages = WebPages.objects.filter(
            Q(website_menu_id=menu.pk)
            | Q(website_menu__isnull=True, parent_page__isnull=False),
            is_published=True,
        ).order_by("page_order", "pk")

        pages_by_parent = defaultdict(list)

        for page in pages:
            pages_by_parent[page.parent_page_id].append(page)

        return WebPageNavigationSerializer(
            pages_by_parent.get(None, ()),
            many=True,
            context={**self.context, "pages_by_parent": pages_by_parent},
        ).data