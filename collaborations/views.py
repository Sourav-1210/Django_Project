from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden
from .models import CollaborationOpportunity, FacultyCollaborationApplication
from .forms import CollaborationPostForm, FacultyApplicationForm
from accounts.models import FacultyProfile, RecruiterProfile

def collaboration_list(request):
    """Browse Faculty Development Programs, industrial training, and research collaborations."""
    collab_type = request.GET.get('type')
    dept = request.GET.get('dept', '').strip()
    
    collaborations = CollaborationOpportunity.objects.filter(is_active=True).select_related('company', 'posted_by')
    
    if collab_type:
        collaborations = collaborations.filter(collaboration_type=collab_type)
    if dept:
        collaborations = collaborations.filter(target_departments__icontains=dept)

    return render(request, 'collaborations/collaboration_list.html', {
        'collaborations': collaborations,
        'types': CollaborationOpportunity.CollabType.choices,
        'selected_type': collab_type,
        'selected_dept': dept,
    })


def collaboration_detail(request, pk):
    """View details of a collaboration and allow faculty to apply."""
    collab = get_object_or_404(
        CollaborationOpportunity.objects.select_related('company', 'posted_by'),
        pk=pk
    )

    is_applied = False
    existing_app = None
    if request.user.is_authenticated and request.user.is_faculty:
        faculty = getattr(request.user, 'faculty_profile', None)
        if faculty:
            existing_app = FacultyCollaborationApplication.objects.filter(faculty=faculty, opportunity=collab).first()
            is_applied = existing_app is not None

    form = FacultyApplicationForm()

    return render(request, 'collaborations/collaboration_detail.html', {
        'collab': collab,
        'is_applied': is_applied,
        'existing_app': existing_app,
        'form': form,
    })


@login_required
def post_collaboration(request):
    """Recruiters or authorized personnel post new FDPs, research projects or consultancies."""
    if not (request.user.is_recruiter or request.user.is_institution or request.user.is_superuser):
        messages.error(request, "Only recruiters or institutional partners can post collaborations.")
        return redirect('collaborations:collaboration_list')

    company = None
    if request.user.is_recruiter:
        rec = getattr(request.user, 'recruiter_profile', None)
        if rec:
            company = rec.company

    if request.method == 'POST':
        form = CollaborationPostForm(request.POST)
        if form.is_valid():
            collab = form.save(commit=False)
            collab.posted_by = request.user
            collab.company = company
            collab.save()
            messages.success(request, f"Collaboration '{collab.title}' published successfully!")
            return redirect('collaborations:collaboration_detail', pk=collab.id)
    else:
        form = CollaborationPostForm()

    return render(request, 'collaborations/post_collaboration.html', {'form': form})


@login_required
def apply_collaboration(request, pk):
    """Faculty submits proposal for an industrial engagement."""
    if not request.user.is_faculty:
        messages.error(request, "Only faculty members can apply for academic-industry collaborations.")
        return redirect('collaborations:collaboration_detail', pk=pk)

    faculty = get_object_or_404(FacultyProfile, user=request.user)
    collab = get_object_or_404(CollaborationOpportunity, pk=pk, is_active=True)

    if request.method == 'POST':
        form = FacultyApplicationForm(request.POST)
        if form.is_valid():
            app, created = FacultyCollaborationApplication.objects.get_or_create(
                faculty=faculty,
                opportunity=collab,
                defaults={
                    'proposal': form.cleaned_data['proposal'],
                    'experience_summary': form.cleaned_data['experience_summary'],
                }
            )
            if created:
                messages.success(request, "Your proposal has been submitted to the industry coordinator.")
            else:
                messages.info(request, "You have already submitted a proposal for this collaboration.")
            return redirect('collaborations:collaboration_detail', pk=collab.id)

    return redirect('collaborations:collaboration_detail', pk=collab.id)


@login_required
def my_collaboration_applications(request):
    """Faculty tracks submitted collaborative proposals."""
    if not request.user.is_faculty:
        return redirect('core:dashboard')

    faculty = get_object_or_404(FacultyProfile, user=request.user)
    applications = faculty.collaboration_applications.select_related('opportunity__company').all()

    return render(request, 'collaborations/my_applications.html', {
        'faculty': faculty,
        'applications': applications,
    })
