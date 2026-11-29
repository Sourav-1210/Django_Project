import uuid
from django.db import models
from django.core.signing import Signer, BadSignature
from accounts.models import StudentProfile, Institution, User
from skills.models import Skill

signer = Signer(salt='sih2026.credentials.signature')

class Credential(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Institution Verification'
        VERIFIED = 'VERIFIED', 'Verified & Digitally Sealed'
        REJECTED = 'REJECTED', 'Rejected / Unverified'

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='credentials')
    institution = models.ForeignKey(Institution, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_credentials')
    title = models.CharField(max_length=200, help_text="e.g. AWS Certified Solutions Architect, NPTEL Elite Gold Python")
    issuing_organization = models.CharField(max_length=200, help_text="e.g. Amazon Web Services, IIT Kharagpur, Coursera")
    credential_id = models.CharField(max_length=100, blank=True, help_text="External Credential ID or Serial No.")
    issue_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    certificate_url = models.URLField(blank=True, help_text="Link to external credential or digital proof")
    certificate_file = models.FileField(upload_to='credentials/', null=True, blank=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name='credentials')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    verification_token = models.CharField(max_length=255, unique=True, blank=True, null=True)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='verified_student_credentials')
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    submission_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.student.full_name} ({self.get_status_display()})"

    def generate_signed_token(self):
        """Generates a cryptographic tamper-proof token using Django's signing framework."""
        payload = f"{self.id}:{self.student.id}:{self.title}:{self.issue_date.isoformat()}"
        signed = signer.sign(payload)
        self.verification_token = signed
        return signed

    @classmethod
    def verify_token(cls, token):
        """Verifies a signed token and returns the corresponding Credential if valid."""
        try:
            unsign_value = signer.unsign(token)
            cred_id = unsign_value.split(':')[0]
            return cls.objects.filter(id=cred_id, verification_token=token, status=cls.Status.VERIFIED).first()
        except (BadSignature, IndexError, ValueError):
            return None

    @property
    def is_verified(self):
        return self.status == self.Status.VERIFIED

    def get_status_badge_class(self):
        mapping = {
            self.Status.PENDING: 'bg-warning text-dark',
            self.Status.VERIFIED: 'bg-success',
            self.Status.REJECTED: 'bg-danger',
        }
        return mapping.get(self.status, 'bg-secondary')
