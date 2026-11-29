from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponseForbidden
from .models import Skill, StudentSkill, Assessment, Question, AssessmentAttempt, LearningResource
from accounts.models import StudentProfile
from opportunities.models import Opportunity
from .matching import SkillMatchingEngine
from .forms import StudentSkillAddForm

def skill_list(request):
    """Browse shared skill taxonomy with industry competency indicators."""
    category = request.GET.get('category')
    search = request.GET.get('q', '').strip()
    
    skills = Skill.objects.all()
    if category:
        skills = skills.filter(category=category)
    if search:
        skills = skills.filter(name__icontains=search)
        
    categories = Skill.Category.choices
    return render(request, 'skills/skill_list.html', {
        'skills': skills,
        'categories': categories,
        'selected_category': category,
        'search_query': search,
    })


def assessment_list(request):
    """List of available technical and aptitude skill assessments."""
    assessments = Assessment.objects.filter(is_active=True).select_related('skill').prefetch_related('questions')
    
    user_attempts = {}
    if request.user.is_authenticated and request.user.is_student:
        student = getattr(request.user, 'student_profile', None)
        if student:
            for attempt in student.assessment_attempts.all():
                if attempt.assessment_id not in user_attempts or attempt.score_percentage > user_attempts[attempt.assessment_id].score_percentage:
                    user_attempts[attempt.assessment_id] = attempt

    return render(request, 'skills/assessment_list.html', {
        'assessments': assessments,
        'user_attempts': user_attempts,
    })


@login_required
def take_assessment(request, pk):
    """Interactive quiz interface with automatic scoring."""
    if not request.user.is_student:
        messages.error(request, "Skill assessments are reserved for student accounts.")
        return redirect('skills:assessment_list')
        
    assessment = get_object_or_404(Assessment, pk=pk, is_active=True)
    questions = list(assessment.questions.all())
    
    if not questions:
        messages.warning(request, "This assessment currently has no questions configured.")
        return redirect('skills:assessment_list')
        
    return render(request, 'skills/take_assessment.html', {
        'assessment': assessment,
        'questions': questions,
    })


@login_required
def submit_assessment(request, pk):
    """Grades submitted quiz answers and records proficiency."""
    if not request.user.is_student or request.method != 'POST':
        return HttpResponseForbidden()
        
    assessment = get_object_or_404(Assessment, pk=pk, is_active=True)
    student = get_object_or_404(StudentProfile, user=request.user)
    questions = assessment.questions.all()
    
    total_questions = questions.count()
    if total_questions == 0:
        return redirect('skills:assessment_list')

    total_correct = 0
    question_results = []

    for q in questions:
        selected_option = request.POST.get(f'question_{q.id}', '').strip().upper()
        is_correct = (selected_option == q.correct_option)
        if is_correct:
            total_correct += 1
        question_results.append({
            'question': q,
            'selected': selected_option,
            'correct': q.correct_option,
            'is_correct': is_correct,
            'explanation': q.explanation
        })

    score_percentage = (total_correct / total_questions) * 100.0
    passed = (score_percentage >= assessment.pass_percentage)

    # Determine assigned proficiency level based on score
    # 90%+ = Expert (4), 75-89% = Advanced (3), 60-74% = Intermediate (2), <60% = Beginner (1)
    if score_percentage >= 90.0:
        assigned_level = 4
    elif score_percentage >= 75.0:
        assigned_level = 3
    elif score_percentage >= 60.0:
        assigned_level = 2
    else:
        assigned_level = 1

    # Record assessment attempt
    attempt = AssessmentAttempt.objects.create(
        student=student,
        assessment=assessment,
        score_percentage=score_percentage,
        total_correct=total_correct,
        total_questions=total_questions,
        passed=passed,
        assigned_proficiency=assigned_level
    )

    # Update or create StudentSkill record
    student_skill, created = StudentSkill.objects.get_or_create(
        student=student,
        skill=assessment.skill,
        defaults={
            'proficiency_level': assigned_level,
            'is_assessed': True,
            'assessment_score': score_percentage,
            'last_assessed_at': timezone.now(),
        }
    )
    if not created:
        # If student already had skill, update proficiency if higher or update assessment score
        if assigned_level > student_skill.proficiency_level or not student_skill.is_assessed:
            student_skill.proficiency_level = assigned_level
        student_skill.is_assessed = True
        student_skill.assessment_score = max(student_skill.assessment_score, score_percentage)
        student_skill.last_assessed_at = timezone.now()
        student_skill.save()

    messages.success(request, f"Assessment completed! You scored {score_percentage:.1f}%.")
    return redirect('skills:assessment_result', attempt_id=attempt.id)


@login_required
def assessment_result(request, attempt_id):
    """Displays detailed score, answers review, and next steps."""
    attempt = get_object_or_404(
        AssessmentAttempt.objects.select_related('assessment__skill', 'student__user'),
        pk=attempt_id
    )
    # Check access permission
    if not (request.user.is_superuser or request.user == attempt.student.user or request.user.is_institution or request.user.is_faculty):
        return HttpResponseForbidden("Access denied.")

    questions = attempt.assessment.questions.all()
    learning_resources = LearningResource.objects.filter(skill=attempt.assessment.skill)[:4]

    return render(request, 'skills/assessment_result.html', {
        'attempt': attempt,
        'assessment': attempt.assessment,
        'questions': questions,
        'learning_resources': learning_resources,
    })


@login_required
def skill_gap_analysis(request):
    """Compares assessed student competencies against job market or specific opportunity."""
    if not request.user.is_student:
        messages.error(request, "Skill-gap analysis is for student accounts.")
        return redirect('core:home')

    student = get_object_or_404(StudentProfile, user=request.user)
    opportunities = Opportunity.objects.filter(is_active=True).select_related('company')
    
    selected_opp_id = request.GET.get('opportunity_id')
    selected_opp = None
    match_result = None

    if selected_opp_id:
        selected_opp = get_object_or_404(Opportunity, pk=selected_opp_id)
        match_result = SkillMatchingEngine.calculate_match(student, selected_opp)
    else:
        # Default to first active opportunity with requirements if available
        first_opp = opportunities.first()
        if first_opp:
            selected_opp = first_opp
            match_result = SkillMatchingEngine.calculate_match(student, selected_opp)

    student_skills = student.skills.select_related('skill').all()
    
    # Overall missing skills learning recommendations
    all_learning_resources = LearningResource.objects.all().select_related('skill')[:8]
    if match_result and match_result.get('learning_resources'):
        learning_resources = match_result['learning_resources']
    else:
        learning_resources = all_learning_resources

    return render(request, 'skills/skill_gap_analysis.html', {
        'student': student,
        'opportunities': opportunities,
        'selected_opp': selected_opp,
        'match_result': match_result,
        'student_skills': student_skills,
        'learning_resources': learning_resources,
    })


@login_required
def add_student_skill(request):
    """Allows student to declare a self-reported skill."""
    if not request.user.is_student:
        return HttpResponseForbidden()
    student = get_object_or_404(StudentProfile, user=request.user)
    if request.method == 'POST':
        form = StudentSkillAddForm(request.POST)
        if form.is_valid():
            skill = form.cleaned_data['skill']
            prof = form.cleaned_data['proficiency_level']
            st_skill, created = StudentSkill.objects.get_or_create(
                student=student,
                skill=skill,
                defaults={'proficiency_level': prof}
            )
            if not created:
                st_skill.proficiency_level = prof
                st_skill.save()
            messages.success(request, f"Skill '{skill.name}' added to your profile.")
    return redirect('accounts:student_dashboard')


def learning_resources_list(request):
    """Curated repository of learning resources for skill development."""
    skill_slug = request.GET.get('skill')
    category = request.GET.get('category')
    
    resources = LearningResource.objects.select_related('skill').all()
    if skill_slug:
        resources = resources.filter(skill__slug=skill_slug)
    if category:
        resources = resources.filter(skill__category=category)

    skills = Skill.objects.all()
    return render(request, 'skills/learning_resources.html', {
        'resources': resources,
        'skills': skills,
        'selected_skill': skill_slug,
    })
