from django.db import models
from django.utils.text import slugify
from accounts.models import StudentProfile

class Skill(models.Model):
    class Category(models.TextChoices):
        LANGUAGES = 'LANGUAGES', 'Programming Languages'
        FRAMEWORKS = 'FRAMEWORKS', 'Frameworks & Libraries'
        DATABASES = 'DATABASES', 'Databases & Storage'
        CLOUD_DEVOPS = 'CLOUD_DEVOPS', 'Cloud & DevOps'
        TESTING = 'TESTING', 'Software Testing & QA'
        TOOLS = 'TOOLS', 'Developer Tools & Systems'
        PROFESSIONAL = 'PROFESSIONAL', 'Professional & Workplace Skills'
        # Legacy mappings for backward compatibility
        TECHNICAL = 'TECHNICAL', 'Technical & Engineering'
        SOFT = 'SOFT', 'Soft Skills & Communication'
        TOOL = 'TOOL', 'Tools & DevOps'
        DOMAIN = 'DOMAIN', 'Core Engineering & Domain'

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.LANGUAGES)
    description = models.TextField(blank=True)
    icon_class = models.CharField(max_length=50, default="bi-code-slash")

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class StudentSkill(models.Model):
    PROFICIENCY_CHOICES = [
        (1, 'Beginner (Basic Awareness)'),
        (2, 'Intermediate (Working Knowledge)'),
        (3, 'Advanced (Hands-on Competency)'),
        (4, 'Expert (Architecture & Mastery)'),
    ]

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='student_skills')
    proficiency_level = models.IntegerField(choices=PROFICIENCY_CHOICES, default=2)
    is_assessed = models.BooleanField(default=False)
    assessment_score = models.FloatField(default=0.0, help_text="Score percentage from assessment test")
    last_assessed_at = models.DateTimeField(null=True, blank=True)
    verified_by_institution = models.BooleanField(default=False)

    class Meta:
        unique_together = ('student', 'skill')
        ordering = ['-proficiency_level', 'skill__name']

    def __str__(self):
        return f"{self.student.full_name} - {self.skill.name} (Lvl {self.proficiency_level})"

    def get_proficiency_display_short(self):
        labels = {1: 'Beginner', 2: 'Intermediate', 3: 'Advanced', 4: 'Expert'}
        return labels.get(self.proficiency_level, 'Intermediate')


class Assessment(models.Model):
    class Difficulty(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    title = models.CharField(max_length=200)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='assessments')
    description = models.TextField()
    duration_minutes = models.IntegerField(default=15)
    pass_percentage = models.FloatField(default=60.0)
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices, default=Difficulty.INTERMEDIATE)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.skill.name})"

    @property
    def total_questions_count(self):
        return self.questions.count()


class Question(models.Model):
    OPTION_CHOICES = [
        ('A', 'Option A'),
        ('B', 'Option B'),
        ('C', 'Option C'),
        ('D', 'Option D'),
    ]

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='questions')
    question_text = models.TextField()
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    option_d = models.CharField(max_length=255)
    correct_option = models.CharField(max_length=2, choices=OPTION_CHOICES)
    explanation = models.TextField(help_text="Explanation displayed during review or result analysis")
    points = models.IntegerField(default=1)

    def __str__(self):
        return f"Q: {self.question_text[:60]}... ({self.assessment.title})"


class AssessmentAttempt(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='assessment_attempts')
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='attempts')
    score_percentage = models.FloatField()
    total_correct = models.IntegerField()
    total_questions = models.IntegerField()
    passed = models.BooleanField()
    assigned_proficiency = models.IntegerField(default=2)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-completed_at']

    def __str__(self):
        status = "PASSED" if self.passed else "FAILED"
        return f"{self.student.full_name} - {self.assessment.title}: {self.score_percentage:.1f}% ({status})"


class LearningResource(models.Model):
    class ResourceType(models.TextChoices):
        COURSE = 'COURSE', 'Online Course'
        DOCS = 'DOCS', 'Documentation & Guides'
        VIDEO = 'VIDEO', 'Video Lectures / Lab'
        PROJECT = 'PROJECT', 'Hands-on Project'

    class Difficulty(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='learning_resources')
    title = models.CharField(max_length=255)
    resource_type = models.CharField(max_length=20, choices=ResourceType.choices, default=ResourceType.COURSE)
    provider = models.CharField(max_length=150, help_text="e.g. SWAYAM / NPTEL, Coursera, freeCodeCamp, Official Docs")
    url = models.URLField()
    estimated_hours = models.IntegerField(default=10)
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices, default=Difficulty.INTERMEDIATE)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['difficulty', 'title']

    def __str__(self):
        return f"{self.title} ({self.skill.name})"
