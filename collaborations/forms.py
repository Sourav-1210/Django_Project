from django import forms
from .models import CollaborationOpportunity, FacultyCollaborationApplication

class CollaborationPostForm(forms.ModelForm):
    class Meta:
        model = CollaborationOpportunity
        fields = [
            'title', 'collaboration_type', 'target_departments', 'duration',
            'funding_or_grant', 'location', 'description', 'expected_outcomes',
            'eligibility', 'deadline'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. AI-driven Smart Grid Joint R&D Lab'}),
            'collaboration_type': forms.Select(attrs={'class': 'form-select'}),
            'target_departments': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Computer Science, Electrical Engineering'}),
            'duration': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 6 Months / Summer 2026'}),
            'funding_or_grant': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. ₹5,00,000 Industry Grant'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. On-Campus R&D Center & Virtual'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'expected_outcomes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Publications, prototypes, curriculum upgrades'}),
            'eligibility': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Faculty rank, prerequisite lab infrastructure'}),
            'deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }


class FacultyApplicationForm(forms.ModelForm):
    class Meta:
        model = FacultyCollaborationApplication
        fields = ['proposal', 'experience_summary']
        widgets = {
            'proposal': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Outline your research methodologies, lab resources, and milestones...'
            }),
            'experience_summary': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Relevant past publications, patents, consultancy engagements...'
            }),
        }
