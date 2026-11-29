from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.db.models import Q
from django.core.paginator import Paginator
from .models import Application, InternshipProgressLog
from .forms import ApplicationSubmitForm, InternshipProgressLogForm, MentorFeedbackForm
from accounts.models import StudentProfile, RecruiterProfile, FacultyProfile
from opportunities.models import Opportunity
from skills.matching import SkillMatchingEngine

@login_required
def apply_opportunity(request, opportunity_id):
    """Student submits application with deterministic compatibility evaluation."""
    if not request.user.is_student:
        messages.error(request, "Only students can apply for opportunities.")
        return redirect('opportunities:opportunity_detail', pk=opportunity_id)

    student = get_object_or_404(StudentProfile, user=request.user)
    opportunity = get_object_or_404(Opportunity, pk=opportunity_id, is_active=True)

    # Opportunity lifecycle check: expired postings cannot accept new applications
    if opportunity.is_expired:
        messages.error(
            request,
            f"The application deadline for '{opportunity.title}' has passed ({opportunity.deadline.strftime('%d %b %Y')}). "
            "New applications are closed."
        )
        return redirect('opportunities:opportunity_detail', pk=opportunity.id)

    # Check for duplicate
    existing_app = Application.objects.filter(student=student, opportunity=opportunity).first()
    if existing_app:
        messages.info(request, "You have already submitted an application for this role.")
        return redirect('applications:student_applications')

    # Calculate deterministic compatibility match
    match_data = SkillMatchingEngine.calculate_match(student, opportunity)

    if request.method == 'POST':
        form = ApplicationSubmitForm(request.POST)
        if form.is_valid():
            app = form.save(commit=False)
            app.student = student
            app.opportunity = opportunity
            app.compatibility_score = match_data['match_percentage']
            app.match_breakdown_cached = {
                'match_percentage': match_data['match_percentage'],
                'matched_count': match_data['matched_count'],
                'total_required': match_data['total_required'],
                'explanation': match_data['explanation'],
                'cgpa_eligible': match_data['cgpa_eligible'],
                'matched_skills': match_data['matched_skills'],
                'missing_skills': match_data['missing_skills'],
            }
            app.save()
            messages.success(request, f"Application for '{opportunity.title}' submitted! Compatibility score: {match_data['match_percentage']}%.")
            return redirect('applications:student_applications')
    else:
        form = ApplicationSubmitForm()

    return render(request, 'applications/apply_form.html', {
        'opportunity': opportunity,
        'student': student,
        'match_data': match_data,
        'form': form,
    })


@login_required
def student_applications(request):
    """View all applications submitted by the logged-in student."""
    if not request.user.is_student:
        return redirect('core:dashboard')

    student = get_object_or_404(StudentProfile, user=request.user)
    applications = student.applications.select_related(
        'opportunity__company', 'opportunity__recruiter'
    ).order_by('-applied_at')

    return render(request, 'applications/student_applications.html', {
        'student': student,
        'applications': applications,
    })


@login_required
def recruiter_pipeline(request):
    """
    Comprehensive recruiter candidate pipeline across all or filtered opportunities.
    Provides status filtering, search, sorting by deterministic compatibility,
    direct resume download (for applicants), and stage management.
    """
    if not request.user.is_recruiter:
        return HttpResponseForbidden("Recruiter access required.")

    recruiter = get_object_or_404(
        RecruiterProfile.objects.select_related('company', 'user'),
        user=request.user
    )
    opportunities = recruiter.opportunities.all().order_by('-created_at')

    opportunity_id = request.GET.get('opportunity')
    status_filter = request.GET.get('status')
    search_query = request.GET.get('q', '').strip()

    applications = Application.objects.filter(
        opportunity__recruiter=recruiter
    ).select_related(
        'student__user', 'student__institution', 'opportunity', 'opportunity__company'
    ).prefetch_related('student__skills__skill')

    if opportunity_id:
        try:
            opp_id = int(opportunity_id)
            applications = applications.filter(opportunity_id=opp_id)
        except ValueError:
            pass

    if status_filter and status_filter in dict(Application.Status.choices):
        applications = applications.filter(status=status_filter)

    if search_query:
        applications = applications.filter(
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query) |
            Q(student__user__username__icontains=search_query) |
            Q(student__roll_number__icontains=search_query) |
            Q(student__degree__icontains=search_query) |
            Q(student__branch__icontains=search_query) |
            Q(opportunity__title__icontains=search_query)
        ).distinct()

    # Stage counts for pipeline stage tabs
    base_qs = Application.objects.filter(opportunity__recruiter=recruiter)
    if opportunity_id:
        try:
            base_qs = base_qs.filter(opportunity_id=int(opportunity_id))
        except ValueError:
            pass

    stage_counts = {
        'ALL': base_qs.count(),
        'APPLIED': base_qs.filter(status=Application.Status.APPLIED).count(),
        'UNDER_REVIEW': base_qs.filter(status=Application.Status.UNDER_REVIEW).count(),
        'SHORTLISTED': base_qs.filter(status=Application.Status.SHORTLISTED).count(),
        'INTERVIEW': base_qs.filter(status=Application.Status.INTERVIEW).count(),
        'ACCEPTED': base_qs.filter(status=Application.Status.ACCEPTED).count(),
        'REJECTED': base_qs.filter(status=Application.Status.REJECTED).count(),
    }

    # Sorting: default by -compatibility_score, then -applied_at
    applications = applications.order_by('-compatibility_score', '-applied_at')

    # Pagination
    paginator = Paginator(applications, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    today = timezone.now().date()
    active_postings_count = recruiter.opportunities.filter(is_active=True, deadline__gte=today).count()
    total_applicants_count = base_qs.count()

    return render(request, 'applications/recruiter_pipeline.html', {
        'recruiter': recruiter,
        'opportunities': opportunities,
        'page_obj': page_obj,
        'selected_opportunity': int(opportunity_id) if opportunity_id and opportunity_id.isdigit() else None,
        'selected_status': status_filter,
        'search_query': search_query,
        'stage_counts': stage_counts,
        'statuses': Application.Status.choices,
        'active_postings_count': active_postings_count,
        'total_applicants_count': total_applicants_count,
    })


@login_required
def recruiter_applicants(request, opportunity_id):
    """
    Recruiter views all applicants for an opportunity ranked by deterministic compatibility score.
    Provides transparent match explanation breakdown and status management.
    """
    if not request.user.is_recruiter:
        return HttpResponseForbidden()

    opportunity = get_object_or_404(
        Opportunity.objects.select_related('company', 'recruiter__user'),
        pk=opportunity_id,
        recruiter__user=request.user
    )

    recruiter = opportunity.recruiter
    status_filter = request.GET.get('status')
    
    # Get ranked candidates with explainable breakdowns
    ranked_candidates = SkillMatchingEngine.get_ranked_candidates_for_opportunity(opportunity)

    if status_filter:
        ranked_candidates = [c for c in ranked_candidates if c['application'].status == status_filter]

    today = timezone.now().date()
    active_postings_count = recruiter.opportunities.filter(is_active=True, deadline__gte=today).count()
    total_applicants_count = Application.objects.filter(opportunity__recruiter=recruiter).count()

    return render(request, 'applications/recruiter_applicants.html', {
        'opportunity': opportunity,
        'recruiter': recruiter,
        'candidates': ranked_candidates,
        'selected_status': status_filter,
        'statuses': Application.Status.choices,
        'active_postings_count': active_postings_count,
        'total_applicants_count': total_applicants_count,
    })


@login_required
def update_application_status(request, application_id):
    """Recruiter updates candidate application status."""
    if not request.user.is_recruiter:
        return HttpResponseForbidden()

    application = get_object_or_404(
        Application.objects.select_related('opportunity__recruiter__user'), 
        pk=application_id, 
        opportunity__recruiter__user=request.user
    )

    if request.method == 'POST':
        new_status = request.POST.get('status')
        recruiter_notes = request.POST.get('recruiter_notes', '')
        interview_details = request.POST.get('interview_details', '')

        if new_status not in dict(Application.Status.choices):
            messages.error(request, "Invalid status choice specified.")
        elif not application.can_transition_to(new_status):
            messages.error(
                request,
                f"Unauthorized status transition: Cannot move candidate from '{application.get_status_display()}' "
                f"to '{dict(Application.Status.choices).get(new_status, new_status)}'."
            )
        else:
            application.status = new_status
            application.recruiter_notes = recruiter_notes
            application.interview_details = interview_details
            application.save()
            messages.success(request, f"Updated {application.student.full_name}'s status to: {application.get_status_display()}.")

    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('applications:recruiter_applicants', opportunity_id=application.opportunity.id)


@login_required
def submit_progress_log(request, application_id):
    """Student submits a weekly log for an active/accepted internship."""
    if not request.user.is_student:
        return HttpResponseForbidden()

    application = get_object_or_404(
        Application, pk=application_id, student__user=request.user
    )

    if application.status not in [Application.Status.ACCEPTED, Application.Status.SHORTLISTED]:
        messages.warning(request, "Weekly progress logs are available for accepted or active placements.")

    if request.method == 'POST':
        form = InternshipProgressLogForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.application = application
            log.save()
            messages.success(request, f"Week {log.week_number} progress log submitted successfully!")
            return redirect('applications:progress_log_list', application_id=application.id)
    else:
        # Suggest next week number
        last_log = application.progress_logs.order_by('-week_number').first()
        next_week = (last_log.week_number + 1) if last_log else 1
        form = InternshipProgressLogForm(initial={'week_number': next_week})

    return render(request, 'applications/submit_progress_log.html', {
        'application': application,
        'form': form,
    })


@login_required
def progress_log_list(request, application_id):
    """List progress logs for an application."""
    application = get_object_or_404(Application, pk=application_id)
    
    # Authorized if student owner, recruiter for the opportunity, or faculty from same institution
    is_owner = (request.user.is_student and application.student.user == request.user)
    is_recruiter = (request.user.is_recruiter and application.opportunity.recruiter.user == request.user)
    is_faculty = (request.user.is_faculty and application.student.institution == getattr(getattr(request.user, 'faculty_profile', None), 'institution', None))
    is_inst = (request.user.is_institution and application.student.institution == getattr(getattr(request.user, 'institution_profile', None), 'institution', None))

    if not (is_owner or is_recruiter or is_faculty or is_inst or request.user.is_superuser):
        return HttpResponseForbidden("Not authorized to view these logs.")

    logs = application.progress_logs.all().order_by('week_number')
    feedback_form = MentorFeedbackForm()

    return render(request, 'applications/progress_log_list.html', {
        'application': application,
        'logs': logs,
        'can_give_feedback': (is_recruiter or is_faculty or is_inst),
        'feedback_form': feedback_form,
    })


@login_required
def review_progress_log(request, log_id):
    """Faculty or Recruiter leaves mentor feedback and rating on a progress log."""
    log = get_object_or_404(InternshipProgressLog, pk=log_id)
    
    can_review = (
        request.user.is_recruiter and log.application.opportunity.recruiter.user == request.user
    ) or (
        request.user.is_faculty and log.application.student.institution == getattr(getattr(request.user, 'faculty_profile', None), 'institution', None)
    ) or request.user.is_institution or request.user.is_superuser

    if not can_review:
        return HttpResponseForbidden()

    if request.method == 'POST':
        form = MentorFeedbackForm(request.POST, instance=log)
        if form.is_valid():
            updated_log = form.save(commit=False)
            updated_log.reviewed_by = request.user
            updated_log.reviewed_at = timezone.now()
            updated_log.save()
            messages.success(request, f"Mentor feedback recorded for Week {log.week_number}.")

    return redirect('applications:progress_log_list', application_id=log.application.id)
