from django import forms
from .models import Opportunity, OpportunitySkill
from skills.models import Skill

class OpportunityCreateForm(forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = [
            'title', 'opportunity_type', 'work_mode', 'location',
            'stipend_amount', 'stipend_type', 'duration_months', 'openings',
            'min_cgpa', 'allowed_degrees', 'allowed_batches', 'deadline',
            'description', 'responsibilities', 'eligibility_criteria'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Django Full Stack Intern'}),
            'opportunity_type': forms.Select(attrs={'class': 'form-select'}),
            'work_mode': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Bengaluru, Karnataka'}),
            'stipend_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '500'}),
            'stipend_type': forms.Select(attrs={'class': 'form-select'}),
            'duration_months': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'openings': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'min_cgpa': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'allowed_degrees': forms.TextInput(attrs={'class': 'form-control'}),
            'allowed_batches': forms.TextInput(attrs={'class': 'form-control'}),
            'deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'responsibilities': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'eligibility_criteria': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class OpportunitySkillForm(forms.ModelForm):
    class Meta:
        model = OpportunitySkill
        fields = ['skill', 'min_proficiency', 'weight', 'is_mandatory']
        widgets = {
            'skill': forms.Select(attrs={'class': 'form-select'}),
            'min_proficiency': forms.Select(attrs={'class': 'form-select'}),
            'weight': forms.Select(attrs={'class': 'form-select'}),
            'is_mandatory': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
