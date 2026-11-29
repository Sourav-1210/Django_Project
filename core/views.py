from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from accounts.models import User, Company, Institution, StudentProfile
from opportunities.models import Opportunity
from skills.models import Skill, Assessment
from collaborations.models import CollaborationOpportunity

def home(request):
    """Landing page for Academia–Industry Connect (AIC) Talent Platform."""
    featured_opportunities = Opportunity.objects.filter(is_active=True).select_related('company')[:6]
    skills_list = Skill.objects.all()[:8]
    collaborations = CollaborationOpportunity.objects.filter(is_active=True)[:3]

    context = {
        'featured_opportunities': featured_opportunities,
        'skills_list': skills_list,
        'collaborations': collaborations,
    }
    return render(request, 'core/home.html', context)


def about(request):
    """About page outlining Academia–Industry Connect (AIC) platform architecture and pillars."""
    return render(request, 'core/about.html')


@login_required
def dashboard_redirect(request):
    """Role-aware redirection to appropriate portal dashboard."""
    user = request.user
    if user.is_superuser:
        return redirect('/admin/')
    elif user.is_student:
        return redirect('accounts:student_dashboard')
    elif user.is_recruiter:
        return redirect('accounts:recruiter_dashboard')
    elif user.is_faculty:
        return redirect('accounts:faculty_dashboard')
    elif user.is_institution:
        return redirect('analytics:institution_dashboard')
    return redirect('core:home')
