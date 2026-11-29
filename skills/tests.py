from django.test import TestCase
from django.utils import timezone
from accounts.models import User, StudentProfile, Institution, Company, RecruiterProfile
from skills.models import Skill, StudentSkill, Assessment, Question, AssessmentAttempt
from opportunities.models import Opportunity, OpportunitySkill
from credentials.models import Credential
from skills.matching import SkillMatchingEngine

class SkillMatchingEngineTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name="Test College", code="TC-01", city="Delhi", state="Delhi")
        self.company = Company.objects.create(name="Tech Corp", industry="IT", location="Bengaluru")
        
        self.student_user = User.objects.create_user(username="test_student", email="s@test.com", password="pass", role=User.Role.STUDENT)
        self.student = StudentProfile.objects.create(user=self.student_user, institution=self.institution, cgpa=8.5, graduation_year=2026)

        self.recruiter_user = User.objects.create_user(username="test_recruiter", email="r@test.com", password="pass", role=User.Role.RECRUITER)
        self.recruiter = RecruiterProfile.objects.create(user=self.recruiter_user, company=self.company)

        self.skill_py = Skill.objects.create(name="Python", slug="python", category=Skill.Category.LANGUAGES)
        self.skill_dj = Skill.objects.create(name="Django", slug="django", category=Skill.Category.FRAMEWORKS)
        self.skill_dock = Skill.objects.create(name="Docker", slug="docker", category=Skill.Category.CLOUD_DEVOPS)

        self.opportunity = Opportunity.objects.create(
            recruiter=self.recruiter,
            company=self.company,
            title="Backend Engineer Intern",
            location="Bengaluru",
            deadline=timezone.now().date(),
            min_cgpa=7.0
        )
        # Required skills: Python (Lvl 3, W: 2.0), Django (Lvl 3, W: 1.0)
        OpportunitySkill.objects.create(opportunity=self.opportunity, skill=self.skill_py, min_proficiency=3, weight=2.0)
        OpportunitySkill.objects.create(opportunity=self.opportunity, skill=self.skill_dj, min_proficiency=3, weight=1.0)

    def test_zero_match_when_no_skills(self):
        match = SkillMatchingEngine.calculate_match(self.student, self.opportunity)
        self.assertEqual(match['match_percentage'], 0)
        self.assertEqual(match['matched_count'], 0)
        self.assertEqual(len(match['missing_skills']), 2)
        self.assertTrue(match['cgpa_eligible'])

    def test_perfect_match_calculation(self):
        StudentSkill.objects.create(student=self.student, skill=self.skill_py, proficiency_level=3)
        StudentSkill.objects.create(student=self.student, skill=self.skill_dj, proficiency_level=3)

        match = SkillMatchingEngine.calculate_match(self.student, self.opportunity)
        self.assertEqual(match['match_percentage'], 100)
        self.assertEqual(match['matched_count'], 2)
        self.assertEqual(len(match['missing_skills']), 0)

    def test_weighted_partial_match(self):
        # Student only has Python (Weight: 2.0 of total 3.0 = 66.7% rounded to 67%)
        StudentSkill.objects.create(student=self.student, skill=self.skill_py, proficiency_level=3)
        
        match = SkillMatchingEngine.calculate_match(self.student, self.opportunity)
        self.assertEqual(match['match_percentage'], 67)
        self.assertEqual(match['matched_count'], 1)
        self.assertEqual(len(match['missing_skills']), 1)
        self.assertEqual(match['missing_skills'][0]['name'], "Django")

    def test_credential_bonus_boosts_score(self):
        # Student has beginner Python (1/3 = 33% satisfaction)
        StudentSkill.objects.create(student=self.student, skill=self.skill_py, proficiency_level=1)
        
        base_match = SkillMatchingEngine.calculate_match(self.student, self.opportunity)

        # Award verified credential in Python
        cred = Credential.objects.create(
            student=self.student,
            institution=self.institution,
            title="Python Certification",
            issuing_organization="Python Institute",
            issue_date=timezone.now().date(),
            status=Credential.Status.VERIFIED
        )
        cred.skills.add(self.skill_py)

        boosted_match = SkillMatchingEngine.calculate_match(self.student, self.opportunity)
        self.assertGreater(boosted_match['match_percentage'], base_match['match_percentage'])

    def test_assessment_scoring_and_proficiency_assignment(self):
        assessment = Assessment.objects.create(
            skill=self.skill_py,
            title="Python Basics",
            description="Test",
            duration_minutes=10,
            pass_percentage=60.0
        )
        q1 = Question.objects.create(
            assessment=assessment,
            question_text="2 + 2?",
            option_a="3", option_b="4", option_c="5", option_d="6",
            correct_option="B"
        )
        q2 = Question.objects.create(
            assessment=assessment,
            question_text="3 + 3?",
            option_a="6", option_b="7", option_c="8", option_d="9",
            correct_option="A"
        )

        self.client.login(username="test_student", password="pass")
        resp = self.client.post(f"/skills/assessments/{assessment.id}/submit/", {
            f'question_{q1.id}': 'B',
            f'question_{q2.id}': 'A',
        })
        self.assertEqual(resp.status_code, 302)

        attempt = AssessmentAttempt.objects.filter(student=self.student, assessment=assessment).first()
        self.assertIsNotNone(attempt)
        self.assertEqual(attempt.score_percentage, 100.0)
        self.assertTrue(attempt.passed)
        self.assertEqual(attempt.assigned_proficiency, 4) # Expert
