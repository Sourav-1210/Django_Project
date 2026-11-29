from django.urls import path
from . import views

app_name = 'skills'

urlpatterns = [
    path('taxonomy/', views.skill_list, name='skill_list'),
    path('assessments/', views.assessment_list, name='assessment_list'),
    path('assessments/<int:pk>/take/', views.take_assessment, name='take_assessment'),
    path('assessments/<int:pk>/submit/', views.submit_assessment, name='submit_assessment'),
    path('assessments/results/<int:attempt_id>/', views.assessment_result, name='assessment_result'),
    path('gap-analysis/', views.skill_gap_analysis, name='skill_gap_analysis'),
    path('add-skill/', views.add_student_skill, name='add_student_skill'),
    path('learning-resources/', views.learning_resources_list, name='learning_resources_list'),
]
