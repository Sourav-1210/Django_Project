from django.db import models
from accounts.models import RecruiterProfile, Company, StudentProfile
from skills.models import Skill

class Opportunity(models.Model):
    class OpportunityType(models.TextChoices):
        INTERNSHIP = 'INTERNSHIP', 'Internship'
        APPRENTICESHIP = 'APPRENTICESHIP', 'National Apprenticeship (NATS/NAPS)'
        PROJECT = 'PROJECT', 'Industry Live / Capstone Project'
        JOB = 'JOB', 'Full-time Graduate Placement'

    class WorkMode(models.TextChoices):
        REMOTE = 'REMOTE', 'Remote / Work From Home'
        HYBRID = 'HYBRID', 'Hybrid (In-Office + Remote)'
        ONSITE = 'ONSITE', 'On-Site / Office'

    class StipendType(models.TextChoices):
        MONTHLY = 'MONTHLY', '₹ / Month'
        FIXED = 'FIXED', '₹ Lump Sum Stipend'
        LPA = 'LPA', 'Lakhs Per Annum (CTC)'

    recruiter = models.ForeignKey(RecruiterProfile, on_delete=models.CASCADE, related_name='opportunities')
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='opportunities')
    title = models.CharField(max_length=200)
    opportunity_type = models.CharField(max_length=30, choices=OpportunityType.choices, default=OpportunityType.INTERNSHIP)
    work_mode = models.CharField(max_length=20, choices=WorkMode.choices, default=WorkMode.HYBRID)
    location = models.CharField(max_length=150, help_text="e.g. Bengaluru, Hyderabad, Pune, Pan-India")
    description = models.TextField()
    responsibilities = models.TextField(blank=True)
    stipend_amount = models.DecimalField(max_digits=10, decimal_places=2, default=15000.00)
    stipend_type = models.CharField(max_length=20, choices=StipendType.choices, default=StipendType.MONTHLY)
    duration_months = models.IntegerField(default=3, help_text="Duration in months (e.g., 3, 6)")
    openings = models.IntegerField(default=2)
    eligibility_criteria = models.TextField(blank=True, help_text="Department, semester, prerequisites")
    min_cgpa = models.DecimalField(max_digits=3, decimal_places=1, default=6.5)
    allowed_degrees = models.CharField(max_length=200, default="B.Tech, B.E., M.Tech, MCA, BCA")
    allowed_batches = models.CharField(max_length=100, default="2025, 2026, 2027")
    deadline = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Opportunities'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} @ {self.company.name}"

    @property
    def is_expired(self):
        from django.utils import timezone
        return self.deadline < timezone.now().date()

    @property
    def status_label(self):
        if self.is_expired:
            return 'Expired'
        if not self.is_active:
            return 'Closed'
        return 'Active'

    @property
    def status_badge_class(self):
        if self.is_expired:
            return 'bg-danger-subtle text-danger border border-danger-subtle'
        if not self.is_active:
            return 'bg-secondary-subtle text-secondary border border-secondary-subtle'
        return 'bg-success-subtle text-success border border-success-subtle'

    @property
    def formatted_stipend(self):
        if self.stipend_type == self.StipendType.LPA:
            return f"₹{self.stipend_amount:g} LPA"
        elif self.stipend_type == self.StipendType.FIXED:
            return f"₹{self.stipend_amount:,.0f} Total"
        else:
            return f"₹{self.stipend_amount:,.0f}/mo"

    def get_badge_type_class(self):
        mapping = {
            self.OpportunityType.INTERNSHIP: 'bg-primary',
            self.OpportunityType.APPRENTICESHIP: 'bg-info text-dark',
            self.OpportunityType.PROJECT: 'bg-warning text-dark',
            self.OpportunityType.JOB: 'bg-success',
        }
        return mapping.get(self.opportunity_type, 'bg-secondary')

    def check_student_eligibility(self, student):
        """
        Evaluates opportunity-specific academic eligibility against recruiter criteria:
        - min_cgpa: Cutoff configured by recruiter
        - allowed_degrees: Comma-separated list of accepted degrees
        - allowed_batches: Comma-separated list of accepted graduation years
        Returns a tuple: (is_eligible: bool, reasons: list[str])
        """
        reasons = []
        if self.min_cgpa is not None:
            if student.cgpa is None:
                reasons.append(f"Academic CGPA required (recruiter cutoff: {self.min_cgpa})")
            elif student.cgpa < self.min_cgpa:
                reasons.append(f"CGPA {student.cgpa} below recruiter requirement of {self.min_cgpa}")

        if self.allowed_degrees and student.degree:
            allowed = [d.strip().lower() for d in self.allowed_degrees.split(',') if d.strip()]
            if allowed and not any(d in student.degree.lower() for d in allowed):
                reasons.append(f"Degree '{student.get_degree_display()}' not in accepted degrees ({self.allowed_degrees})")

        if self.allowed_batches and student.graduation_year:
            allowed_b = [b.strip() for b in self.allowed_batches.split(',') if b.strip()]
            if allowed_b and str(student.graduation_year) not in allowed_b:
                reasons.append(f"Batch '{student.graduation_year}' not in accepted batches ({self.allowed_batches})")

        return (len(reasons) == 0, reasons)


class OpportunitySkill(models.Model):
    WEIGHT_CHOICES = [
        (2.0, 'Critical (Must Have)'),
        (1.5, 'High Importance'),
        (1.0, 'Medium Importance'),
        (0.5, 'Nice to Have / Bonus'),
    ]

    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='required_skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='required_in_opportunities')
    min_proficiency = models.IntegerField(
        choices=[
            (1, 'Beginner'),
            (2, 'Intermediate'),
            (3, 'Advanced'),
            (4, 'Expert')
        ],
        default=2,
        help_text="Minimum competency expected (1=Beginner, 2=Intermediate, 3=Advanced, 4=Expert)"
    )
    weight = models.FloatField(choices=WEIGHT_CHOICES, default=1.0)
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        unique_together = ('opportunity', 'skill')
        ordering = ['-weight', 'skill__name']

    def __str__(self):
        return f"{self.opportunity.title} -> {self.skill.name} (Min Lvl: {self.min_proficiency}, W: {self.weight})"

    def get_weight_display_label(self):
        labels = {2.0: 'Critical', 1.5: 'High', 1.0: 'Medium', 0.5: 'Optional'}
        return labels.get(self.weight, 'Medium')


class OpportunityBookmark(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='bookmarks')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='bookmarked_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'opportunity')

    def __str__(self):
        return f"{self.student.full_name} bookmarked {self.opportunity.title}"
