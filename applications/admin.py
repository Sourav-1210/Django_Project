from django.contrib import admin
from .models import Application, InternshipProgressLog

class InternshipProgressLogInline(admin.TabularInline):
    model = InternshipProgressLog
    extra = 0

@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('student', 'opportunity', 'status', 'compatibility_score', 'applied_at')
    list_filter = ('status', 'opportunity__company')
    search_fields = ('student__user__username', 'opportunity__title')
    inlines = [InternshipProgressLogInline]

@admin.register(InternshipProgressLog)
class InternshipProgressLogAdmin(admin.ModelAdmin):
    list_display = ('application', 'week_number', 'title', 'mentor_rating', 'submitted_at')
    list_filter = ('mentor_rating', 'week_number')
