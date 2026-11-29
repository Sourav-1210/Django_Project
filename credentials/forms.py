from django import forms
from .models import Credential
from skills.models import Skill

class CredentialSubmissionForm(forms.ModelForm):
    skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
        help_text="Select competencies covered or validated by this credential."
    )

    class Meta:
        model = Credential
        fields = [
            'title', 'issuing_organization', 'credential_id',
            'issue_date', 'expiry_date', 'certificate_url',
            'skills', 'submission_notes'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. AWS Certified Solutions Architect - Associate'}),
            'issuing_organization': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Amazon Web Services / IIT Madras / Coursera'}),
            'credential_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional Credential ID / Verification ID'}),
            'issue_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'expiry_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'certificate_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'submission_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Any context or remarks for the college verification officer...'}),
        }
