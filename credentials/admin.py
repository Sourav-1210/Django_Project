from django.contrib import admin
from .models import Credential

@admin.register(Credential)
class CredentialAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'issuing_organization', 'institution', 'status', 'issue_date', 'verified_at')
    list_filter = ('status', 'institution')
    search_fields = ('title', 'student__user__username', 'issuing_organization', 'credential_id')
    readonly_fields = ('verification_token', 'created_at', 'updated_at')
