from django import forms
from .models import Application, InternshipProgressLog

class ApplicationSubmitForm(forms.ModelForm):
    class Meta:
        model = Application
        fields = ['cover_letter']
        widgets = {
            'cover_letter': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Highlight relevant projects, practical experience, and why you are excited for this opportunity...'
            })
        }


class InternshipProgressLogForm(forms.ModelForm):
    class Meta:
        model = InternshipProgressLog
        fields = ['week_number', 'title', 'work_completed', 'skills_applied', 'challenges_and_solutions']
        widgets = {
            'week_number': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 52}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Sprint 1: API Endpoint Development & Testing'}),
            'work_completed': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe technical deliverables accomplished this week...'}),
            'skills_applied': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Python, Django, REST APIs, Git, Docker'}),
            'challenges_and_solutions': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Roadblocks encountered and how you solved them...'}),
        }


class MentorFeedbackForm(forms.ModelForm):
    class Meta:
        model = InternshipProgressLog
        fields = ['mentor_feedback', 'mentor_rating']
        widgets = {
            'mentor_feedback': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Constructive feedback on code quality, autonomy, delivery...'}),
            'mentor_rating': forms.Select(
                choices=[(5, '5 - Outstanding (Exceeds expectations)'),
                         (4, '4 - Very Good (Meets high standard)'),
                         (3, '3 - Good (Satisfactory progress)'),
                         (2, '2 - Needs Improvement'),
                         (1, '1 - Unsatisfactory')],
                attrs={'class': 'form-select'}
            ),
        }
