from django.db import models
from accounts.models import User, Company, FacultyProfile

class CollaborationOpportunity(models.Model):
    class CollabType(models.TextChoices):
        FDP = 'FDP', 'Faculty Development Program (FDP)'
        FACULTY_INTERNSHIP = 'FACULTY_INTERNSHIP', 'Faculty Industry Immersion / Internship'
        RESEARCH = 'RESEARCH', 'Joint Industry–Academia R&D Project'
        CONSULTANCY = 'CONSULTANCY', 'Corporate Consultancy Engagement'
        WORKSHOP = 'WORKSHOP', 'Specialized Technology Workshop'

    title = models.CharField(max_length=255)
    posted_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posted_collaborations')
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True, related_name='collaborations')
    collaboration_type = models.CharField(max_length=30, choices=CollabType.choices, default=CollabType.RESEARCH)
    target_departments = models.CharField(max_length=255, default="Computer Science, IT, Electronics, AI & ML")
    duration = models.CharField(max_length=100, default="3 Months")
    funding_or_grant = models.CharField(max_length=150, blank=True, help_text="e.g. ₹2,00,000 Grant / Honorarium / Fully Sponsored")
    location = models.CharField(max_length=150, default="Hybrid / On-Campus & Industry Labs")
    description = models.TextField()
    expected_outcomes = models.TextField(blank=True, help_text="Patents, research papers, curriculum updates, pilot deployment")
    eligibility = models.TextField(blank=True, help_text="Faculty rank, PhD requirements, research background")
    deadline = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Collaboration Opportunities'
        ordering = ['-created_at']

    def __str__(self):
        comp = self.company.name if self.company else "Industry Forum"
        return f"{self.title} ({comp})"

    def get_type_badge_class(self):
        mapping = {
            self.CollabType.FDP: 'bg-primary',
            self.CollabType.FACULTY_INTERNSHIP: 'bg-teal text-white',
            self.CollabType.RESEARCH: 'bg-indigo text-white',
            self.CollabType.CONSULTANCY: 'bg-success',
            self.CollabType.WORKSHOP: 'bg-warning text-dark',
        }
        return mapping.get(self.collaboration_type, 'bg-secondary')


class FacultyCollaborationApplication(models.Model):
    class Status(models.TextChoices):
        APPLIED = 'APPLIED', 'Application Submitted'
        REVIEWING = 'REVIEWING', 'Under Review'
        APPROVED = 'APPROVED', 'Accepted / Partnered'
        REJECTED = 'REJECTED', 'Declined'

    faculty = models.ForeignKey(FacultyProfile, on_delete=models.CASCADE, related_name='collaboration_applications')
    opportunity = models.ForeignKey(CollaborationOpportunity, on_delete=models.CASCADE, related_name='applications')
    proposal = models.TextField(help_text="Proposed approach, expertise and resource allocation")
    experience_summary = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPLIED)
    reviewer_notes = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('faculty', 'opportunity')
        ordering = ['-applied_at']

    def __str__(self):
        return f"{self.faculty.full_name} -> {self.opportunity.title}"
