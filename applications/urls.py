from django.urls import path
from . import views

app_name = 'applications'

urlpatterns = [
    path('apply/<int:opportunity_id>/', views.apply_opportunity, name='apply_opportunity'),
    path('my-applications/', views.student_applications, name='student_applications'),
    path('recruiter/pipeline/', views.recruiter_pipeline, name='recruiter_pipeline'),
    path('recruiter/opportunity/<int:opportunity_id>/', views.recruiter_applicants, name='recruiter_applicants'),
    path('status/update/<int:application_id>/', views.update_application_status, name='update_application_status'),
    path('log/submit/<int:application_id>/', views.submit_progress_log, name='submit_progress_log'),
    path('logs/<int:application_id>/', views.progress_log_list, name='progress_log_list'),
    path('log/review/<int:log_id>/', views.review_progress_log, name='review_progress_log'),
]
