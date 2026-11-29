from django.db import models
from accounts.models import StudentProfile, User
from opportunities.models import Opportunity

class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = 'APPLIED', 'Application Submitted'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
        SHORTLISTED = 'SHORTLISTED', 'Shortlisted'
        INTERVIEW = 'INTERVIEW', 'Interview Scheduled'
        ACCEPTED = 'ACCEPTED', 'Offer Extended / Selected'
        REJECTED = 'REJECTED', 'Not Selected'

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='applications')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='applications')
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.APPLIED)
    cover_letter = models.TextField(blank=True, help_text="Why are you a good fit for this role?")
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    recruiter_notes = models.TextField(blank=True, help_text="Internal feedback, screening notes")
    interview_details = models.TextField(blank=True, help_text="Date, time, interview link or venue")
    compatibility_score = models.FloatField(default=0.0, help_text="Deterministic match percentage at application time")
    match_breakdown_cached = models.JSONField(default=dict, blank=True)

    class Meta:
        unique_together = ('student', 'opportunity')
        ordering = ['-applied_at']

    def __str__(self):
        return f"{self.student.full_name} -> {self.opportunity.title} [{self.get_status_display()}]"

    def get_status_badge_class(self):
        mapping = {
            self.Status.APPLIED: 'bg-secondary',
            self.Status.UNDER_REVIEW: 'bg-info text-dark',
            self.Status.SHORTLISTED: 'bg-primary',
            self.Status.INTERVIEW: 'bg-warning text-dark',
            self.Status.ACCEPTED: 'bg-success',
            self.Status.REJECTED: 'bg-danger',
        }
        return mapping.get(self.status, 'bg-secondary')

    # Enterprise Recruiter Application Status Transition Rules
    ALLOWED_RECRUITER_TRANSITIONS = {
        Status.APPLIED: {
            Status.APPLIED,
            Status.UNDER_REVIEW,
            Status.SHORTLISTED,
            Status.REJECTED,
        },
        Status.UNDER_REVIEW: {
            Status.UNDER_REVIEW,
            Status.SHORTLISTED,
            Status.INTERVIEW,
            Status.REJECTED,
        },
        Status.SHORTLISTED: {
            Status.SHORTLISTED,
            Status.UNDER_REVIEW,
            Status.INTERVIEW,
            Status.ACCEPTED,
            Status.REJECTED,
        },
        Status.INTERVIEW: {
            Status.INTERVIEW,
            Status.SHORTLISTED,
            Status.ACCEPTED,
            Status.REJECTED,
        },
        Status.ACCEPTED: {
            Status.ACCEPTED,  # Terminal: Cannot be moved backwards without administrative workflow
        },
        Status.REJECTED: {
            Status.REJECTED,  # Terminal: Rejected applications cannot be arbitrarily reopened
        },
    }

    def can_transition_to(self, new_status):
        """
        Validates whether this application is permitted to transition from its
        current status to new_status based on recruiter business workflow rules.
        """
        allowed = self.ALLOWED_RECRUITER_TRANSITIONS.get(self.status, set())
        return new_status in allowed



class InternshipProgressLog(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='progress_logs')
    week_number = models.IntegerField(help_text="e.g. Week 1, Week 2")
    title = models.CharField(max_length=200, help_text="Milestone or task heading")
    work_completed = models.TextField(help_text="Details of tasks completed this week")
    skills_applied = models.CharField(max_length=255, blank=True, help_text="e.g. Django, REST APIs, Git")
    challenges_and_solutions = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    mentor_feedback = models.TextField(blank=True, help_text="Feedback from industry mentor or faculty advisor")
    mentor_rating = models.IntegerField(null=True, blank=True, help_text="Performance rating (1 to 5 stars)")
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reviewed_logs')
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('application', 'week_number')
        ordering = ['week_number']

    def __str__(self):
        return f"{self.application.student.full_name} - Week {self.week_number} Log"
