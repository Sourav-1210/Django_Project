from django.contrib import admin
from .models import CollaborationOpportunity, FacultyCollaborationApplication

@admin.register(CollaborationOpportunity)
class CollaborationOpportunityAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'collaboration_type', 'duration', 'deadline', 'is_active')
    list_filter = ('collaboration_type', 'is_active')
    search_fields = ('title', 'company__name', 'target_departments')

@admin.register(FacultyCollaborationApplication)
class FacultyCollaborationApplicationAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'opportunity', 'status', 'applied_at')
    list_filter = ('status',)
    search_fields = ('faculty__user__username', 'opportunity__title')
