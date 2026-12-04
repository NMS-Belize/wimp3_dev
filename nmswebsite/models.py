from django.db import models
from django.conf import settings

from django.core.exceptions import ValidationError
from django.utils.text import slugify

# Create your models here.
class WebPages(models.Model):
    page_title          = models.CharField(max_length=50, unique=True)
    hide_title         = models.BooleanField(default=False, help_text="Hide the title for this page in the menu")
    icon_class          = models.CharField(max_length=50, blank=True, null=True, help_text="Font Awesome icon class for this page (e.g., 'fa-solid fa-home')")

    page_url            = models.CharField(max_length=300, blank=True, null=True)
    page_content        = models.TextField(null=True,blank=True)
    enable_page_content = models.BooleanField(default=False, help_text="Enable custom content for this page")

    is_published        = models.BooleanField(default=False)

    parent_page         = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name="child_pages")
    target_blank         = models.BooleanField(default=False, help_text="Open link in new tab/window")
    disable_link         = models.BooleanField(default=False, help_text="Disable the link for this page in the menu")

    page_order           = models.IntegerField(default=0, help_text="Order of the page in the menu")
    website_menu         = models.ForeignKey('WebMenus', on_delete=models.SET_NULL, null=True, blank=True, related_name="webpages")

    created_by          = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="webpages_created")
    updated_by          = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="webpages_updated")
    created_datetime    = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_datetime    = models.DateTimeField(auto_now=True,null=True)
    
    def __str__(self):
        return self.page_title

    # Inside WebPages
    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        url_fields = {
            "page_title",
            "parent_page",
            "parent_page_id",
            "page_url",
            "target_blank",
        }

        if not self.target_blank and (
            update_fields is None or url_fields.intersection(update_fields)
        ):
            page_slug = slugify(self.page_title.replace("_", "-"))
            slug_parts = [page_slug] if page_slug else []
            seen_page_ids = {self.pk} if self.pk is not None else set()
            parent = self.parent_page if self.parent_page_id else None

            while parent is not None:
                if parent.pk in seen_page_ids:
                    raise ValidationError(
                        {"parent_page": "The page hierarchy contains a circular reference."}
                    )

                seen_page_ids.add(parent.pk)
                parent_slug = slugify(parent.page_title.replace("_", "-"))
                if parent_slug:
                    slug_parts.append(parent_slug)

                parent = parent.parent_page if parent.parent_page_id else None

            self.page_url = "/".join(reversed(slug_parts)) if page_slug else None

            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"page_url"}

        super().save(*args, **kwargs)

# Create your models here.
class WebMenus(models.Model):
    menu_title          = models.CharField(max_length=50, unique=True)
    is_published        = models.BooleanField(default=False)

    created_by          = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="menu_created")
    updated_by          = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True,related_name="menu_updated")
    created_datetime    = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_datetime    = models.DateTimeField(auto_now=True,null=True)

    def __str__(self):
        return self.menu_title