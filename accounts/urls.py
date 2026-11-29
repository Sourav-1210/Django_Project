from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_select, name='register_select'),
    path('register/student/', views.register_student, name='register_student'),
    path('register/recruiter/', views.register_recruiter, name='register_recruiter'),
    path('register/faculty/', views.register_faculty, name='register_faculty'),
    path('register/institution/', views.register_institution, name='register_institution'),
    
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    
    path('dashboard/student/', views.student_dashboard, name='student_dashboard'),
    path('dashboard/recruiter/', views.recruiter_dashboard, name='recruiter_dashboard'),
    path('dashboard/faculty/', views.faculty_dashboard, name='faculty_dashboard'),
    
    path('talent/discovery/', views.candidate_discovery, name='candidate_discovery'),
    
    path('profile/edit/', views.profile_edit, name='profile_edit'),
    path('resume/download/', views.serve_student_resume, name='serve_my_resume'),
    path('resume/download/<str:username>/', views.serve_student_resume, name='serve_student_resume'),
    path('resume/delete/', views.delete_student_resume, name='delete_student_resume'),
    path('resume/<str:username>/', views.serve_student_resume, name='serve_resume'),
    path('projects/add/', views.add_student_project, name='add_student_project'),
    path('projects/delete/<int:pk>/', views.delete_student_project, name='delete_student_project'),
    
    path('portfolio/<str:username>/', views.public_portfolio, name='public_portfolio'),
]
