import os
import re
import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, Http404, FileResponse
from django.utils import timezone
from django.db.models import Count, Q
from django.core.paginator import Paginator
from .models import User, StudentProfile, RecruiterProfile, FacultyProfile, InstitutionProfile, StudentProject
from .forms import (
    StudentRegistrationForm, RecruiterRegistrationForm,
    FacultyRegistrationForm, InstitutionRegistrationForm,
    StudentProfileUpdateForm, StudentProjectForm,
    RecruiterCompanyProfileForm, InstitutionProfileForm
)
from .services import calculate_student_profile_completion

logger = logging.getLogger(__name__)
from skills.models import StudentSkill, AssessmentAttempt, Skill
from skills.matching import SkillMatchingEngine
from opportunities.models import Opportunity, OpportunityBookmark
from applications.models import Application, InternshipProgressLog
from credentials.models import Credential
from collaborations.models import CollaborationOpportunity

def register_select(request):
    """Visual selector for user role during registration."""
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    return render(request, 'accounts/register_select.html')


def register_student(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome to the portal, {user.first_name}! Your student profile has been created.")
            return redirect('accounts:student_dashboard')
    else:
        form = StudentRegistrationForm()
    return render(request, 'accounts/register_form.html', {'form': form, 'role_title': 'Student / Learner'})


def register_recruiter(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    if request.method == 'POST':
        form = RecruiterRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.first_name}! Your industry recruiter account is active.")
            return redirect('accounts:recruiter_dashboard')
    else:
        form = RecruiterRegistrationForm()
    return render(request, 'accounts/register_form.html', {'form': form, 'role_title': 'Industry / Recruiter'})


def register_faculty(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    if request.method == 'POST':
        form = FacultyRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome Prof. {user.last_name or user.username}! Your faculty profile is ready.")
            return redirect('accounts:faculty_dashboard')
    else:
        form = FacultyRegistrationForm()
    return render(request, 'accounts/register_form.html', {'form': form, 'role_title': 'Faculty Member'})


def register_institution(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    if request.method == 'POST':
        form = InstitutionRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome! Institutional Placement portal created successfully.")
            return redirect('analytics:institution_dashboard')
    else:
        form = InstitutionRegistrationForm()
    return render(request, 'accounts/register_form.html', {'form': form, 'role_title': 'Institution / Placement Cell'})


def user_login(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return redirect('core:dashboard')
        else:
            messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {'form': form})


def user_logout(request):
    logout(request)
    messages.info(request, "You have been logged out safely.")
    return redirect('core:home')


@login_required
def student_dashboard(request):
    if not request.user.is_student:
        return redirect('core:dashboard')
    
    student = get_object_or_404(StudentProfile, user=request.user)
    
    # Matching engine: top ranked opportunities
    ranked_opportunities = SkillMatchingEngine.get_ranked_opportunities_for_student(student)[:6]
    
    # Recent applications (limit 5 for clean dashboard table)
    applications = student.applications.select_related('opportunity__company').order_by('-applied_at')[:5]
    
    # Assessment history
    attempts = student.assessment_attempts.select_related('assessment__skill').order_by('-completed_at')[:4]
    
    # Student's mapped skills
    student_skills = student.skills.select_related('skill').all()
    
    # Available skills for self-reporting (exclude already mapped skills)
    mapped_skill_ids = student_skills.values_list('skill_id', flat=True)
    available_skills = Skill.objects.exclude(id__in=mapped_skill_ids).order_by('name')
    
    # Credential breakdown
    verified_creds = student.credentials.filter(status=Credential.Status.VERIFIED)
    pending_creds = student.credentials.filter(status=Credential.Status.PENDING)
    rejected_creds = student.credentials.filter(status=Credential.Status.REJECTED)
    recent_credentials = student.credentials.select_related('institution').order_by('-created_at')[:4]
    
    # Key platform metrics
    total_applied = student.applications.count()
    total_shortlisted = student.applications.filter(
        status__in=[Application.Status.SHORTLISTED, Application.Status.INTERVIEW, Application.Status.ACCEPTED]
    ).count()
    active_opportunities_count = Opportunity.objects.filter(is_active=True).count()
    
    # Deterministic Profile Completeness Calculation via Reusable Service
    completion_data = calculate_student_profile_completion(student)
    profile_completion_pct = completion_data['score']
    actionable_profile_tips = completion_data['actionable_tips']

    context = {
        'student': student,
        'ranked_opportunities': ranked_opportunities,
        'applications': applications,
        'attempts': attempts,
        'student_skills': student_skills,
        'available_skills': available_skills,
        'recent_credentials': recent_credentials,
        'verified_creds_count': verified_creds.count(),
        'pending_creds_count': pending_creds.count(),
        'rejected_creds_count': rejected_creds.count(),
        'total_applied': total_applied,
        'total_shortlisted': total_shortlisted,
        'active_opportunities_count': active_opportunities_count,
        'profile_completion_pct': profile_completion_pct,
        'actionable_profile_tips': actionable_profile_tips,
    }
    return render(request, 'accounts/student_dashboard.html', context)


@login_required
def recruiter_dashboard(request):
    if not request.user.is_recruiter:
        return redirect('core:dashboard')
    
    recruiter = get_object_or_404(
        RecruiterProfile.objects.select_related('company', 'user'),
        user=request.user
    )
    today = timezone.now().date()
    
    # Postings queryset with annotated applicant count
    opportunities = recruiter.opportunities.all().select_related('company').prefetch_related(
        'required_skills__skill'
    ).annotate(
        applicant_count=Count('applications')
    ).order_by('-created_at')
    
    # All applications for recruiter's opportunities
    all_applications = Application.objects.filter(
        opportunity__recruiter=recruiter
    ).select_related(
        'student__user', 'student__institution', 'opportunity'
    ).order_by('-applied_at')
    
    recent_applicants = all_applications[:8]
    
    # Precise database-driven metrics scoped to authenticated recruiter
    # Mutually exclusive and exhaustive opportunity lifecycle categories:
    # 1. Expired: application deadline has passed
    # 2. Closed: explicitly closed by recruiter, deadline has not passed
    # 3. Active: published, enabled, and deadline has not passed
    total_postings = opportunities.count()
    expired_postings = opportunities.filter(deadline__lt=today).count()
    closed_postings = opportunities.filter(is_active=False, deadline__gte=today).count()
    active_postings = opportunities.filter(is_active=True, deadline__gte=today).count()
    
    total_applicants = all_applications.count()
    pending_review = all_applications.filter(
        status__in=[Application.Status.APPLIED, Application.Status.UNDER_REVIEW]
    ).count()
    shortlisted_count = all_applications.filter(status=Application.Status.SHORTLISTED).count()
    interview_count = all_applications.filter(status=Application.Status.INTERVIEW).count()
    accepted_count = all_applications.filter(status=Application.Status.ACCEPTED).count()
    
    context = {
        'recruiter': recruiter,
        'opportunities': opportunities,
        'recent_applicants': recent_applicants,
        'total_postings': total_postings,
        'active_postings': active_postings,
        'closed_postings': closed_postings,
        'expired_postings': expired_postings,
        'total_applicants': total_applicants,
        'pending_review': pending_review,
        'shortlisted_count': shortlisted_count,
        'interview_count': interview_count,
        'accepted_count': accepted_count,
        'active_postings_count': active_postings,
        'total_applicants_count': total_applicants,
    }
    return render(request, 'accounts/recruiter_dashboard.html', context)


@login_required
def candidate_discovery(request):
    """
    Talent Discovery Workspace for recruiters.
    Allows recruiters to search across verified students by skills, degree, branch,
    graduation year, and minimum CGPA.
    
    Strictly protects candidate privacy:
    - Only students whose portfolio is public are visible in discovery.
    - Private contact details (phone, email) are NEVER exposed in discovery.
    - Resume downloads are NEVER exposed in discovery unless the candidate has an
      active application with THIS recruiter.
    - Respects student visibility preferences (academic scores, external links).
    """
    if not request.user.is_recruiter:
        messages.warning(request, "Candidate Discovery is restricted to verified industry recruiters.")
        return redirect('core:dashboard')

    recruiter = get_object_or_404(
        RecruiterProfile.objects.select_related('company', 'user'),
        user=request.user
    )

    # Find student IDs who have applied to this recruiter's opportunities
    applied_student_ids = set(
        Application.objects.filter(opportunity__recruiter=recruiter).values_list('student_id', flat=True)
    )

    skill_query = request.GET.get('skill', '').strip()
    degree_query = request.GET.get('degree', '').strip()
    branch_query = request.GET.get('branch', '').strip()
    grad_year = request.GET.get('graduation_year', '').strip()
    min_cgpa = request.GET.get('min_cgpa', '').strip()
    search_text = request.GET.get('q', '').strip()

    # Privacy Protection: Only show students who consented to public discovery
    students_qs = StudentProfile.objects.filter(
        is_portfolio_public=True
    ).select_related(
        'user', 'institution'
    ).prefetch_related(
        'skills__skill', 'credentials'
    )

    if skill_query:
        students_qs = students_qs.filter(skills__skill__name__icontains=skill_query)

    if degree_query:
        students_qs = students_qs.filter(degree=degree_query)

    if branch_query:
        students_qs = students_qs.filter(branch=branch_query)

    if grad_year:
        try:
            students_qs = students_qs.filter(graduation_year=int(grad_year))
        except ValueError:
            pass

    if min_cgpa:
        try:
            cgpa_val = float(min_cgpa)
            # Privacy Protection: Exclude students who hide academic scores from CGPA filtering
            # to prevent deducing hidden scores through iterative search probing or count inference.
            students_qs = students_qs.filter(show_academic_scores=True, cgpa__gte=cgpa_val)
        except ValueError:
            pass

    if search_text:
        students_qs = students_qs.filter(
            Q(user__first_name__icontains=search_text) |
            Q(user__last_name__icontains=search_text) |
            Q(user__username__icontains=search_text) |
            Q(resume_headline__icontains=search_text) |
            Q(bio__icontains=search_text) |
            Q(skills__skill__name__icontains=search_text)
        ).distinct()

    # Privacy Protection: Order by platform activity rather than CGPA to prevent
    # deducing hidden academic scores through relative ranking in candidate listings.
    students_qs = students_qs.order_by('-updated_at', '-id')

    paginator = Paginator(students_qs, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    all_skills = Skill.objects.all().order_by('name')[:35]
    
    today = timezone.now().date()
    active_postings_count = recruiter.opportunities.filter(is_active=True, deadline__gte=today).count()
    total_applicants_count = Application.objects.filter(opportunity__recruiter=recruiter).count()

    context = {
        'recruiter': recruiter,
        'page_obj': page_obj,
        'applied_student_ids': applied_student_ids,
        'all_skills': all_skills,
        'skill_query': skill_query,
        'degree_query': degree_query,
        'branch_query': branch_query,
        'grad_year': grad_year,
        'min_cgpa': min_cgpa,
        'search_text': search_text,
        'degrees': StudentProfile.Degree.choices,
        'branches': StudentProfile.Branch.choices,
        'active_postings_count': active_postings_count,
        'total_applicants_count': total_applicants_count,
    }
    return render(request, 'accounts/candidate_discovery.html', context)


@login_required
def faculty_dashboard(request):
    if not request.user.is_faculty:
        return redirect('core:dashboard')
    
    faculty = get_object_or_404(FacultyProfile, user=request.user)
    collaborations = CollaborationOpportunity.objects.filter(is_active=True).select_related('company')[:6]
    my_applications = faculty.collaboration_applications.select_related('opportunity')
    
    # Student internship logs to review from same institution
    institution_logs = []
    if faculty.institution:
        institution_logs = InternshipProgressLog.objects.filter(
            application__student__institution=faculty.institution,
            mentor_feedback=""
        ).select_related('application__student__user', 'application__opportunity')[:5]

    context = {
        'faculty': faculty,
        'collaborations': collaborations,
        'my_applications': my_applications,
        'pending_logs': institution_logs,
    }
    return render(request, 'accounts/faculty_dashboard.html', context)


@login_required
def profile_edit(request):
    user = request.user
    if user.is_student:
        student = get_object_or_404(StudentProfile, user=user)
        if request.method == 'POST':
            form = StudentProfileUpdateForm(request.POST, request.FILES, instance=student)
            if form.is_valid():
                form.save()
                messages.success(request, "Your student career profile and resume details have been saved.")
                return redirect('accounts:profile_edit')
            else:
                messages.error(request, "Please correct the errors in the profile form below.")
        else:
            form = StudentProfileUpdateForm(instance=student)
            
        projects = student.projects.all()
        project_form = StudentProjectForm()
        student_skills = student.skills.select_related('skill').all()
        verified_credentials = student.credentials.filter(status=Credential.Status.VERIFIED).select_related('institution')
        completion_data = calculate_student_profile_completion(student)
        
        return render(request, 'accounts/profile_edit_student.html', {
            'form': form, 
            'student': student,
            'projects': projects,
            'project_form': project_form,
            'student_skills': student_skills,
            'verified_credentials': verified_credentials,
            'completion_data': completion_data,
        })
    elif user.is_recruiter:
        recruiter = get_object_or_404(
            RecruiterProfile.objects.select_related('company', 'user'),
            user=user
        )
        if request.method == 'POST':
            form = RecruiterCompanyProfileForm(request.POST, instance=recruiter)
            if form.is_valid():
                form.save()
                messages.success(request, "Organization and recruiter profile details updated successfully.")
                return redirect('accounts:profile_edit')
            else:
                messages.error(request, "Please resolve the errors in the organization profile form below.")
        else:
            form = RecruiterCompanyProfileForm(instance=recruiter)

        today = timezone.now().date()
        active_postings_count = recruiter.opportunities.filter(is_active=True, deadline__gte=today).count()
        total_applicants_count = Application.objects.filter(opportunity__recruiter=recruiter).count()

        return render(request, 'accounts/profile_edit_recruiter.html', {
            'form': form,
            'recruiter': recruiter,
            'company': recruiter.company,
            'active_postings_count': active_postings_count,
            'total_applicants_count': total_applicants_count,
        })
    elif user.is_institution:
        inst_profile = get_object_or_404(
            InstitutionProfile.objects.select_related('institution', 'user'),
            user=user
        )
        institution = inst_profile.institution
        if request.method == 'POST':
            form = InstitutionProfileForm(request.POST, instance=inst_profile)
            if form.is_valid():
                form.save()
                messages.success(request, "Institutional profile and placement cell configuration updated successfully.")
                return redirect('accounts:profile_edit')
            else:
                messages.error(request, "Please resolve the errors in the institutional profile form below.")
        else:
            form = InstitutionProfileForm(instance=inst_profile)

        # Scoped metrics for sidebar badges
        total_students_count = StudentProfile.objects.filter(institution=institution).count() if institution else 0
        pending_verifications_count = Credential.objects.filter(
            student__institution=institution, status=Credential.Status.PENDING
        ).count() if institution else 0

        return render(request, 'accounts/profile_edit_institution.html', {
            'form': form,
            'institution': institution,
            'inst_profile': inst_profile,
            'total_students_count': total_students_count,
            'pending_verifications_count': pending_verifications_count,
        })
    elif user.is_faculty:
        faculty = get_object_or_404(FacultyProfile, user=user)
        if request.method == 'POST':
            faculty.department = request.POST.get('department', faculty.department)
            faculty.designation = request.POST.get('designation', faculty.designation)
            faculty.specialization = request.POST.get('specialization', faculty.specialization)
            faculty.research_areas = request.POST.get('research_areas', faculty.research_areas)
            faculty.save()
            messages.success(request, "Faculty profile updated.")
            return redirect('accounts:faculty_dashboard')
        return render(request, 'accounts/profile_edit_faculty.html', {'faculty': faculty})
    return redirect('core:dashboard')


@login_required
def serve_student_resume(request, username=None):
    """
    Secure document delivery for student placement resumes.
    Enforces strict role-based access control (RBAC), attachment headers,
    safe download filenames, and no-sniff security headers.
    """
    if username is None or username == request.user.username:
        if not request.user.is_student:
            raise Http404("Resume not found.")
        target_student = get_object_or_404(StudentProfile, user=request.user)
    else:
        target_user = get_object_or_404(User, username=username, role=User.Role.STUDENT)
        target_student = get_object_or_404(StudentProfile, user=target_user)
        
        # Access control checks
        if request.user.is_superuser:
            pass  # Allowed
        elif request.user.is_recruiter:
            recruiter = getattr(request.user, 'recruiter_profile', None)
            if not recruiter:
                return HttpResponseForbidden("Recruiter profile not found.")
            # Check if student has applied to any opportunity posted by THIS recruiter
            has_applied = Application.objects.filter(
                student=target_student,
                opportunity__recruiter=recruiter
            ).exists()
            if not has_applied:
                return HttpResponseForbidden("Access Denied: Candidate has not applied to your active recruitment opportunities.")
        elif request.user.is_institution:
            inst_profile = getattr(request.user, 'institution_profile', None)
            if not (inst_profile and inst_profile.institution and inst_profile.institution == target_student.institution):
                return HttpResponseForbidden("Access Denied: You may only access resumes of students enrolled at your institution.")
        elif request.user.is_faculty:
            # Faculty are restricted from arbitrary student resume downloads (reserved for placement officers)
            return HttpResponseForbidden("Access Denied: Student resume downloads are restricted to authorized placement officers and verified recruiters.")
        else:
            return HttpResponseForbidden("Access Denied: Cross-student resume access is strictly prohibited.")
            
    if not (target_student.has_resume and target_student.resume_file):
        raise Http404("Resume document has not been uploaded or is currently unavailable.")

    # Storage-level verification
    storage = target_student.resume_file.storage
    file_name = target_student.resume_file.name
    if not storage.exists(file_name):
        raise Http404("Resume file is missing from private storage.")

    try:
        file_handle = storage.open(file_name, 'rb')
    except Exception as ex:
        logger.error("Failed to read private resume file %s: %s", file_name, ex)
        raise Http404("Unable to retrieve resume file.")

    ext = os.path.splitext(file_name)[1].lower()
    content_type = 'application/pdf' if ext == '.pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    
    # Safe download filename: sanitize to strictly alphanumeric and underscores
    clean_stem = re.sub(r'[^a-zA-Z0-9_\-]', '_', target_student.full_name.strip())
    clean_stem = clean_stem or "Student"
    download_filename = f"{clean_stem}_Resume{ext}"
    
    response = FileResponse(file_handle, content_type=content_type, as_attachment=True, filename=download_filename)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-cache, no-store, must-revalidate'
    response['Pragma'] = 'no-cache'
    return response


@login_required
def delete_student_resume(request):
    """Allows authenticated student to remove their uploaded resume file."""
    if not request.user.is_student:
        return HttpResponseForbidden()
    if request.method == 'POST':
        student = get_object_or_404(StudentProfile, user=request.user)
        if student.has_resume:
            file_name = student.resume_file.name
            try:
                if student.resume_file.storage.exists(file_name):
                    student.resume_file.storage.delete(file_name)
            except Exception as ex:
                logger.warning("Failed to delete resume file %s: %s", file_name, ex)
            student.resume_file = None
            student.resume_updated_at = None
            student.save(update_fields=['resume_file', 'resume_updated_at'])
            messages.success(request, "Resume document removed successfully.")
        else:
            messages.info(request, "No resume file was attached to your profile.")
    return redirect('accounts:profile_edit')


@login_required
def add_student_project(request):
    if not request.user.is_student:
        return HttpResponseForbidden()
    student = get_object_or_404(StudentProfile, user=request.user)
    if request.method == 'POST':
        form = StudentProjectForm(request.POST)
        if form.is_valid():
            project = form.save(commit=False)
            project.student = student
            project.save()
            messages.success(request, "Project added to your portfolio!")
    return redirect('accounts:profile_edit')


@login_required
def delete_student_project(request, pk):
    if not request.user.is_student:
        return HttpResponseForbidden()
    project = get_object_or_404(StudentProject, pk=pk, student__user=request.user)
    project.delete()
    messages.success(request, "Project removed.")
    return redirect('accounts:profile_edit')


def public_portfolio(request, username):
    """Publicly shareable digital portfolio with student-controlled privacy settings."""
    target_user = get_object_or_404(User, username=username, role=User.Role.STUDENT)
    student = get_object_or_404(StudentProfile, user=target_user)
    
    is_owner = request.user.is_authenticated and (request.user == target_user)
    
    # Consent & visibility check: if private and visitor is not the profile owner
    if not student.is_portfolio_public and not is_owner:
        return render(request, 'accounts/public_portfolio_private.html', {
            'student_name': target_user.get_full_name() or target_user.username,
        }, status=403)
    
    student_skills = student.skills.select_related('skill').all()
    projects = student.projects.all()
    verified_credentials = student.credentials.filter(status=Credential.Status.VERIFIED).select_related('institution')
    
    context = {
        'student': student,
        'student_skills': student_skills,
        'projects': projects,
        'verified_credentials': verified_credentials,
        'is_private_preview': (not student.is_portfolio_public and is_owner),
    }
    return render(request, 'accounts/public_portfolio.html', context)
