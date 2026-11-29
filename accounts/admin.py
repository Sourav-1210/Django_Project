from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Institution, Company, StudentProfile, RecruiterProfile, FacultyProfile, InstitutionProfile, StudentProject

class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_verified', 'is_staff')
    list_filter = ('role', 'is_verified', 'is_staff', 'is_superuser')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Platform Details', {'fields': ('role', 'phone', 'is_verified')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Platform Details', {'fields': ('role', 'phone', 'is_verified')}),
    )

@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'city', 'state', 'is_verified')
    search_fields = ('name', 'code', 'city')
    list_filter = ('is_verified', 'state')

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'industry', 'location', 'is_verified')
    search_fields = ('name', 'industry', 'location')
    list_filter = ('is_verified', 'industry')

@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'institution', 'degree', 'branch', 'cgpa', 'graduation_year', 'is_placed')
    list_filter = ('degree', 'branch', 'graduation_year', 'is_placed', 'institution')
    search_fields = ('user__first_name', 'user__last_name', 'user__username', 'roll_number')

@admin.register(RecruiterProfile)
class RecruiterProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'company', 'designation', 'official_email')
    search_fields = ('user__username', 'company__name', 'designation')

@admin.register(FacultyProfile)
class FacultyProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'institution', 'department', 'designation')
    list_filter = ('department', 'institution')

@admin.register(InstitutionProfile)
class InstitutionProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'institution', 'designation')

@admin.register(StudentProject)
class StudentProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'tech_stack', 'featured', 'created_at')
    list_filter = ('featured',)
    search_fields = ('title', 'tech_stack', 'student__user__username')

admin.site.register(User, UserAdmin)
