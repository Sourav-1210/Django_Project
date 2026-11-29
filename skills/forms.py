from django import forms
from .models import Skill, StudentSkill

class StudentSkillAddForm(forms.ModelForm):
    class Meta:
        model = StudentSkill
        fields = ['skill', 'proficiency_level']
        widgets = {
            'skill': forms.Select(attrs={'class': 'form-select'}),
            'proficiency_level': forms.Select(attrs={'class': 'form-select'}),
        }
