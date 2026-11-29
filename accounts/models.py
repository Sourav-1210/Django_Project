import os
import io
import re
import uuid
import zipfile
from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage

class PrivateFileSystemStorage(FileSystemStorage):
    """Storage backend for confidential files that disallows public URL generation."""
    def __init__(self, **kwargs):
        location = getattr(settings, 'PRIVATE_MEDIA_ROOT', settings.BASE_DIR / 'private_media')
        kwargs.setdefault('location', location)
        kwargs.setdefault('base_url', None)
        super().__init__(**kwargs)

    def url(self, name):
        raise ValueError("This private file is not accessible via a public URL.")

private_resume_storage = PrivateFileSystemStorage()

def student_resume_upload_path(instance, filename):
    """Generates a secure, unguessable storage path for private student resumes."""
    ext = os.path.splitext(filename)[1].lower()
    safe_filename = f"{uuid.uuid4().hex}{ext}"
    return os.path.join('resumes', str(instance.user.id), safe_filename)


def validate_resume_file(value):
    """
    Hardened resume validator:
    - Rejects empty uploads (0 bytes) or corrupted files (<32 bytes).
    - Enforces 5MB maximum file size limit.
    - Inspects file content and binary signatures (not just file extension or client MIME).
    - Rejects renamed executables (PE/ELF/Mach-O/scripts) and active web scripts.
    - PDF: Checks for '%PDF-' signature at start, and '%EOF' trailer marker.
    - DOCX: Validates ZIP container, checks for 'word/document.xml' and '[Content_Types].xml',
      detects ZIP bombs (>25MB uncompressed or >30x compression ratio), and verifies CRC.
    """
    max_size_bytes = 5 * 1024 * 1024  # 5 MB
    
    if not hasattr(value, 'size') or value.size is None:
        raise ValidationError("Unable to determine uploaded file size.")
        
    if value.size == 0:
        raise ValidationError("Uploaded file is empty (0 bytes).")
        
    if value.size > max_size_bytes:
        raise ValidationError("Resume file size must not exceed 5 MB.")

    ext = os.path.splitext(value.name)[1].lower() if value.name else ''
    valid_extensions = ['.pdf', '.docx']
    if ext not in valid_extensions:
        raise ValidationError("Only PDF (.pdf) and Microsoft Word (.docx) documents are supported.")

    # Read binary header (first 2048 bytes)
    try:
        value.seek(0)
        header = value.read(2048)
    except Exception as ex:
        raise ValidationError(f"Failed to read uploaded file: {ex}")
    finally:
        value.seek(0)

    # Disallow known dangerous executable signatures regardless of extension
    DANGEROUS_SIGNATURES = [
        b'MZ',               # DOS / Windows executable (.exe, .dll)
        b'\x7fELF',          # Linux ELF executable
        b'\xca\xfe\xba\xbe', # Java class / Mach-O universal binary
        b'\xfe\xed\xfa\xce', # Mach-O 32-bit
        b'\xfe\xed\xfa\xcf', # Mach-O 64-bit
        b'#!',               # Unix shell script
        b'<?php',            # PHP script
        b'<script',          # HTML / JavaScript
    ]
    for sig in DANGEROUS_SIGNATURES:
        if header.startswith(sig):
            raise ValidationError("Executable or script files are strictly prohibited.")

    if value.size < 32:
        raise ValidationError("Uploaded file is too small to be a valid document.")

    if ext == '.pdf':
        # Must start with %PDF- (e.g. %PDF-1.4, %PDF-1.7, %PDF-2.0)
        if not header.startswith(b'%PDF-'):
            raise ValidationError("Invalid PDF format: file header signature does not match PDF standards.")
            
        # Inspect trailer/EOF marker in the last 2048 bytes
        try:
            value.seek(max(0, value.size - 2048))
            tail = value.read(2048)
        except Exception:
            tail = b''
        finally:
            value.seek(0)
            
        if b'%EOF' not in tail:
            raise ValidationError("Malformed PDF: document does not contain a valid end-of-file marker.")

    elif ext == '.docx':
        # DOCX is an OPC package (ZIP container starting with PK\x03\x04)
        if not (header.startswith(b'PK\x03\x04') or header.startswith(b'PK\x05\x06') or header.startswith(b'PK\x07\x08')):
            raise ValidationError("Invalid Word document: file is not a valid OpenXML ZIP archive.")

        # Validate ZIP archive structure using zipfile
        try:
            value.seek(0)
            content_bytes = value.read()
            value.seek(0)
            zip_buffer = io.BytesIO(content_bytes)
            
            with zipfile.ZipFile(zip_buffer, 'r') as zf:
                # Test CRC integrity of archive members
                first_bad = zf.testzip()
                if first_bad is not None:
                    raise ValidationError(f"Corrupted archive entry detected in Word document: {first_bad}")

                namelist = zf.namelist()
                # Required DOCX core parts
                if '[Content_Types].xml' not in namelist:
                    raise ValidationError("Invalid Word document: missing [Content_Types].xml manifest.")
                if 'word/document.xml' not in namelist:
                    raise ValidationError("Invalid Word document: missing core word/document.xml part.")

                # Anti-Zip-Bomb & Traversal Protection
                MAX_UNCOMPRESSED_TOTAL = 25 * 1024 * 1024  # 25 MB
                MAX_FILE_COUNT = 500
                MAX_COMPRESSION_RATIO = 30  # Max 30:1 expansion

                if len(namelist) > MAX_FILE_COUNT:
                    raise ValidationError("Document archive contains an excessive number of embedded files.")

                total_uncompressed = 0
                for info in zf.infolist():
                    if '..' in info.filename or info.filename.startswith(('/', '\\')):
                        raise ValidationError("Suspicious path traversal detected in document archive.")
                    total_uncompressed += info.file_size

                if total_uncompressed > MAX_UNCOMPRESSED_TOTAL:
                    raise ValidationError("Document uncompressed size exceeds the 25 MB security limit.")

                if value.size > 0 and (total_uncompressed / value.size) > MAX_COMPRESSION_RATIO:
                    raise ValidationError("Document compression ratio is suspiciously high (potential archive bomb).")

        except zipfile.BadZipFile:
            raise ValidationError("Corrupted or malformed Word (.docx) archive.")
        except ValidationError:
            raise
        except Exception as ex:
            raise ValidationError(f"Failed to inspect Word document: {ex}")
        finally:
            value.seek(0)

class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student / Learner'
        RECRUITER = 'RECRUITER', 'Industry / Recruiter'
        FACULTY = 'FACULTY', 'Faculty Member'
        INSTITUTION = 'INSTITUTION', 'Institution / Placement Officer'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    phone = models.CharField(max_length=20, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_recruiter(self):
        return self.role == self.Role.RECRUITER

    @property
    def is_faculty(self):
        return self.role == self.Role.FACULTY

    @property
    def is_institution(self):
        return self.role == self.Role.INSTITUTION

    def get_role_badge_class(self):
        mapping = {
            self.Role.STUDENT: 'badge-student',
            self.Role.RECRUITER: 'badge-recruiter',
            self.Role.FACULTY: 'badge-faculty',
            self.Role.INSTITUTION: 'badge-institution',
        }
        return mapping.get(self.role, 'badge-secondary')


class Institution(models.Model):
    name = models.CharField(max_length=255, unique=True)
    code = models.CharField(max_length=50, unique=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    website = models.URLField(blank=True)
    contact_email = models.EmailField(blank=True)
    is_verified = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class Company(models.Model):
    name = models.CharField(max_length=255, unique=True)
    industry = models.CharField(max_length=100)
    website = models.URLField(blank=True)
    location = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    logo_url = models.URLField(blank=True)
    is_verified = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Companies'
        ordering = ['name']

    def __str__(self):
        return self.name


class StudentProfile(models.Model):
    class Degree(models.TextChoices):
        BTECH = 'B.Tech', 'Bachelor of Technology (B.Tech)'
        BE = 'B.E.', 'Bachelor of Engineering (B.E.)'
        MTECH = 'M.Tech', 'Master of Technology (M.Tech)'
        BCA = 'BCA', 'Bachelor of Computer Applications (BCA)'
        MCA = 'MCA', 'Master of Computer Applications (MCA)'
        BSC = 'B.Sc', 'Bachelor of Science (B.Sc)'
        OTHER = 'Other', 'Other'

    class Branch(models.TextChoices):
        CSE = 'Computer Science & Engineering', 'Computer Science & Engineering'
        IT = 'Information Technology', 'Information Technology'
        ECE = 'Electronics & Communication', 'Electronics & Communication'
        EE = 'Electrical Engineering', 'Electrical Engineering'
        MECH = 'Mechanical Engineering', 'Mechanical Engineering'
        CIVIL = 'Civil Engineering', 'Civil Engineering'
        AIML = 'AI & Machine Learning', 'AI & Machine Learning'
        DATA_SCIENCE = 'Data Science', 'Data Science'
        OTHER = 'Other', 'Other'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    institution = models.ForeignKey(Institution, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    roll_number = models.CharField(max_length=50, blank=True)
    degree = models.CharField(max_length=50, choices=Degree.choices, default=Degree.BTECH)
    branch = models.CharField(max_length=100, choices=Branch.choices, default=Branch.CSE)
    current_year = models.IntegerField(default=3)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, default=7.50)
    graduation_year = models.IntegerField(default=2026)
    bio = models.TextField(blank=True)
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    portfolio_website = models.URLField(blank=True)
    resume_headline = models.CharField(max_length=255, blank=True)
    resume_summary = models.TextField(blank=True)
    resume_file = models.FileField(
        storage=private_resume_storage,
        upload_to=student_resume_upload_path,
        null=True,
        blank=True,
        validators=[validate_resume_file],
        help_text="Official placement resume (PDF or DOCX, max 5MB)"
    )
    resume_updated_at = models.DateTimeField(null=True, blank=True)
    is_placed = models.BooleanField(default=False)
    
    # Public Portfolio Visibility Controls (Default to False for maximum candidate privacy)
    is_portfolio_public = models.BooleanField(
        default=False,
        help_text="Allow public access to your digital portfolio profile."
    )
    show_academic_scores = models.BooleanField(
        default=False,
        help_text="Display your cumulative CGPA and roll number on your public portfolio."
    )
    show_external_links = models.BooleanField(
        default=False,
        help_text="Display your GitHub, LinkedIn, and personal website links on your public portfolio."
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.roll_number or self.degree})"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def has_resume(self):
        return bool(self.resume_file and self.resume_file.name)

    @property
    def resume_filename(self):
        if not self.has_resume:
            return ""
        return os.path.basename(self.resume_file.name)

    def get_profile_completion(self):
        from .services import calculate_student_profile_completion
        return calculate_student_profile_completion(self)

    def meets_indicative_benchmark(self, benchmark=6.0):
        """
        Evaluates whether student meets indicative institutional benchmark CGPA.
        Note: This is an indicative benchmark, not a universal recruiter cutoff.
        """
        if self.cgpa is None:
            return False
        return self.cgpa >= benchmark


class StudentProject(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='projects')
    title = models.CharField(max_length=200)
    description = models.TextField()
    tech_stack = models.CharField(max_length=255, help_text="Comma-separated technologies, e.g. Python, Django, PostgreSQL")
    github_url = models.URLField(blank=True)
    live_demo_url = models.URLField(blank=True)
    featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.student.full_name}"


class RecruiterProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='recruiter_profile')
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True, related_name='recruiters')
    designation = models.CharField(max_length=100, default="Talent Acquisition Specialist")
    department = models.CharField(max_length=100, default="Human Resources")
    official_email = models.EmailField(blank=True)
    linkedin_url = models.URLField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        company_name = self.company.name if self.company else "Independent"
        return f"{self.user.get_full_name() or self.user.username} - {company_name}"


class FacultyProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='faculty_profile')
    institution = models.ForeignKey(Institution, on_delete=models.SET_NULL, null=True, blank=True, related_name='faculty_members')
    department = models.CharField(max_length=100, default="Computer Science & Engineering")
    designation = models.CharField(max_length=100, default="Associate Professor")
    specialization = models.CharField(max_length=200, blank=True)
    research_areas = models.TextField(blank=True)
    experience_years = models.IntegerField(default=5)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        inst_name = self.institution.name if self.institution else "Independent"
        return f"Prof. {self.user.get_full_name() or self.user.username} ({inst_name})"


class InstitutionProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='institution_profile')
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name='officers')
    designation = models.CharField(max_length=100, default="Head - Training & Placement Cell")
    office_contact = models.CharField(max_length=50, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.designation} - {self.institution.name}"
