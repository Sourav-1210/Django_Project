from django.urls import path
from . import views

app_name = 'collaborations'

urlpatterns = [
    path('', views.collaboration_list, name='collaboration_list'),
    path('post/', views.post_collaboration, name='post_collaboration'),
    path('<int:pk>/', views.collaboration_detail, name='collaboration_detail'),
    path('<int:pk>/apply/', views.apply_collaboration, name='apply_collaboration'),
    path('my-applications/', views.my_collaboration_applications, name='my_applications'),
]
