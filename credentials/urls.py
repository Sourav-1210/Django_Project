from django.urls import path
from . import views

app_name = 'credentials'

urlpatterns = [
    path('submit/', views.submit_credential, name='submit_credential'),
    path('my-credentials/', views.my_credentials, name='my_credentials'),
    path('pending-verifications/', views.pending_verifications, name='pending_verifications'),
    path('verify-action/<int:pk>/', views.verify_credential_action, name='verify_credential_action'),
    path('verify/<str:token>/', views.public_verify, name='public_verify'),
]
