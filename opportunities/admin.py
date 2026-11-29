from django.contrib import admin
from .models import Opportunity, OpportunitySkill, OpportunityBookmark

class OpportunitySkillInline(admin.TabularInline):
    model = OpportunitySkill
    extra = 1

@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'opportunity_type', 'work_mode', 'location', 'formatted_stipend', 'deadline', 'is_active')
    list_filter = ('opportunity_type', 'work_mode', 'is_active', 'company')
    search_fields = ('title', 'company__name', 'location', 'description')
    inlines = [OpportunitySkillInline]

@admin.register(OpportunityBookmark)
class OpportunityBookmarkAdmin(admin.ModelAdmin):
    list_display = ('student', 'opportunity', 'created_at')
