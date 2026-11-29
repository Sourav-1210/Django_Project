import csv
import json
import re
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, HttpResponse, Http404
from django.contrib import messages
from django.utils import timezone
from django.db.models import Count, Avg, Q
from django.core.paginator import Paginator

from accounts.models import (
    StudentProfile, Institution, InstitutionProfile,
    Company, FacultyProfile, User
)
from accounts.services import calculate_student_profile_completion
from opportunities.models import Opportunity, OpportunitySkill
from applications.models import Application, InternshipProgressLog
from credentials.models import Credential
from skills.models import Skill, StudentSkill, AssessmentAttempt
from collaborations.models import CollaborationOpportunity, FacultyCollaborationApplication

# Indicative Institutional Benchmark (standard campus benchmark, configurable policy)
# Note: This is an institutional benchmark and not a universal recruiter cutoff.
# Individual recruiters configure independent academic criteria (Opportunity.min_cgpa).
DEFAULT_INSTITUTION_BENCHMARK_CGPA = 6.0


def get_user_institution(user):
    """
    Resolves the authorized Institution instance for the logged-in user.
    Enforces strict multi-tenant isolation by never relying on client-supplied
    institution IDs.
    """
    if not user.is_authenticated:
        return None
    if user.is_institution:
        inst_profile = getattr(user, 'institution_profile', None)
        if inst_profile:
            return inst_profile.institution
    elif user.is_faculty:
        fac_profile = getattr(user, 'faculty_profile', None)
        if fac_profile:
            return fac_profile.institution
    elif user.is_superuser:
        return Institution.objects.first()
    return None


def is_placement_officer(user):
    """
    Role check: Verifies if the authenticated user has full institutional placement
    directorate administration privileges (Placement Officers and Superusers).
    Faculty members do not receive administrative placement authority.
    """
    return user.is_authenticated and (user.is_institution or user.is_superuser)


def sanitize_csv_cell(value):
    """
    Sanitizes CSV cell data against formula injection / CSV Injection attacks.
    Preserves legitimate numeric types (integers, floats, Decimals) while
    neutralizing malicious formulas that start with =, +, -, @, \\t, \\r, or
    newline-embedded formula expressions.
    """
    if value is None:
        return ""

    # Preserve native numeric types
    if isinstance(value, (int, float)):
        return value

    s = str(value)
    # Strip null bytes and BOM characters
    s = s.replace('\x00', '').replace('\ufeff', '')

    stripped = s.strip()
    if not stripped:
        return ""

    # Legitimate numbers (e.g. "-5", "-12.50", "42", "+91") are preserved as clean numbers
    if re.fullmatch(r'[-+]?\d+(\.\d+)?', stripped):
        return stripped

    DANGEROUS_PREFIXES = ('=', '+', '-', '@', '\t', '\r')

    # Handle multiline cells to prevent newline-embedded formula injection
    lines = s.split('\n')
    sanitized_lines = []
    for line in lines:
        line_lstrip = line.lstrip()
        if line_lstrip and line_lstrip[0] in DANGEROUS_PREFIXES:
            if re.fullmatch(r'[-+]?\d+(\.\d+)?', line_lstrip):
                sanitized_lines.append(line)
            else:
                sanitized_lines.append(f"'{line}")
        else:
            sanitized_lines.append(line)

    result = "\n".join(sanitized_lines)
    # Ensure cell starting with dangerous character is prefixed with apostrophe
    if stripped[0] in DANGEROUS_PREFIXES and not result.startswith("'"):
        result = f"'{result}"

    return result


@login_required
def institution_dashboard(request):
    """
    Comprehensive Placement & Skill Analytics Dashboard for Institutions.
    Renders live KPIs, department breakdowns, and interactive Chart.js analytics,
    scoped strictly to the authorized institution.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    today = timezone.now().date()

    # Filter base student queryset for this institution
    students_qs = StudentProfile.objects.all()
    if institution:
        students_qs = students_qs.filter(institution=institution)

    # Department filter from request
    branch_filter = request.GET.get('branch', '').strip()
    if branch_filter:
        students_qs = students_qs.filter(branch=branch_filter)

    total_students = students_qs.count()
    active_students = students_qs.filter(user__is_active=True).count()

    # Placement readiness: students meeting indicative institutional benchmark
    eligible_students = students_qs.filter(cgpa__gte=DEFAULT_INSTITUTION_BENCHMARK_CGPA).count()

    # Unique placed students (students marked placed OR with accepted job offers)
    placed_students = students_qs.filter(
        Q(is_placed=True) | Q(applications__status=Application.Status.ACCEPTED)
    ).distinct().count()

    # Placement percentage uses unique placed students as numerator and total students as denominator
    placement_percentage = (
        round((placed_students / total_students * 100), 1)
        if total_students > 0 else 0.0
    )

    # Active applications from these students
    student_ids = students_qs.values_list('id', flat=True)
    all_apps = Application.objects.filter(student__in=student_ids)

    total_applications = all_apps.count()
    unique_applicants = students_qs.filter(applications__isnull=False).distinct().count()

    # Distinct student counts per stage (avoids double-counting students with multiple applications)
    shortlisted_students = all_apps.filter(status=Application.Status.SHORTLISTED).values('student').distinct().count()
    interviewed_students = all_apps.filter(status=Application.Status.INTERVIEW).values('student').distinct().count()

    # Total accepted offers across all applications
    offers_count = all_apps.filter(status=Application.Status.ACCEPTED).count()

    # Active internships log count
    active_internship_logs = InternshipProgressLog.objects.filter(
        application__student__in=student_ids
    ).count()

    # Verified & pending credentials count for this institution
    verified_creds_count = Credential.objects.filter(
        student__in=student_ids, status=Credential.Status.VERIFIED
    ).count()
    pending_creds_count = Credential.objects.filter(
        student__in=student_ids, status=Credential.Status.PENDING
    ).count()

    # Active campus drives (opportunities where students of this institution have applied)
    active_campus_drives = Opportunity.objects.filter(
        is_active=True, deadline__gte=today, applications__student__in=student_ids
    ).distinct().count()

    # Total active platform opportunities
    active_opportunities_count = Opportunity.objects.filter(
        is_active=True, deadline__gte=today
    ).count()

    # Partner companies: strictly companies with actual student applications or faculty collaborations
    partner_companies_count = Company.objects.filter(
        Q(opportunities__applications__student__in=student_ids) |
        Q(collaborations__applications__faculty__institution=institution)
    ).distinct().count()

    # Pending faculty collaboration requests
    pending_collaborations_count = 0
    if institution:
        pending_collaborations_count = FacultyCollaborationApplication.objects.filter(
            faculty__institution=institution,
            status=FacultyCollaborationApplication.Status.APPLIED
        ).count()

    # Department-wise statistics for Chart 1: optimized single-pass GROUP BY query
    branches = StudentProfile.Branch.choices
    dept_map = {b[0]: {'total': 0, 'placed': 0, 'interning': 0, 'label': b[1]} for b in branches}

    dept_totals_qs = students_qs.values('branch').annotate(total=Count('id', distinct=True))
    for item in dept_totals_qs:
        if item['branch'] in dept_map:
            dept_map[item['branch']]['total'] = item['total']

    dept_placed_qs = students_qs.filter(
        Q(is_placed=True) | Q(applications__status=Application.Status.ACCEPTED)
    ).values('branch').annotate(placed=Count('id', distinct=True))
    for item in dept_placed_qs:
        if item['branch'] in dept_map:
            dept_map[item['branch']]['placed'] = item['placed']

    dept_intern_qs = InternshipProgressLog.objects.filter(
        application__student__in=student_ids
    ).values('application__student__branch').annotate(interning=Count('application__student', distinct=True))
    for item in dept_intern_qs:
        b_code = item['application__student__branch']
        if b_code in dept_map:
            dept_map[b_code]['interning'] = item['interning']

    dept_stats = []
    dept_labels = []
    dept_totals = []
    dept_placed = []
    dept_interning = []
    for b_code, data in dept_map.items():
        if data['total'] > 0:
            dept_stats.append({
                'branch': data['label'],
                'branch_code': b_code,
                'total': data['total'],
                'placed': data['placed'],
                'interning': data['interning'],
            })
            dept_labels.append(data['label'])
            dept_totals.append(data['total'])
            dept_placed.append(data['placed'])
            dept_interning.append(data['interning'])

    # Skill Gap Data for Chart 2: Top demanded skills vs institution student average
    top_demanded_skills = (
        OpportunitySkill.objects.values('skill__id', 'skill__name')
        .annotate(demand_count=Count('opportunity_id'), avg_req=Avg('min_proficiency'))
        .order_by('-demand_count')[:6]
    )

    skill_gap_labels = []
    skill_req_levels = []
    skill_stu_levels = []

    for item in top_demanded_skills:
        skill_id = item['skill__id']
        skill_name = item['skill__name']
        avg_required = round(float(item['avg_req'] or 2.0), 2)

        stu_avg = StudentSkill.objects.filter(
            student__in=student_ids, skill_id=skill_id
        ).aggregate(avg_prof=Avg('proficiency_level'))['avg_prof'] or 1.0

        skill_gap_labels.append(skill_name)
        skill_req_levels.append(avg_required)
        skill_stu_levels.append(round(float(stu_avg), 2))

    # Application Funnel vs Pipeline Distribution
    # Cumulative progression through hiring gates
    stage_shortlisted_or_beyond = all_apps.filter(
        status__in=[Application.Status.SHORTLISTED, Application.Status.INTERVIEW, Application.Status.ACCEPTED]
    ).count()
    stage_interview_or_beyond = all_apps.filter(
        status__in=[Application.Status.INTERVIEW, Application.Status.ACCEPTED]
    ).count()

    # Point-in-time active pipeline status
    count_applied = all_apps.filter(status=Application.Status.APPLIED).count()
    count_under_review = all_apps.filter(status=Application.Status.UNDER_REVIEW).count()
    count_shortlisted = all_apps.filter(status=Application.Status.SHORTLISTED).count()
    count_interview = all_apps.filter(status=Application.Status.INTERVIEW).count()
    count_accepted = offers_count
    count_rejected = all_apps.filter(status=Application.Status.REJECTED).count()

    funnel_labels = ['Total Applied', 'Shortlisted or Beyond', 'Interviewed or Beyond', 'Accepted Offers']
    funnel_values = [total_applications, stage_shortlisted_or_beyond, stage_interview_or_beyond, offers_count]

    # Assessment Performance stats for Chart 4
    attempts_qs = AssessmentAttempt.objects.filter(student__in=student_ids)
    total_assessments_taken = attempts_qs.count()
    assessments_passed = attempts_qs.filter(passed=True).count()
    assessments_failed = total_assessments_taken - assessments_passed

    chart_data_json = json.dumps({
        'dept_labels': dept_labels,
        'dept_totals': dept_totals,
        'dept_placed': dept_placed,
        'dept_interning': dept_interning,
        'skill_gap_labels': skill_gap_labels,
        'skill_req_levels': skill_req_levels,
        'skill_stu_levels': skill_stu_levels,
        'funnel_labels': funnel_labels,
        'funnel_data': funnel_values,
        'pipeline_labels': ['Applied (Screening)', 'Under Review', 'Shortlisted', 'Interview', 'Accepted', 'Rejected'],
        'pipeline_data': [count_applied, count_under_review, count_shortlisted, count_interview, count_accepted, count_rejected],
        'assessment_labels': ['Passed', 'Needs Improvement'],
        'assessment_data': [assessments_passed, assessments_failed],
    })

    context = {
        'institution': institution,
        'total_students': total_students,
        'active_students': active_students,
        'active_profiles': active_students,
        'eligible_students': eligible_students,
        'placement_eligible': eligible_students,
        'placed_students': placed_students,
        'placement_percentage': placement_percentage,
        'total_applications': total_applications,
        'unique_applicants': unique_applicants,
        'shortlisted_students': shortlisted_students,
        'distinct_shortlisted': shortlisted_students,
        'interviewed_students': interviewed_students,
        'distinct_interviewed': interviewed_students,
        'offers_count': offers_count,
        'accepted_offers': offers_count,
        'active_internship_logs': active_internship_logs,
        'verified_creds_count': verified_creds_count,
        'pending_creds_count': pending_creds_count,
        'active_campus_drives': active_campus_drives,
        'active_opportunities_count': active_opportunities_count,
        'partner_companies_count': partner_companies_count,
        'pending_collaborations_count': pending_collaborations_count,
        'dept_stats': dept_stats,
        'branches': branches,
        'selected_branch': branch_filter,
        'chart_data_json': chart_data_json,
        'is_placement_officer': is_placement_officer(user),
        'benchmark_cgpa': DEFAULT_INSTITUTION_BENCHMARK_CGPA,
    }
    return render(request, 'analytics/institution_dashboard.html', context)


@login_required
def student_directory(request):
    """
    Searchable, filterable directory of students enrolled at the logged-in institution.
    Provides multi-criteria filtering: branch, graduation year, placement status,
    profile completion tracking, and academic benchmark indicators.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    search_query = request.GET.get('q', '').strip()
    branch_filter = request.GET.get('branch', '').strip()
    grad_year_filter = request.GET.get('grad_year', request.GET.get('graduation_year', '')).strip()
    placement_filter = request.GET.get('status', request.GET.get('placement_status', '')).strip().lower()
    completion_filter = request.GET.get('completion_min', request.GET.get('completion', '')).strip()
    eligibility_filter = request.GET.get('eligible', request.GET.get('eligibility', '')).strip().lower()
    min_cgpa_filter = request.GET.get('min_cgpa', '').strip()
    skill_filter = request.GET.get('skill', '').strip()
    sort_by = request.GET.get('sort', '-updated_at').strip()

    # Pre-fetch skills, credentials, projects, and applications to eliminate N+1 queries during completion scoring
    students_qs = StudentProfile.objects.all().select_related(
        'user', 'institution'
    ).prefetch_related('skills__skill', 'credentials', 'projects', 'applications')

    if institution:
        students_qs = students_qs.filter(institution=institution)

    if search_query:
        students_qs = students_qs.filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(roll_number__icontains=search_query) |
            Q(bio__icontains=search_query)
        ).distinct()

    if branch_filter:
        students_qs = students_qs.filter(branch=branch_filter)

    if grad_year_filter:
        try:
            students_qs = students_qs.filter(graduation_year=int(grad_year_filter))
        except ValueError:
            pass

    if placement_filter in ['placed', '1', 'true']:
        students_qs = students_qs.filter(is_placed=True)
    elif placement_filter in ['unplaced', 'seeking', '0', 'false']:
        students_qs = students_qs.filter(is_placed=False)

    if eligibility_filter in ['1', 'true', 'eligible']:
        students_qs = students_qs.filter(cgpa__gte=DEFAULT_INSTITUTION_BENCHMARK_CGPA)
    elif eligibility_filter in ['0', 'false', 'ineligible']:
        students_qs = students_qs.filter(cgpa__lt=DEFAULT_INSTITUTION_BENCHMARK_CGPA)

    if min_cgpa_filter:
        try:
            students_qs = students_qs.filter(cgpa__gte=float(min_cgpa_filter))
        except ValueError:
            pass

    if skill_filter:
        students_qs = students_qs.filter(skills__skill__name__icontains=skill_filter).distinct()

    # Sorting
    if sort_by in ['cgpa_desc', 'cgpa']:
        students_qs = students_qs.order_by('-cgpa', 'user__first_name')
    elif sort_by in ['roll', 'roll_number']:
        students_qs = students_qs.order_by('roll_number')
    elif sort_by in ['graduation_year', 'grad_year']:
        students_qs = students_qs.order_by('-graduation_year', 'user__first_name')
    elif sort_by in ['name']:
        students_qs = students_qs.order_by('user__first_name', 'user__last_name')
    else:
        students_qs = students_qs.order_by('-updated_at', '-id')

    # Performance optimization:
    # If completion filter is not specified, paginate the queryset FIRST and only calculate completion for the active page!
    if not completion_filter:
        total_matches = students_qs.count()
        placed_matches = students_qs.filter(is_placed=True).count()
        eligible_matches = students_qs.filter(cgpa__gte=DEFAULT_INSTITUTION_BENCHMARK_CGPA).count()

        paginator = Paginator(students_qs, 15)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

        for s in page_obj:
            comp = calculate_student_profile_completion(s)
            s.completion_pct = comp['score']
    else:
        # Calculate completion scores & filter in-memory when completion threshold is active
        student_list = []
        total_matches = 0
        placed_matches = 0
        eligible_matches = 0

        for s in students_qs:
            comp = calculate_student_profile_completion(s)
            s.completion_pct = comp['score']
            try:
                min_c = int(completion_filter)
                if s.completion_pct < min_c:
                    continue
            except ValueError:
                if completion_filter.upper() == 'COMPLETED' and s.completion_pct < 80:
                    continue
                if completion_filter.upper() == 'INCOMPLETE' and s.completion_pct >= 80:
                    continue

            total_matches += 1
            if s.is_placed:
                placed_matches += 1
            if (s.cgpa or 0) >= DEFAULT_INSTITUTION_BENCHMARK_CGPA:
                eligible_matches += 1
            student_list.append(s)

        paginator = Paginator(student_list, 15)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

    # Scoped counts for sidebar badge
    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/student_directory.html', {
        'institution': institution,
        'page_obj': page_obj,
        'branches': StudentProfile.Branch.choices,
        'degrees': StudentProfile.Degree.choices,
        'search_text': search_query,
        'branch_query': branch_filter,
        'grad_year': grad_year_filter,
        'placement_status': placement_filter,
        'completion_min': completion_filter,
        'eligibility_filter': eligibility_filter,
        'min_cgpa': min_cgpa_filter,
        'skill_query': skill_filter,
        'sort_by': sort_by,
        'total_count': total_matches,
        'placed_count': placed_matches,
        'eligible_count': eligible_matches,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
        'benchmark_cgpa': DEFAULT_INSTITUTION_BENCHMARK_CGPA,
        'is_placement_officer': is_placement_officer(user),
    })


@login_required
def institution_student_detail(request, pk):
    """
    Detailed institutional view of an enrolled student.
    Enforces strict object-level multi-tenant isolation:
    A placement officer or faculty can only view students enrolled at their own institution.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    # Strict object-level multi-tenant isolation check
    if user.is_superuser:
        student = get_object_or_404(StudentProfile.objects.select_related('user', 'institution'), pk=pk)
    else:
        student = get_object_or_404(StudentProfile.objects.select_related('user', 'institution'), pk=pk, institution=institution)

    completion_data = calculate_student_profile_completion(student)
    skills = student.skills.select_related('skill').all()
    assessments = student.assessment_attempts.select_related('assessment__skill').order_by('-completed_at')
    credentials = student.credentials.select_related('institution').order_by('-issue_date')
    projects = student.projects.all()
    applications = student.applications.select_related('opportunity__company', 'opportunity__recruiter').order_by('-applied_at')

    # Placement officers can download verified resumes; general faculty cannot
    can_download_resume = is_placement_officer(user)

    # Scoped counts for sidebar badge
    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/institution_student_detail.html', {
        'institution': institution,
        'student': student,
        'completion_data': completion_data,
        'student_skills': skills,
        'assessments': assessments,
        'credentials': credentials,
        'projects': projects,
        'applications': applications,
        'has_resume': bool(student.resume_file),
        'can_download_resume': can_download_resume,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
        'benchmark_cgpa': DEFAULT_INSTITUTION_BENCHMARK_CGPA,
    })


@login_required
def placement_drives(request):
    """
    Placement Drives and Campus Recruitment Opportunities Overview.
    Distinguishes Active Campus Recruitment Drives (opportunities with actual campus applications)
    from General Platform Opportunities (open recruiter postings across the platform).
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()
    drive_filter = request.GET.get('drive_type', '').strip().lower()
    today = timezone.now().date()

    opportunities = Opportunity.objects.all().select_related(
        'company', 'recruiter__user'
    ).prefetch_related('required_skills__skill', 'applications__student__institution')

    if search_query:
        opportunities = opportunities.filter(
            Q(title__icontains=search_query) |
            Q(company__name__icontains=search_query) |
            Q(location__icontains=search_query)
        ).distinct()

    if status_filter == 'ACTIVE':
        opportunities = opportunities.filter(is_active=True, deadline__gte=today)
    elif status_filter == 'CLOSED':
        opportunities = opportunities.filter(is_active=False, deadline__gte=today)
    elif status_filter == 'EXPIRED':
        opportunities = opportunities.filter(deadline__lt=today)

    opportunities = opportunities.order_by('-created_at')

    drives_list = []
    total_apps_count = 0
    total_hires_count = 0
    campus_engaged_count = 0

    for opp in opportunities:
        app_qs = opp.applications.all()
        if institution:
            app_qs = app_qs.filter(student__institution=institution)
        app_count = app_qs.count()
        shortlist_count = app_qs.filter(status=Application.Status.SHORTLISTED).count()
        placed_count = app_qs.filter(status=Application.Status.ACCEPTED).count()

        is_campus_engaged = (app_count > 0)
        if is_campus_engaged:
            campus_engaged_count += 1
            total_apps_count += app_count
            total_hires_count += placed_count

        # Filter by drive type if requested
        if drive_filter == 'campus' and not is_campus_engaged:
            continue
        elif drive_filter == 'open' and is_campus_engaged:
            continue

        drives_list.append({
            'opportunity': opp,
            'applicants_count': app_count,
            'shortlisted_count': shortlist_count,
            'placed_count': placed_count,
            'is_campus_engaged': is_campus_engaged,
        })

    paginator = Paginator(drives_list, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Scoped counts for sidebar badge
    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/placement_drives.html', {
        'institution': institution,
        'drives': drives_list,
        'page_obj': page_obj,
        'total_drives': len(drives_list),
        'campus_engaged_count': campus_engaged_count,
        'total_applications_in_drives': total_apps_count,
        'total_hires_in_drives': total_hires_count,
        'selected_status': status_filter,
        'drive_filter': drive_filter,
        'search_query': search_query,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
        'is_placement_officer': is_placement_officer(user),
    })


@login_required
def placement_applications(request):
    """
    Comprehensive Campus Placement Applications tracker for enrolled students.
    Restricted strictly to authorized Placement Officers (Faculty cannot access candidate tracking).
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    # Role restriction: application tracking is reserved for placement officers
    if not is_placement_officer(user):
        return HttpResponseForbidden("Access Denied: Candidate application pipeline tracking is restricted to authorized Placement Directorate officers.")

    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()
    opportunity_filter = request.GET.get('opportunity', '').strip()

    applications = Application.objects.all().select_related(
        'student__user', 'student__institution', 'opportunity__company', 'opportunity__recruiter'
    ).prefetch_related('student__skills__skill')

    if institution:
        applications = applications.filter(student__institution=institution)

    if status_filter and status_filter in dict(Application.Status.choices):
        applications = applications.filter(status=status_filter)

    if opportunity_filter:
        applications = applications.filter(opportunity_id=opportunity_filter)

    if search_query:
        applications = applications.filter(
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query) |
            Q(student__roll_number__icontains=search_query) |
            Q(opportunity__title__icontains=search_query) |
            Q(opportunity__company__name__icontains=search_query)
        ).distinct()

    applications = applications.order_by('-applied_at')

    # Stage counts for tabs (scoped to institution)
    base_apps = Application.objects.filter(student__institution=institution) if institution else Application.objects.all()
    total_count = base_apps.count()
    applied_count = base_apps.filter(status=Application.Status.APPLIED).count()
    under_review_count = base_apps.filter(status=Application.Status.UNDER_REVIEW).count()
    shortlisted_count = base_apps.filter(status=Application.Status.SHORTLISTED).count()
    interview_count = base_apps.filter(status=Application.Status.INTERVIEW).count()
    accepted_count = base_apps.filter(status=Application.Status.ACCEPTED).count()
    rejected_count = base_apps.filter(status=Application.Status.REJECTED).count()

    paginator = Paginator(applications, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Scoped opportunities for filter dropdown
    opportunities = Opportunity.objects.filter(
        applications__student__institution=institution
    ).distinct().order_by('title') if institution else Opportunity.objects.all().order_by('title')[:30]

    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/placement_applications.html', {
        'institution': institution,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': search_query,
        'opportunity_filter': opportunity_filter,
        'opportunities': opportunities,
        'total_count': total_count,
        'applied_count': applied_count,
        'under_review_count': under_review_count,
        'shortlisted_count': shortlisted_count,
        'interview_count': interview_count,
        'accepted_count': accepted_count,
        'rejected_count': rejected_count,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
    })


@login_required
def company_coordination(request):
    """
    Corporate Partnerships & Company Coordination Workspace.
    Displays companies that have recruited from this institution or engaged in collaborations.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    search_query = request.GET.get('q', '').strip()

    companies_qs = Company.objects.all()

    if institution:
        # Partner companies: strictly companies with actual applications from students of this institution
        # OR faculty collaboration applications with this institution
        companies_qs = companies_qs.filter(
            Q(opportunities__applications__student__institution=institution) |
            Q(collaborations__applications__faculty__institution=institution)
        ).distinct().annotate(
            inst_applications_count=Count('opportunities__applications', filter=Q(opportunities__applications__student__institution=institution), distinct=True),
            inst_hires_count=Count('opportunities__applications', filter=Q(opportunities__applications__student__institution=institution, opportunities__applications__status=Application.Status.ACCEPTED), distinct=True)
        )

    if search_query:
        companies_qs = companies_qs.filter(
            Q(name__icontains=search_query) |
            Q(industry__icontains=search_query) |
            Q(location__icontains=search_query)
        ).distinct()

    companies_qs = companies_qs.order_by('-inst_applications_count')

    # Faculty collaborations for this institution
    collaborations = CollaborationOpportunity.objects.filter(is_active=True).select_related('company')[:6]
    faculty_collaborations = []
    if institution:
        faculty_collaborations = FacultyCollaborationApplication.objects.filter(
            faculty__institution=institution
        ).select_related('opportunity__company', 'faculty__user').order_by('-applied_at')[:8]

    # Scoped counts for sidebar badge
    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/company_coordination.html', {
        'institution': institution,
        'companies': companies_qs,
        'collaborations': collaborations,
        'faculty_collaborations': faculty_collaborations,
        'search_query': search_query,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
        'is_placement_officer': is_placement_officer(user),
    })


@login_required
def institution_skills(request):
    """
    Institutional Skills & Competency Inventory.
    Aggregates student competencies, verified standards, and skill distributions across departments.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    skills_inventory = StudentSkill.objects.all()
    if institution:
        skills_inventory = skills_inventory.filter(student__institution=institution)

    skills_summary = (
        skills_inventory.values('skill__id', 'skill__name', 'skill__category')
        .annotate(
            student_count=Count('student', distinct=True),
            avg_proficiency=Avg('proficiency_level'),
            verified_count=Count('student', filter=Q(verified_by_institution=True), distinct=True)
        )
        .order_by('-student_count')
    )

    total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
    pending_verifications_count = Credential.objects.filter(
        student__institution=institution, status=Credential.Status.PENDING
    ).count() if institution else 0

    return render(request, 'analytics/institution_skills.html', {
        'institution': institution,
        'skills_summary': skills_summary,
        'total_students_count': total_students_count,
        'pending_verifications_count': pending_verifications_count,
        'is_placement_officer': is_placement_officer(user),
    })


@login_required
def export_placement_csv(request):
    """
    Exports placement and student tracking data to CSV format.
    Enforces strict multi-tenant scoping, placement officer authorization,
    and formula injection sanitization.
    """
    user = request.user
    institution = get_user_institution(user)

    if not institution and not user.is_superuser:
        return HttpResponseForbidden("Institutional credentials required.")

    # Role restriction: faculty members are restricted from exporting student placement data
    if not is_placement_officer(user):
        return HttpResponseForbidden("Access Denied: Placement roster exports are strictly reserved for verified Placement Officers.")

    # Safe filename sanitization
    raw_code = str(institution.code if institution else 'global')
    safe_code = re.sub(r'[^a-zA-Z0-9_\-]', '_', raw_code) or 'roster'

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="aic_placement_{safe_code}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Student Name', 'Roll Number', 'Branch', 'Degree', 'Current Year', 'CGPA',
        'Graduation Year', 'Placement Status', 'Applications Count', 'Verified Credentials Count'
    ])

    # Single-query optimization: annotate application and credential counts to prevent N+1 queries during export
    students = (
        StudentProfile.objects.all()
        .select_related('user', 'institution')
        .annotate(
            app_count=Count('applications', distinct=True),
            verified_cred_count=Count('credentials', filter=Q(credentials__status=Credential.Status.VERIFIED), distinct=True)
        )
    )
    if institution:
        students = students.filter(institution=institution)

    for s in students:
        writer.writerow([
            sanitize_csv_cell(s.full_name),
            sanitize_csv_cell(s.roll_number),
            sanitize_csv_cell(s.branch),
            sanitize_csv_cell(s.degree),
            sanitize_csv_cell(s.current_year),
            sanitize_csv_cell(s.cgpa),
            sanitize_csv_cell(s.graduation_year),
            sanitize_csv_cell('Placed' if s.is_placed else 'Seeking Placement'),
            sanitize_csv_cell(s.app_count),
            sanitize_csv_cell(s.verified_cred_count),
        ])

    return response
