"""
Academia–Industry Connect (AIC) Profile Services
Centralized, deterministic profile completion calculation and career utilities.
"""

def calculate_student_profile_completion(student):
    """
    Calculates an authentic profile completion score (0-100%) for a student.
    
    Scoring Criteria:
    1. Personal Information (15 pts): First & Last name (8), Email (4), Phone (3)
    2. Academic Records (15 pts): Degree & Branch (6), Roll number (5), CGPA (4)
    3. Professional Summary (15 pts): Resume headline (7), Bio or resume summary (8)
    4. External Profiles & Links (15 pts): LinkedIn (8), GitHub or portfolio (7)
    5. Technical Skills (20 pts): >=3 skills (20), 1-2 skills (10)
    6. Portfolio Projects (10 pts): >=1 project (10)
    7. Resume & Credentials (10 pts): Uploaded resume or submitted credentials (10)
    
    Returns a dictionary with score, breakdown, and actionable next tips.
    """
    user = student.user
    
    # 1. Personal Information (Max 15)
    personal_score = 0
    if user.first_name and user.last_name:
        personal_score += 8
    elif user.first_name or user.last_name:
        personal_score += 4
        
    if user.email:
        personal_score += 4
    if user.phone:
        personal_score += 3
    personal_score = min(15, personal_score)

    # 2. Academic Records (Max 15)
    academic_score = 0
    if student.degree and student.branch:
        academic_score += 6
    if student.roll_number:
        academic_score += 5
    if student.cgpa and student.cgpa > 0:
        academic_score += 4
    academic_score = min(15, academic_score)

    # 3. Professional Summary (Max 15)
    summary_score = 0
    if student.resume_headline:
        summary_score += 7
    if student.bio or student.resume_summary:
        summary_score += 8
    summary_score = min(15, summary_score)

    # 4. External Profiles & Links (Max 15)
    links_score = 0
    if student.linkedin_url:
        links_score += 8
    if student.github_url or student.portfolio_website:
        links_score += 7
    links_score = min(15, links_score)

    # 5. Technical Skills (Max 20)
    if hasattr(student, '_prefetched_objects_cache') and 'skills' in student._prefetched_objects_cache:
        skills_count = len(student.skills.all())
    else:
        skills_count = student.skills.count()

    if skills_count >= 3:
        skills_score = 20
    elif skills_count >= 1:
        skills_score = 10
    else:
        skills_score = 0

    # 6. Portfolio Projects (Max 10)
    if hasattr(student, '_prefetched_objects_cache') and 'projects' in student._prefetched_objects_cache:
        has_projects = len(student.projects.all()) > 0
    else:
        has_projects = student.projects.exists()
    projects_score = 10 if has_projects else 0

    # 7. Resume & Credentials (Max 10)
    has_resume = bool(getattr(student, 'resume_file', None) and student.resume_file.name)
    if hasattr(student, '_prefetched_objects_cache') and 'credentials' in student._prefetched_objects_cache:
        has_credentials = len(student.credentials.all()) > 0
    else:
        has_credentials = student.credentials.exists()
    resume_cred_score = 10 if (has_resume or has_credentials) else 0

    total_score = (
        personal_score +
        academic_score +
        summary_score +
        links_score +
        skills_score +
        projects_score +
        resume_cred_score
    )
    total_score = min(100, max(0, total_score))

    # Actionable suggestions for incomplete sections
    actionable_tips = []
    if not (user.first_name and user.last_name):
        actionable_tips.append("Add your full first and last name")
    if not user.phone:
        actionable_tips.append("Add your contact phone number for recruiters")
    if not student.roll_number:
        actionable_tips.append("Add your university roll number / student ID")
    if not student.resume_headline:
        actionable_tips.append("Craft an impactful professional headline")
    if not (student.bio or student.resume_summary):
        actionable_tips.append("Write a professional summary or career bio")
    if not student.linkedin_url:
        actionable_tips.append("Link your LinkedIn profile")
    if not (student.github_url or student.portfolio_website):
        actionable_tips.append("Add your GitHub profile or personal portfolio URL")
    if skills_count < 3:
        actionable_tips.append(f"Map at least 3 core competencies ({skills_count}/3 mapped)")
    if not has_projects:
        actionable_tips.append("Showcase your technical or capstone projects")
    if not has_resume:
        actionable_tips.append("Upload your verified placement resume (PDF or DOCX)")
    if not has_credentials:
        actionable_tips.append("Submit verified industry certificates or credentials")

    return {
        'score': total_score,
        'is_complete': total_score == 100,
        'breakdown': {
            'personal': {'score': personal_score, 'max': 15, 'label': 'Personal Info'},
            'academic': {'score': academic_score, 'max': 15, 'label': 'Academic Records'},
            'summary': {'score': summary_score, 'max': 15, 'label': 'Professional Summary'},
            'links': {'score': links_score, 'max': 15, 'label': 'External Links'},
            'skills': {'score': skills_score, 'max': 20, 'label': 'Core Competencies'},
            'projects': {'score': projects_score, 'max': 10, 'label': 'Projects'},
            'resume_credentials': {'score': resume_cred_score, 'max': 10, 'label': 'Resume & Credentials'},
        },
        'actionable_tips': actionable_tips,
    }
