from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.db.models import Q
from .models import Opportunity, OpportunitySkill, OpportunityBookmark
from .forms import OpportunityCreateForm, OpportunitySkillForm
from accounts.models import RecruiterProfile, StudentProfile
from skills.models import Skill
from skills.matching import SkillMatchingEngine
from applications.models import Application

def opportunity_list(request):
    """Search and filter opportunities with personalized match scoring for students."""
    query = request.GET.get('q', '').strip()
    opp_type = request.GET.get('type')
    work_mode = request.GET.get('mode')
    location = request.GET.get('location', '').strip()
    skill_filter = request.GET.get('skill')
    sort_by = request.GET.get('sort', 'latest')

    opportunities = Opportunity.objects.filter(is_active=True).select_related('company', 'recruiter')

    if query:
        opportunities = opportunities.filter(
            Q(title__icontains=query) |
            Q(company__name__icontains=query) |
            Q(description__icontains=query) |
            Q(required_skills__skill__name__icontains=query)
        ).distinct()

    if opp_type:
        opportunities = opportunities.filter(opportunity_type=opp_type)
    if work_mode:
        opportunities = opportunities.filter(work_mode=work_mode)
    if location:
        opportunities = opportunities.filter(location__icontains=location)
    if skill_filter:
        opportunities = opportunities.filter(required_skills__skill__slug=skill_filter)

    student = None
    bookmarked_ids = set()
    applied_ids = set()
    scored_opportunities = []

    if request.user.is_authenticated and request.user.is_student:
        student = getattr(request.user, 'student_profile', None)
        if student:
            bookmarked_ids = set(student.bookmarks.values_list('opportunity_id', flat=True))
            applied_ids = set(student.applications.values_list('opportunity_id', flat=True))
            
            # Rank/Score using SkillMatchingEngine
            for opp in opportunities:
                match_data = SkillMatchingEngine.calculate_match(student, opp)
                scored_opportunities.append({
                    'opportunity': opp,
                    'match_percentage': match_data['match_percentage'],
                    'matched_count': match_data['matched_count'],
                    'total_required': match_data['total_required'],
                    'missing_skills': match_data['missing_skills'],
                    'cgpa_eligible': match_data['cgpa_eligible'],
                    'explanation': match_data['explanation'],
                    'is_applied': opp.id in applied_ids,
                    'is_bookmarked': opp.id in bookmarked_ids,
                })
            
            if sort_by == 'match':
                scored_opportunities.sort(key=lambda x: (x['match_percentage'], x['opportunity'].created_at), reverse=True)
            else:
                scored_opportunities.sort(key=lambda x: x['opportunity'].created_at, reverse=True)
    else:
        for opp in opportunities:
            scored_opportunities.append({
                'opportunity': opp,
                'match_percentage': None,
                'is_applied': False,
                'is_bookmarked': False,
            })

    skills_tax = Skill.objects.all()[:20]

    return render(request, 'opportunities/opportunity_list.html', {
        'opportunities': scored_opportunities,
        'types': Opportunity.OpportunityType.choices,
        'work_modes': Opportunity.WorkMode.choices,
        'skills_tax': skills_tax,
        'selected_type': opp_type,
        'selected_mode': work_mode,
        'selected_skill': skill_filter,
        'search_query': query,
        'location_query': location,
        'sort_by': sort_by,
    })


def opportunity_detail(request, pk):
    """Comprehensive view of opportunity with full deterministic match breakdown."""
    opportunity = get_object_or_404(
        Opportunity.objects.select_related('company', 'recruiter__user').prefetch_related('required_skills__skill'),
        pk=pk
    )

    match_result = None
    is_applied = False
    is_bookmarked = False
    application = None

    if request.user.is_authenticated and request.user.is_student:
        student = getattr(request.user, 'student_profile', None)
        if student:
            match_result = SkillMatchingEngine.calculate_match(student, opportunity)
            application = Application.objects.filter(student=student, opportunity=opportunity).first()
            is_applied = application is not None
            is_bookmarked = OpportunityBookmark.objects.filter(student=student, opportunity=opportunity).exists()

    required_skills = opportunity.required_skills.select_related('skill').all()

    return render(request, 'opportunities/opportunity_detail.html', {
        'opportunity': opportunity,
        'required_skills': required_skills,
        'match_result': match_result,
        'is_applied': is_applied,
        'is_bookmarked': is_bookmarked,
        'application': application,
    })


@login_required
def post_opportunity(request):
    """Allows industry recruiter to post a new internship or placement role."""
    if not request.user.is_recruiter:
        messages.error(request, "Only verified recruiter accounts can publish opportunities.")
        return redirect('core:home')

    recruiter = get_object_or_404(RecruiterProfile, user=request.user)

    if request.method == 'POST':
        form = OpportunityCreateForm(request.POST)
        if form.is_valid():
            opportunity = form.save(commit=False)
            opportunity.recruiter = recruiter
            opportunity.company = recruiter.company
            opportunity.save()

            # Process dynamically submitted required skills
            skill_ids = request.POST.getlist('skill_id[]')
            min_proficiencies = request.POST.getlist('min_proficiency[]')
            weights = request.POST.getlist('weight[]')
            mandatory_list = request.POST.getlist('is_mandatory[]')

            for i in range(len(skill_ids)):
                if skill_ids[i]:
                    try:
                        s_id = int(skill_ids[i])
                        prof = int(min_proficiencies[i]) if i < len(min_proficiencies) else 2
                        w = float(weights[i]) if i < len(weights) else 1.0
                        is_mand = (str(i) in mandatory_list) or (f"mand_{i}" in mandatory_list)
                        OpportunitySkill.objects.create(
                            opportunity=opportunity,
                            skill_id=s_id,
                            min_proficiency=prof,
                            weight=w,
                            is_mandatory=is_mand
                        )
                    except (ValueError, IndexError):
                        continue

            messages.success(request, f"Opportunity '{opportunity.title}' published successfully!")
            return redirect('opportunities:opportunity_detail', pk=opportunity.id)
    else:
        form = OpportunityCreateForm()

    all_skills = Skill.objects.all()
    return render(request, 'opportunities/post_opportunity.html', {
        'form': form,
        'all_skills': all_skills,
    })


@login_required
def edit_opportunity(request, pk):
    """Recruiter edits existing opportunity."""
    if not request.user.is_recruiter:
        return HttpResponseForbidden()

    opportunity = get_object_or_404(Opportunity, pk=pk, recruiter__user=request.user)

    if request.method == 'POST':
        form = OpportunityCreateForm(request.POST, instance=opportunity)
        if form.is_valid():
            form.save()
            messages.success(request, "Opportunity updated successfully.")
            return redirect('opportunities:opportunity_detail', pk=opportunity.id)
    else:
        form = OpportunityCreateForm(instance=opportunity)

    existing_skills = opportunity.required_skills.select_related('skill').all()
    all_skills = Skill.objects.all()

    return render(request, 'opportunities/edit_opportunity.html', {
        'form': form,
        'opportunity': opportunity,
        'existing_skills': existing_skills,
        'all_skills': all_skills,
    })


@login_required
def delete_opportunity(request, pk):
    """Recruiter deletes opportunity."""
    if not request.user.is_recruiter:
        return HttpResponseForbidden()
    opportunity = get_object_or_404(Opportunity, pk=pk, recruiter__user=request.user)
    if request.method == 'POST':
        title = opportunity.title
        opportunity.delete()
        messages.success(request, f"Opportunity '{title}' deleted.")
        return redirect('accounts:recruiter_dashboard')
    return render(request, 'opportunities/confirm_delete.html', {'opportunity': opportunity})


@login_required
def toggle_opportunity_status(request, pk):
    """Allows recruiter to close or reopen an opportunity posting."""
    if not request.user.is_recruiter:
        return HttpResponseForbidden("Recruiter credentials required.")
    
    opportunity = get_object_or_404(Opportunity, pk=pk, recruiter__user=request.user)
    
    if request.method == 'POST':
        if opportunity.is_active:
            opportunity.is_active = False
            opportunity.save()
            messages.success(request, f"Opportunity '{opportunity.title}' has been closed to new applications.")
        else:
            today = timezone.now().date()
            if opportunity.deadline < today:
                messages.warning(
                    request,
                    f"Opportunity '{opportunity.title}' has an expired deadline ({opportunity.deadline.strftime('%d %b %Y')}). "
                    "Please edit the application deadline to reopen this posting."
                )
            else:
                opportunity.is_active = True
                opportunity.save()
                messages.success(request, f"Opportunity '{opportunity.title}' has been successfully reopened.")
    
    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('accounts:recruiter_dashboard')


@login_required
def toggle_bookmark(request, pk):
    """Toggles bookmark for student."""
    if not request.user.is_student:
        return HttpResponseForbidden()
    student = get_object_or_404(StudentProfile, user=request.user)
    opportunity = get_object_or_404(Opportunity, pk=pk)
    
    bookmark = OpportunityBookmark.objects.filter(student=student, opportunity=opportunity).first()
    if bookmark:
        bookmark.delete()
        messages.info(request, "Opportunity removed from bookmarks.")
    else:
        OpportunityBookmark.objects.create(student=student, opportunity=opportunity)
        messages.success(request, "Opportunity bookmarked successfully!")

    return redirect(request.META.get('HTTP_REFERER', 'opportunities:opportunity_list'))
