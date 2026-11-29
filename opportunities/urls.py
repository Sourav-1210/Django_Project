from django.urls import path
from . import views

app_name = 'opportunities'

urlpatterns = [
    path('', views.opportunity_list, name='opportunity_list'),
    path('post/', views.post_opportunity, name='post_opportunity'),
    path('<int:pk>/', views.opportunity_detail, name='opportunity_detail'),
    path('<int:pk>/edit/', views.edit_opportunity, name='edit_opportunity'),
    path('<int:pk>/toggle-status/', views.toggle_opportunity_status, name='toggle_opportunity_status'),
    path('<int:pk>/delete/', views.delete_opportunity, name='delete_opportunity'),
    path('<int:pk>/bookmark/', views.toggle_bookmark, name='toggle_bookmark'),
]
