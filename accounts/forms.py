import os
from django import forms
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from .models import Institution, Company, StudentProfile, RecruiterProfile, FacultyProfile, InstitutionProfile, StudentProject

User = get_user_model()

class BaseRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Create strong password', 'id': 'id_password'}))
    confirm_password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm password', 'id': 'id_confirm_password'}))

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'phone']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Unique username'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone number'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password')
        p2 = cleaned_data.get('confirm_password')
        if p1 and p2 and p1 != p2:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned_data


class StudentRegistrationForm(BaseRegistrationForm):
    institution = forms.ModelChoiceField(
        queryset=Institution.objects.all(),
        required=False,
        empty_label="Select your College / University",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    degree = forms.ChoiceField(
        choices=StudentProfile.Degree.choices,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    branch = forms.ChoiceField(
        choices=StudentProfile.Branch.choices,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    current_year = forms.IntegerField(
        initial=3, min_value=1, max_value=5,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    cgpa = forms.DecimalField(
        initial=7.50, min_value=0.0, max_value=10.0, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    graduation_year = forms.IntegerField(
        initial=2026,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.STUDENT
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            StudentProfile.objects.create(
                user=user,
                institution=self.cleaned_data.get('institution'),
                degree=self.cleaned_data.get('degree'),
                branch=self.cleaned_data.get('branch'),
                current_year=self.cleaned_data.get('current_year'),
                cgpa=self.cleaned_data.get('cgpa'),
                graduation_year=self.cleaned_data.get('graduation_year')
            )
        return user


class RecruiterRegistrationForm(BaseRegistrationForm):
    company_name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Tata Consultancy Services, Infosys'})
    )
    industry = forms.CharField(
        max_length=100, initial="Information Technology & Software",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    designation = forms.CharField(
        max_length=100, initial="Talent Acquisition Specialist",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    department = forms.CharField(
        max_length=100, initial="Campus Hiring",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    company_website = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://company.com'})
    )
    company_location = forms.CharField(
        max_length=100, initial="Bengaluru, Karnataka",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.RECRUITER
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            company, _ = Company.objects.get_or_create(
                name=self.cleaned_data['company_name'],
                defaults={
                    'industry': self.cleaned_data['industry'],
                    'website': self.cleaned_data.get('company_website', ''),
                    'location': self.cleaned_data['company_location'],
                }
            )
            RecruiterProfile.objects.create(
                user=user,
                company=company,
                designation=self.cleaned_data['designation'],
                department=self.cleaned_data['department'],
                official_email=user.email,
            )
        return user


class FacultyRegistrationForm(BaseRegistrationForm):
    institution = forms.ModelChoiceField(
        queryset=Institution.objects.all(),
        required=False,
        empty_label="Select your College / University",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    department = forms.CharField(
        max_length=100, initial="Computer Science & Engineering",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    designation = forms.CharField(
        max_length=100, initial="Associate Professor",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    specialization = forms.CharField(
        max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Distributed Systems, Artificial Intelligence'})
    )
    experience_years = forms.IntegerField(
        initial=5, min_value=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.FACULTY
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            FacultyProfile.objects.create(
                user=user,
                institution=self.cleaned_data.get('institution'),
                department=self.cleaned_data['department'],
                designation=self.cleaned_data['designation'],
                specialization=self.cleaned_data.get('specialization', ''),
                experience_years=self.cleaned_data['experience_years'],
            )
        return user


class InstitutionRegistrationForm(BaseRegistrationForm):
    institution_name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'College or University Full Name'})
    )
    college_code = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. NIT-K-01 or DTU-ENG'})
    )
    city = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. New Delhi'})
    )
    state = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Delhi'})
    )
    designation = forms.CharField(
        max_length=100, initial="Training & Placement Officer (TPO)",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.INSTITUTION
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            institution, _ = Institution.objects.get_or_create(
                code=self.cleaned_data['college_code'],
                defaults={
                    'name': self.cleaned_data['institution_name'],
                    'city': self.cleaned_data['city'],
                    'state': self.cleaned_data['state'],
                    'contact_email': user.email,
                }
            )
            InstitutionProfile.objects.create(
                user=user,
                institution=institution,
                designation=self.cleaned_data['designation'],
            )
        return user


class StudentProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=50, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=50, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'student@university.edu'})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+91 98765 43210'})
    )

    class Meta:
        model = StudentProfile
        fields = [
            'degree', 'branch', 'current_year', 'cgpa', 'graduation_year',
            'roll_number', 'bio', 'github_url', 'linkedin_url', 
            'portfolio_website', 'resume_headline', 'resume_summary',
            'resume_file', 'is_placed',
            'is_portfolio_public', 'show_academic_scores', 'show_external_links'
        ]
        widgets = {
            'degree': forms.Select(attrs={'class': 'form-select'}),
            'branch': forms.Select(attrs={'class': 'form-select'}),
            'current_year': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 5}),
            'cgpa': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0.00', 'max': '10.00'}),
            'graduation_year': forms.NumberInput(attrs={'class': 'form-control', 'min': 2020, 'max': 2035}),
            'roll_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2022-CSE-042'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Brief biographical introduction and career aspirations'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/yourhandle'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://linkedin.com/in/yourprofile'}),
            'portfolio_website': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://yourportfolio.dev'}),
            'resume_headline': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Aspiring Full-Stack Software Engineer | Django & React'}),
            'resume_summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Detailed career summary, accomplishments, and tech focus'}),
            'resume_file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.docx'}),
            'is_placed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_portfolio_public': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'show_academic_scores': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'show_external_links': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and hasattr(self.instance, 'user') and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['phone'].initial = self.instance.user.phone

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email and self.instance and hasattr(self.instance, 'user'):
            if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user.pk).exists():
                raise ValidationError("A user with this email address already exists.")
        return email

    def clean_cgpa(self):
        cgpa = self.cleaned_data.get('cgpa')
        if cgpa is not None:
            if cgpa < 0 or cgpa > 10:
                raise ValidationError("CGPA must be between 0.00 and 10.00.")
        return cgpa

    def clean_resume_file(self):
        resume = self.cleaned_data.get('resume_file')
        if resume and hasattr(resume, 'size'):
            from .models import validate_resume_file
            validate_resume_file(resume)
        return resume

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data.get('first_name', user.first_name)
        user.last_name = self.cleaned_data.get('last_name', user.last_name)
        user.email = self.cleaned_data.get('email', user.email)
        user.phone = self.cleaned_data.get('phone', user.phone)
        
        # Track old resume to safely clean up storage when replaced
        old_resume_path = None
        new_resume = self.cleaned_data.get('resume_file')
        if new_resume and profile.pk:
            old_inst = StudentProfile.objects.filter(pk=profile.pk).first()
            if old_inst and old_inst.resume_file and old_inst.resume_file.name:
                old_resume_path = old_inst.resume_file.name

        if new_resume:
            profile.resume_updated_at = timezone.now()

        if commit:
            with transaction.atomic():
                user.save()
                profile.save()
                
            # Storage cleanup: remove old file after successful transaction commit
            if old_resume_path and profile.resume_file and profile.resume_file.name != old_resume_path:
                try:
                    if profile.resume_file.storage.exists(old_resume_path):
                        profile.resume_file.storage.delete(old_resume_path)
                except Exception as ex:
                    import logging
                    logging.getLogger(__name__).warning("Failed to clean up replaced resume %s: %s", old_resume_path, ex)
        return profile


class StudentProjectForm(forms.ModelForm):
    class Meta:
        model = StudentProject
        fields = ['title', 'description', 'tech_stack', 'github_url', 'live_demo_url', 'featured']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Project Title'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Brief description'}),
            'tech_stack': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Django, Python, Bootstrap, SQLite'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/...'}),
            'live_demo_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class RecruiterCompanyProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Contact phone number'})
    )
    
    # Organization Details
    company_name = forms.CharField(
        max_length=255, required=True, label="Organization / Company Name",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Acme Technologies'})
    )
    company_industry = forms.CharField(
        max_length=100, required=True, label="Industry Sector",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Information Technology & Services'})
    )
    company_website = forms.URLField(
        required=False, label="Official Website",
        widget=forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://example.com'})
    )
    company_location = forms.CharField(
        max_length=150, required=True, label="Headquarters / Office Location",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Bengaluru, Karnataka, India'})
    )
    company_description = forms.CharField(
        required=False, label="About the Organization",
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe your organization mission, culture, and hiring focus...'})
    )
    company_logo_url = forms.URLField(
        required=False, label="Company Logo Image URL",
        widget=forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://example.com/logo.png'})
    )

    class Meta:
        model = RecruiterProfile
        fields = ['designation', 'department', 'official_email', 'linkedin_url']
        widgets = {
            'designation': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Head of University Recruiting'}),
            'department': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Talent Acquisition / HR'}),
            'official_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'recruiter@company.com'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://linkedin.com/in/username'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and hasattr(self.instance, 'user') and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['phone'].initial = self.instance.user.phone
        if self.instance and hasattr(self.instance, 'company') and self.instance.company:
            comp = self.instance.company
            self.fields['company_name'].initial = comp.name
            self.fields['company_industry'].initial = comp.industry
            self.fields['company_website'].initial = comp.website
            self.fields['company_location'].initial = comp.location
            self.fields['company_description'].initial = comp.description
            self.fields['company_logo_url'].initial = comp.logo_url

    def clean_company_name(self):
        name = self.cleaned_data.get('company_name', '').strip()
        if not name:
            raise ValidationError("Organization name is required.")
        current_company = getattr(self.instance, 'company', None)
        qs = Company.objects.filter(name__iexact=name)
        if current_company:
            qs = qs.exclude(pk=current_company.pk)
        if qs.exists():
            raise ValidationError(f'An organization named "{name}" is already registered on AIC.')
        return name

    def save(self, commit=True):
        recruiter = super().save(commit=False)
        user = recruiter.user
        user.first_name = self.cleaned_data.get('first_name', user.first_name)
        user.last_name = self.cleaned_data.get('last_name', user.last_name)
        user.phone = self.cleaned_data.get('phone', user.phone)
        
        company_name = self.cleaned_data['company_name']
        company_industry = self.cleaned_data['company_industry']
        company_website = self.cleaned_data.get('company_website', '')
        company_location = self.cleaned_data['company_location']
        company_description = self.cleaned_data.get('company_description', '')
        company_logo_url = self.cleaned_data.get('company_logo_url', '')

        with transaction.atomic():
            user.save()
            if recruiter.company:
                comp = recruiter.company
                comp.name = company_name
                comp.industry = company_industry
                comp.website = company_website
                comp.location = company_location
                comp.description = company_description
                comp.logo_url = company_logo_url
                comp.save()
            else:
                comp, _ = Company.objects.get_or_create(
                    name=company_name,
                    defaults={
                        'industry': company_industry,
                        'website': company_website,
                        'location': company_location,
                        'description': company_description,
                        'logo_url': company_logo_url
                    }
                )
                recruiter.company = comp
            
            if commit:
                recruiter.save()
        return recruiter


class InstitutionProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Office Phone'})
    )
    
    # Institution Campus Details
    institution_name = forms.CharField(
        max_length=255, required=True, label="University / Institution Name",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Delhi Technological University'})
    )
    city = forms.CharField(
        max_length=100, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. New Delhi'})
    )
    state = forms.CharField(
        max_length=100, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Delhi'})
    )
    website = forms.URLField(
        required=False, label="Official Website",
        widget=forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://dtu.ac.in'})
    )
    contact_email = forms.EmailField(
        required=False, label="Placement Cell Official Email",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'placement@institution.edu'})
    )

    class Meta:
        model = InstitutionProfile
        fields = ['designation', 'office_contact']
        widgets = {
            'designation': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Head - Training & Placement Cell'}),
            'office_contact': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. T&P Block, Ground Floor'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and hasattr(self.instance, 'user') and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['phone'].initial = self.instance.user.phone
        if self.instance and hasattr(self.instance, 'institution') and self.instance.institution:
            inst = self.instance.institution
            self.fields['institution_name'].initial = inst.name
            self.fields['city'].initial = inst.city
            self.fields['state'].initial = inst.state
            self.fields['website'].initial = inst.website
            self.fields['contact_email'].initial = inst.contact_email

    def clean_institution_name(self):
        name = self.cleaned_data.get('institution_name', '').strip()
        if not name:
            raise ValidationError("Institution name is required.")
        current_inst = getattr(self.instance, 'institution', None)
        qs = Institution.objects.filter(name__iexact=name)
        if current_inst:
            qs = qs.exclude(pk=current_inst.pk)
        if qs.exists():
            raise ValidationError(f'An institution named "{name}" is already registered on AIC.')
        return name

    def save(self, commit=True):
        inst_profile = super().save(commit=False)
        user = inst_profile.user
        user.first_name = self.cleaned_data.get('first_name', user.first_name)
        user.last_name = self.cleaned_data.get('last_name', user.last_name)
        user.phone = self.cleaned_data.get('phone', user.phone)
        
        inst_name = self.cleaned_data['institution_name']
        city = self.cleaned_data['city']
        state = self.cleaned_data['state']
        website = self.cleaned_data.get('website', '')
        contact_email = self.cleaned_data.get('contact_email', '')

        with transaction.atomic():
            user.save()
            if inst_profile.institution_id:
                # Lock row to prevent race conditions during concurrent updates to shared institution record
                inst = Institution.objects.select_for_update().get(pk=inst_profile.institution_id)
                inst.name = inst_name
                inst.city = city
                inst.state = state
                inst.website = website
                inst.contact_email = contact_email
                inst.save()
            if commit:
                inst_profile.save()
        return inst_profile


