from accounts.models import User, Company, Institution, StudentProfile
from opportunities.models import Opportunity
from credentials.models import Credential

def portal_context(request):
    """Global context available across all templates."""
    stats = {
        'total_students_count': StudentProfile.objects.count(),
        'total_companies_count': Company.objects.count(),
        'total_opportunities_count': Opportunity.objects.filter(is_active=True).count(),
        'total_verified_credentials_count': Credential.objects.filter(status=Credential.Status.VERIFIED).count(),
    }
    
    user_unread_logs = 0
    pending_verifications_count = 0

    if request.user.is_authenticated:
        if request.user.is_institution:
            inst = getattr(request.user, 'institution_profile', None)
            if inst:
                pending_verifications_count = Credential.objects.filter(
                    student__institution=inst.institution, 
                    status=Credential.Status.PENDING
                ).count()
        elif request.user.is_faculty:
            fac = getattr(request.user, 'faculty_profile', None)
            if fac and fac.institution:
                pending_verifications_count = Credential.objects.filter(
                    student__institution=fac.institution,
                    status=Credential.Status.PENDING
                ).count()

    return {
        'portal_stats': stats,
        'pending_verifications_count': pending_verifications_count,
    }
