from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('dashboard/', views.institution_dashboard, name='institution_dashboard'),
    path('students/', views.student_directory, name='student_directory'),
    path('students/<int:pk>/', views.institution_student_detail, name='institution_student_detail'),
    path('drives/', views.placement_drives, name='placement_drives'),
    path('applications/', views.placement_applications, name='placement_applications'),
    path('companies/', views.company_coordination, name='company_coordination'),
    path('skills/', views.institution_skills, name='institution_skills'),
    path('export/csv/', views.export_placement_csv, name='export_placement_csv'),
]

