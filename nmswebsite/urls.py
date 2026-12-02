from django.urls import path
from . import views

app_name = 'nmswebsite'

urlpatterns = [
    path('index', views.index, name='index'),
    
    ## WEBSITE PAGE LIST
    path('website-pages/list/', views.website_page_list, name="website_page_list"),
    path('website-pages/list/<int:id>/', views.website_page_list, name='website_page_list'),
    path('website-pages/entry/', views.website_page_entry, name="website_page_entry"),
    path('website-pages/entry/<int:id>/', views.website_page_entry, name='website_page_entry'),
    #path('website-pages/entry/<int:id>/delete/', views.website_page
    path('website-pages/entry/<int:id>/toggle-publish/', views.webpage_toggle_is_published, name='webpage_toggle_is_published'),
    
    ## MENU ENTRY
    path('menus/entry/', views.menu_entry, name="menu_entry"),
    path('menus/entry/<int:id>/', views.menu_entry, name='menu_entry'),
    path('menus/list/', views.menu_list, name="menu_list"),
    path('menus/list/<int:id>/', views.menu_list, name='menu_list'),


]