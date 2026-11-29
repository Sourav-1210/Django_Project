from django.contrib import admin
from .models import Skill, StudentSkill, Assessment, Question, AssessmentAttempt, LearningResource

class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1

@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    list_filter = ('category',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}

@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ('student', 'skill', 'proficiency_level', 'is_assessed', 'assessment_score', 'verified_by_institution')
    list_filter = ('proficiency_level', 'is_assessed', 'verified_by_institution')
    search_fields = ('student__user__username', 'skill__name')

@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'skill', 'difficulty', 'duration_minutes', 'pass_percentage', 'is_active')
    list_filter = ('difficulty', 'is_active')
    inlines = [QuestionInline]

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question_text', 'assessment', 'correct_option', 'points')
    list_filter = ('assessment',)

@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'assessment', 'score_percentage', 'passed', 'completed_at')
    list_filter = ('passed', 'assessment')
    search_fields = ('student__user__username', 'assessment__title')

@admin.register(LearningResource)
class LearningResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'skill', 'resource_type', 'provider', 'difficulty', 'estimated_hours')
    list_filter = ('resource_type', 'difficulty', 'skill')
    search_fields = ('title', 'provider')
