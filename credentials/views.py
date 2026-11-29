from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, Http404
from django.utils import timezone
from .models import Credential
from .forms import CredentialSubmissionForm
from accounts.models import StudentProfile, Institution, FacultyProfile, InstitutionProfile

@login_required
def submit_credential(request):
    """Student submits an external certificate for institutional verification."""
    if not request.user.is_student:
        messages.error(request, "Only students can submit credentials for verification.")
        return redirect('core:home')

    student = get_object_or_404(StudentProfile, user=request.user)

    if request.method == 'POST':
        form = CredentialSubmissionForm(request.POST)
        if form.is_valid():
            cred = form.save(commit=False)
            cred.student = student
            cred.institution = student.institution
            cred.status = Credential.Status.PENDING
            cred.save()
            form.save_m2m()
            messages.success(request, f"Credential '{cred.title}' submitted to {student.institution.name if student.institution else 'your institution'} for verification.")
            return redirect('credentials:my_credentials')
    else:
        form = CredentialSubmissionForm()

    return render(request, 'credentials/submit_credential.html', {
        'form': form,
        'student': student,
    })


@login_required
def my_credentials(request):
    """Student views their portfolio of submitted and verified credentials."""
    if not request.user.is_student:
        return redirect('core:dashboard')

    student = get_object_or_404(StudentProfile, user=request.user)
    credentials = student.credentials.prefetch_related('skills').all()

    return render(request, 'credentials/my_credentials.html', {
        'student': student,
        'credentials': credentials,
    })


@login_required
def pending_verifications(request):
    """Institution Placement Officer or Faculty reviews student credentials."""
    user = request.user
    institution = None

    if user.is_institution:
        inst_profile = getattr(user, 'institution_profile', None)
        if inst_profile:
            institution = inst_profile.institution
    elif user.is_faculty:
        fac_profile = getattr(user, 'faculty_profile', None)
        if fac_profile:
            institution = fac_profile.institution
    elif user.is_superuser:
        institution = Institution.objects.first()

    if not institution and not user.is_superuser:
        messages.error(request, "You are not affiliated with an authorized institution.")
        return redirect('core:dashboard')

    query_filter = {'institution': institution} if institution else {}
    
    pending_list = Credential.objects.filter(
        status=Credential.Status.PENDING, **query_filter
    ).select_related('student__user', 'institution').prefetch_related('skills')

    verified_list = Credential.objects.filter(
        status=Credential.Status.VERIFIED, **query_filter
    ).select_related('student__user', 'institution')[:20]

    return render(request, 'credentials/pending_verifications.html', {
        'institution': institution,
        'pending_list': pending_list,
        'verified_list': verified_list,
    })


@login_required
def verify_credential_action(request, pk):
    """Institution approves or rejects a credential."""
    user = request.user
    if not (user.is_institution or user.is_faculty or user.is_superuser):
        return HttpResponseForbidden("Not authorized to verify credentials.")

    cred = get_object_or_404(Credential, pk=pk)

    if request.method == 'POST':
        action = request.POST.get('action') # 'approve' or 'reject'
        reason = request.POST.get('rejection_reason', '')

        if action == 'approve':
            cred.status = Credential.Status.VERIFIED
            cred.verified_by = user
            cred.verified_at = timezone.now()
            cred.rejection_reason = ""
            cred.generate_signed_token()
            cred.save()
            
            # Boost student's related skills as verified by institution
            for skill in cred.skills.all():
                from skills.models import StudentSkill
                st_skill, _ = StudentSkill.objects.get_or_create(
                    student=cred.student,
                    skill=skill,
                    defaults={'proficiency_level': 3}
                )
                st_skill.verified_by_institution = True
                st_skill.save()

            messages.success(request, f"Credential '{cred.title}' has been verified and digitally signed!")
        elif action == 'reject':
            cred.status = Credential.Status.REJECTED
            cred.verified_by = user
            cred.verified_at = timezone.now()
            cred.rejection_reason = reason
            cred.save()
            messages.warning(request, f"Credential '{cred.title}' has been rejected.")

    return redirect('credentials:pending_verifications')


def public_verify(request, token):
    """
    Publicly accessible URL to verify authenticity of a student credential
    using cryptographic signature.
    """
    credential = Credential.verify_token(token)
    
    is_valid = credential is not None
    
    return render(request, 'credentials/public_verify.html', {
        'credential': credential,
        'token': token,
        'is_valid': is_valid,
    })
